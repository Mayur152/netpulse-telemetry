import ipaddress
import socket
import threading
import time
from collections import defaultdict

try:
    from scapy.all import AsyncSniffer, IP, TCP, UDP, ICMP, conf
    SCAPY_AVAILABLE = True
except Exception:
    SCAPY_AVAILABLE = False

_lock = threading.Lock()
_sniffer = None
_sniffer_status = "initializing"
_sniffer_error = None

# Rolling packet buckets keyed by epoch second
_second_buckets: dict[int, dict] = {}
_dns_cache: dict[str, str] = {}
_dns_pending: set[str] = set()

WINDOW_SECONDS = 10


def _is_private_ip(ip_str: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(ip_str)
        return ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast
    except ValueError:
        return True


def _resolve_ip_bg(ip_str: str):
    try:
        host, _, _ = socket.gethostbyaddr(ip_str)
        _dns_cache[ip_str] = host
    except Exception:
        _dns_cache[ip_str] = ip_str
    finally:
        _dns_pending.discard(ip_str)


def _queue_dns_lookup(ip_str: str):
    if ip_str in _dns_cache or ip_str in _dns_pending:
        return
    if len(_dns_pending) > 30:
        return
    _dns_pending.add(ip_str)
    threading.Thread(target=_resolve_ip_bg, args=(ip_str,), daemon=True).start()


def _classify_packet(pkt) -> str:
    if pkt.haslayer(TCP):
        sport = pkt[TCP].sport
        dport = pkt[TCP].dport
        ports = {sport, dport}
        if 443 in ports:
            return "HTTPS / TLS"
        if 80 in ports or 8080 in ports:
            return "HTTP"
        if 22 in ports or 3389 in ports:
            return "SSH / RDP"
        if 53 in ports:
            return "DNS"
        return "TCP Other"

    if pkt.haslayer(UDP):
        sport = pkt[UDP].sport
        dport = pkt[UDP].dport
        ports = {sport, dport}
        if 443 in ports:
            return "QUIC / HTTP3"
        if 53 in ports or 5353 in ports:
            return "DNS / mDNS"
        return "UDP Other"

    if pkt.haslayer(ICMP):
        return "ICMP (Ping)"

    return "Other IP"


def _process_packet(pkt):
    if not pkt.haslayer(IP):
        return

    now_sec = int(time.time())
    pkt_len = len(pkt)
    proto = _classify_packet(pkt)
    src_ip = pkt[IP].src
    dst_ip = pkt[IP].dst

    remote_ip = None
    direction = "local"
    if not _is_private_ip(dst_ip):
        remote_ip = dst_ip
        direction = "out"
    elif not _is_private_ip(src_ip):
        remote_ip = src_ip
        direction = "in"

    with _lock:
        bucket = _second_buckets.get(now_sec)
        if bucket is None:
            bucket = {
                "packets": 0,
                "bytes": 0,
                "protocols": defaultdict(int),
                "talkers": defaultdict(lambda: {"bytes": 0, "packets": 0, "proto": proto}),
            }
            _second_buckets[now_sec] = bucket

        bucket["packets"] += 1
        bucket["bytes"] += pkt_len
        bucket["protocols"][proto] += pkt_len

        if remote_ip:
            t = bucket["talkers"][remote_ip]
            t["bytes"] += pkt_len
            t["packets"] += 1
            t["proto"] = proto


def start_sniffer():
    global _sniffer, _sniffer_status, _sniffer_error
    if not SCAPY_AVAILABLE:
        _sniffer_status = "unavailable"
        _sniffer_error = "Scapy not installed (run pip install scapy)."
        return

    if _sniffer is not None:
        return

    try:
        conf.verb = 0
        _sniffer = AsyncSniffer(
            filter="ip",
            prn=_process_packet,
            store=False,
        )
        _sniffer.start()
        _sniffer_status = "active"
        _sniffer_error = None
    except Exception as e:
        _sniffer = None
        _sniffer_status = "error"
        _sniffer_error = f"{e} (Install Npcap & run backend as Administrator)"


def get_dpi_metrics() -> dict:
    """Returns aggregated protocol distribution & top bandwidth talkers over the last 10 seconds."""
    if _sniffer_status == "initializing":
        start_sniffer()

    now_sec = int(time.time())
    cutoff = now_sec - WINDOW_SECONDS

    proto_bytes = defaultdict(int)
    talker_stats = defaultdict(lambda: {"bytes": 0, "packets": 0, "proto": "TCP"})
    total_packets = 0
    total_bytes = 0

    with _lock:
        stale_keys = [k for k in _second_buckets if k < cutoff]
        for k in stale_keys:
            del _second_buckets[k]

        for sec, bucket in _second_buckets.items():
            total_packets += bucket["packets"]
            total_bytes += bucket["bytes"]
            for proto, b in bucket["protocols"].items():
                proto_bytes[proto] += b
            for ip, info in bucket["talkers"].items():
                talker_stats[ip]["bytes"] += info["bytes"]
                talker_stats[ip]["packets"] += info["packets"]
                talker_stats[ip]["proto"] = info["proto"]

    protocols_list = []
    for proto, b in sorted(proto_bytes.items(), key=lambda x: x[1], reverse=True):
        pct = round((b / total_bytes) * 100, 1) if total_bytes > 0 else 0.0
        protocols_list.append({
            "protocol": proto,
            "kbps": round((b / 1024) / WINDOW_SECONDS, 1),
            "percent": pct,
        })

    top_talkers = []
    for ip, info in sorted(talker_stats.items(), key=lambda x: x[1]["bytes"], reverse=True)[:8]:
        _queue_dns_lookup(ip)
        resolved = _dns_cache.get(ip, ip)
        top_talkers.append({
            "ip": ip,
            "host": resolved,
            "protocol": info["proto"],
            "packets": info["packets"],
            "kbps": round((info["bytes"] / 1024) / WINDOW_SECONDS, 1),
        })

    return {
        "status": _sniffer_status,
        "error": _sniffer_error,
        "pps": round(total_packets / WINDOW_SECONDS, 1),
        "window_sec": WINDOW_SECONDS,
        "protocols": protocols_list,
        "top_talkers": top_talkers,
    }
