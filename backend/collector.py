import socket
import time
import psutil

# Store previous network counters to compute live KB/s rates
_prev_net = psutil.net_io_counters()
_prev_time = time.time()


def measure_latency_ms(host: str = "8.8.8.8", port: int = 53, timeout: float = 1.0) -> float | None:
    """Measures TCP handshake RTT to Google DNS without needing admin rights."""
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return round((time.perf_counter() - start) * 1000, 2)
    except OSError:
        return None


def get_active_connections(limit: int = 10) -> list[dict]:
    """Lists active IPv4/IPv6 connections with process names (like netstat -ano)."""
    conns = []
    for conn in psutil.net_connections(kind="inet"):
        if conn.status == "ESTABLISHED" and conn.raddr:
            try:
                proc_name = psutil.Process(conn.pid).name() if conn.pid else "System"
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                proc_name = "Unknown"

            conns.append({
                "pid": conn.pid,
                "process": proc_name,
                "local": f"{conn.laddr.ip}:{conn.laddr.port}",
                "remote": f"{conn.raddr.ip}:{conn.raddr.port}",
                "status": conn.status,
            })
        if len(conns) >= limit:
            break
    return conns


def get_system_metrics() -> dict:
    global _prev_net, _prev_time

    now = time.time()
    elapsed = max(now - _prev_time, 0.1)

    # 1. CPU & Memory
    cpu_overall = psutil.cpu_percent(interval=None)
    cpu_per_core = psutil.cpu_percent(interval=None, percpu=True)
    mem = psutil.virtual_memory()

    # 2. Live Network Throughput (KB/s)
    net = psutil.net_io_counters()
    download_kbps = round(((net.bytes_recv - _prev_net.bytes_recv) / 1024) / elapsed, 2)
    upload_kbps = round(((net.bytes_sent - _prev_net.bytes_sent) / 1024) / elapsed, 2)

    _prev_net = net
    _prev_time = now

    # 3. Top 5 Processes by Memory
    processes = []
    for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
        try:
            info = proc.info
            processes.append({
                "pid": info["pid"],
                "name": info["name"],
                "cpu_percent": round(info["cpu_percent"] or 0.0, 1),
                "memory_percent": round(info["memory_percent"] or 0.0, 2),
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    top_processes = sorted(processes, key=lambda p: p["memory_percent"], reverse=True)[:5]

    return {
        "timestamp": now,
        "cpu": {"overall": cpu_overall, "per_core": cpu_per_core},
        "memory": {
            "total_gb": round(mem.total / (1024 ** 3), 2),
            "used_gb": round(mem.used / (1024 ** 3), 2),
            "percent": mem.percent,
        },
        "network": {
            "download_kbps": max(download_kbps, 0.0),
            "upload_kbps": max(upload_kbps, 0.0),
            "total_recv_mb": round(net.bytes_recv / (1024 ** 2), 2),
            "total_sent_mb": round(net.bytes_sent / (1024 ** 2), 2),
            "latency_ms": measure_latency_ms(),
            "connections": get_active_connections(limit=8),
        },
        "top_processes": top_processes,
    }