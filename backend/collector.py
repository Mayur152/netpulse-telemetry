from concurrent.futures import ThreadPoolExecutor
import socket
import time
import psutil

_prev_net = psutil.net_io_counters()
_prev_time = time.time()
_dns_cache: dict[str, str] = {}
_dns_pending: set[str] = set()
_dns_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="netpulse-dns")

# Prime non-blocking CPU counters at startup so the first tick isn't 0.0%
psutil.cpu_percent(interval=None)
psutil.cpu_percent(interval=None, percpu=True)
for _p in psutil.process_iter(["cpu_percent"]):
    pass


def _lookup_dns_worker(ip: str):
    try:
        host = socket.gethostbyaddr(ip)[0]
        parts = host.split(".")
        _dns_cache[ip] = ".".join(parts[-2:]) if len(parts) >= 2 else host
    except Exception:
        _dns_cache[ip] = ip
    finally:
        _dns_pending.discard(ip)


def get_cached_dns(ip: str) -> str:
    """Instant non-blocking DNS lookup; queues unresolved IPs in background."""
    if not ip or ip.startswith(("127.", "::1", "0.0.0.0", "192.168.", "10.")):
        return "Local"
    if ip in _dns_cache:
        return _dns_cache[ip]
    if ip not in _dns_pending and len(_dns_pending) < 40:
        _dns_pending.add(ip)
        _dns_executor.submit(_lookup_dns_worker, ip)
    return ip


def measure_latency_ms(host: str = "8.8.8.8", port: int = 53, timeout: float = 0.5) -> float | None:
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return round((time.perf_counter() - start) * 1000, 1)
    except OSError:
        return None


def get_network_activity() -> tuple[list[dict], dict[int, dict]]:
    if len(_dns_cache) > 800:
        _dns_cache.clear()

    connections = []
    pid_net_map: dict[int, dict] = {}

    try:
        net_conns = psutil.net_connections(kind="inet")
    except Exception:
        return connections, pid_net_map

    for conn in net_conns:
        try:
            if conn.status == "ESTABLISHED" and conn.raddr:
                pid = conn.pid
                remote_ip = conn.raddr.ip
                remote_port = conn.raddr.port
                resolved_domain = get_cached_dns(remote_ip)

                if len(connections) < 12:
                    try:
                        proc_name = psutil.Process(pid).name() if pid else "System"
                    except Exception:
                        proc_name = "System"

                    connections.append({
                        "pid": pid or 0,
                        "process": proc_name,
                        "local": f"{conn.laddr.ip}:{conn.laddr.port}",
                        "remote": f"{remote_ip}:{remote_port}",
                        "domain": resolved_domain,
                    })

                if pid:
                    if pid not in pid_net_map:
                        pid_net_map[pid] = {"sockets": 0, "domains": set()}
                    pid_net_map[pid]["sockets"] += 1
                    if resolved_domain != "Local":
                        pid_net_map[pid]["domains"].add(resolved_domain)
        except Exception:
            continue

    return connections, pid_net_map


def get_system_metrics() -> dict:
    global _prev_net, _prev_time

    now = time.time()
    elapsed = max(now - _prev_time, 0.1)
    curr_net = psutil.net_io_counters()

    down_kbps = round(((curr_net.bytes_recv - _prev_net.bytes_recv) / 1024) / elapsed, 1)
    up_kbps = round(((curr_net.bytes_sent - _prev_net.bytes_sent) / 1024) / elapsed, 1)

    _prev_net = curr_net
    _prev_time = now

    cpu_overall = psutil.cpu_percent(interval=None)
    cpu_per_core = psutil.cpu_percent(interval=None, percpu=True)
    mem = psutil.virtual_memory()
    num_cores = max(psutil.cpu_count(logical=True) or 1, 1)

    connections, pid_net_map = get_network_activity()

    procs = []
    for p in psutil.process_iter(["pid", "name", "memory_percent", "memory_info", "cpu_percent", "num_threads", "status"]):
        try:
            info = p.info
            pid = info["pid"]
            if not pid or pid == 0:
                continue

            net_info = pid_net_map.get(pid, {"sockets": 0, "domains": set()})
            domains_list = sorted(net_info["domains"])
            norm_cpu = round((info["cpu_percent"] or 0.0) / num_cores, 1)
            rss_mb = round((info["memory_info"].rss / (1024 * 1024)), 1) if info.get("memory_info") else 0.0

            procs.append({
                "pid": pid,
                "name": info["name"] or "unknown",
                "status": info.get("status") or "running",
                "cpu_percent": norm_cpu,
                "memory_percent": round(info["memory_percent"] or 0.0, 2),
                "memory_mb": rss_mb,
                "threads": info.get("num_threads") or 1,
                "sockets": net_info["sockets"],
                "dns_target": domains_list[0] if domains_list else ("Local" if net_info["sockets"] > 0 else "—"),
            })
        except Exception:
            continue

    # Send top 60 active processes sorted by CPU+RAM activity so the UI can sort by any column
    ranked_procs = sorted(
        procs,
        key=lambda x: (x["cpu_percent"] + x["memory_percent"]),
        reverse=True,
    )[:60]

    return {
        "timestamp": now,
        "cpu": {
            "overall": cpu_overall,
            "per_core": cpu_per_core,
        },
        "memory": {
            "percent": mem.percent,
            "used_gb": round(mem.used / (1024 ** 3), 1),
            "total_gb": round(mem.total / (1024 ** 3), 1),
        },
        "network": {
            "download_kbps": max(down_kbps, 0.0),
            "upload_kbps": max(up_kbps, 0.0),
            "latency_ms": measure_latency_ms(),
            "connections": connections,
        },
        "top_processes": ranked_procs,
    }
