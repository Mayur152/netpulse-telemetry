import socket
import time
from concurrent.futures import ThreadPoolExecutor
import psutil
from sniffer import get_dpi_metrics

_prev_net = psutil.net_io_counters()
_prev_time = time.time()

_dns_executor = ThreadPoolExecutor(max_workers=4)
_dns_cache: dict[str, str] = {}
_dns_inflight: set[str] = set()

# Warm up psutil cpu_percent counters once at import
psutil.cpu_percent(interval=None, percpu=True)


def _lookup_dns(ip: str):
    try:
        host, _, _ = socket.gethostbyaddr(ip)
        _dns_cache[ip] = host
    except Exception:
        _dns_cache[ip] = ip
    finally:
        _dns_inflight.discard(ip)


def _resolve_ip_nonblocking(ip: str) -> str:
    if ip in _dns_cache:
        return _dns_cache[ip]
    if ip not in _dns_inflight:
        _dns_inflight.add(ip)
        _dns_executor.submit(_lookup_dns, ip)
    return ip


def _measure_dns_rtt(host: str = "8.8.8.8", port: int = 53, timeout: float = 0.4) -> float | None:
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return round((time.perf_counter() - start) * 1000, 1)
    except Exception:
        return None


def get_system_metrics() -> dict:
    global _prev_net, _prev_time

    now = time.time()
    elapsed = max(0.1, now - _prev_time)
    net_now = psutil.net_io_counters()

    down_kbps = round(((net_now.bytes_recv - _prev_net.bytes_recv) / 1024) / elapsed, 1)
    up_kbps = round(((net_now.bytes_sent - _prev_net.bytes_sent) / 1024) / elapsed, 1)
    _prev_net = net_now
    _prev_time = now

    per_core = psutil.cpu_percent(interval=None, percpu=True)
    overall_cpu = round(sum(per_core) / max(1, len(per_core)), 1)

    mem = psutil.virtual_memory()
    num_cpus = max(1, psutil.cpu_count(logical=True) or 1)

    # Map active established TCP connections per PID
    pid_sockets: dict[int, list[str]] = {}
    established_conns = []
    try:
        for conn in psutil.net_connections(kind="inet"):
            if conn.status == "ESTABLISHED" and conn.raddr:
                remote_ip = conn.raddr.ip
                remote_port = conn.raddr.port
                if conn.pid:
                    pid_sockets.setdefault(conn.pid, []).append(f"{remote_ip}:{remote_port}")
                if len(established_conns) < 15:
                    try:
                        pname = psutil.Process(conn.pid).name() if conn.pid else "System"
                    except Exception:
                        pname = "System"
                    established_conns.append({
                        "process": pname,
                        "local": f"{conn.laddr.ip}:{conn.laddr.port}",
                        "remote": f"{_resolve_ip_nonblocking(remote_ip)}:{remote_port}",
                    })
    except Exception:
        pass

    processes = []
    for proc in psutil.process_iter(["pid", "name", "status", "cpu_percent", "memory_percent", "memory_info"]):
        try:
            info = proc.info
            pid = info["pid"]
            if pid == 0:
                continue
            raw_cpu = info["cpu_percent"] or 0.0
            norm_cpu = round(raw_cpu / num_cpus, 1)
            mem_pct = round(info["memory_percent"] or 0.0, 1)
            mem_mb = round((info["memory_info"].rss if info["memory_info"] else 0) / (1024 * 1024), 1)
            conns = pid_sockets.get(pid, [])
            dns_target = "—"
            if conns:
                first_ip = conns[0].rsplit(":", 1)[0]
                dns_target = _resolve_ip_nonblocking(first_ip)

            processes.append({
                "pid": pid,
                "name": info["name"] or "Unknown",
                "status": info["status"] or "running",
                "cpu_percent": norm_cpu,
                "memory_percent": mem_pct,
                "memory_mb": mem_mb,
                "sockets": len(conns),
                "dns_target": dns_target,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    processes.sort(key=lambda p: (p["cpu_percent"], p["memory_mb"]), reverse=True)

    return {
        "timestamp": now,
        "cpu": {
            "overall": overall_cpu,
            "per_core": per_core,
        },
        "memory": {
            "percent": round(mem.percent, 1),
            "used_gb": round(mem.used / (1024 ** 3), 2),
            "total_gb": round(mem.total / (1024 ** 3), 2),
        },
        "network": {
            "download_kbps": max(0.0, down_kbps),
            "upload_kbps": max(0.0, up_kbps),
            "latency_ms": _measure_dns_rtt(),
            "drops_in": net_now.dropin,
            "drops_out": net_now.dropout,
            "errors_in": net_now.errin,
            "errors_out": net_now.errout,
            "connections": established_conns,
        },
        "dpi": get_dpi_metrics(),
        "top_processes": processes[:60],
    }
