def _escape_label(val: str) -> str:
    return str(val).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def format_prometheus_metrics(snapshot: dict) -> str:
    """Formats a NetPulse telemetry snapshot into OpenMetrics / Prometheus text format."""
    lines: list[str] = []

    def add_metric(name: str, mtype: str, help_text: str, samples: list[tuple[dict | None, float | int]]):
        lines.append(f"# HELP {name} {help_text}")
        lines.append(f"# TYPE {name} {mtype}")
        for labels, value in samples:
            if value is None:
                continue
            if labels:
                label_str = ",".join(f'{k}="{_escape_label(v)}"' for k, v in labels.items())
                lines.append(f"{name}{{{label_str}}} {value}")
            else:
                lines.append(f"{name} {value}")

    # 1. CPU Metrics
    cpu = snapshot.get("cpu", {}) or {}
    add_metric(
        "netpulse_cpu_usage_percent",
        "gauge",
        "Overall CPU utilization percentage",
        [(None, cpu.get("overall", 0.0))],
    )
    per_core = cpu.get("per_core", []) or []
    if per_core:
        add_metric(
            "netpulse_cpu_core_usage_percent",
            "gauge",
            "Per-logical-core CPU utilization percentage",
            [({"core": str(idx)}, val) for idx, val in enumerate(per_core)],
        )

    # 2. Memory Metrics
    mem = snapshot.get("memory", {}) or {}
    add_metric(
        "netpulse_memory_usage_percent",
        "gauge",
        "Physical RAM utilization percentage",
        [(None, mem.get("percent", 0.0))],
    )
    add_metric(
        "netpulse_memory_used_bytes",
        "gauge",
        "Physical RAM used in bytes",
        [(None, int(float(mem.get("used_gb", 0.0)) * (1024 ** 3)))],
    )

    # 3. Network & DNS Metrics
    net = snapshot.get("network", {}) or {}
    add_metric(
        "netpulse_network_download_kbps",
        "gauge",
        "Current network download throughput in KB/s",
        [(None, net.get("download_kbps", 0.0))],
    )
    add_metric(
        "netpulse_network_upload_kbps",
        "gauge",
        "Current network upload throughput in KB/s",
        [(None, net.get("upload_kbps", 0.0))],
    )
    if net.get("latency_ms") is not None:
        add_metric(
            "netpulse_dns_rtt_ms",
            "gauge",
            "TCP/53 round-trip latency to 8.8.8.8 in milliseconds",
            [(None, net["latency_ms"])],
        )
    add_metric(
        "netpulse_network_packet_drops_total",
        "counter",
        "Total NIC packet drops observed by OS",
        [
            ({"direction": "in"}, net.get("drops_in", 0)),
            ({"direction": "out"}, net.get("drops_out", 0)),
        ],
    )
    add_metric(
        "netpulse_active_established_sockets",
        "gauge",
        "Number of sampled established TCP sockets",
        [(None, len(net.get("connections", []) or []))],
    )

    # 4. Deep Packet Inspection (DPI) Metrics
    dpi = snapshot.get("dpi", {}) or {}
    add_metric(
        "netpulse_dpi_packets_per_second",
        "gauge",
        "Captured IP packets per second over rolling 10s window",
        [(None, dpi.get("pps", 0.0))],
    )
    protos = dpi.get("protocols", []) or []
    if protos:
        add_metric(
            "netpulse_dpi_protocol_kbps",
            "gauge",
            "Protocol bandwidth throughput in KB/s from Scapy DPI",
            [({"protocol": p["protocol"]}, p["kbps"]) for p in protos],
        )

    # 5. Behavioral Anomaly Detection Metrics
    anomaly = snapshot.get("anomaly", {}) or {}
    add_metric(
        "netpulse_anomaly_overall_score",
        "gauge",
        "Combined multivariate anomaly score (0-100)",
        [(None, anomaly.get("overall_score", 0))],
    )
    a_metrics = anomaly.get("metrics", {}) or {}
    if a_metrics:
        add_metric(
            "netpulse_anomaly_parameter_score",
            "gauge",
            "Per-parameter anomaly score (0-100)",
            [({"parameter": k}, v.get("score", 0)) for k, v in a_metrics.items()],
        )
        add_metric(
            "netpulse_anomaly_parameter_zscore",
            "gauge",
            "Per-parameter robust MAD z-score",
            [({"parameter": k}, v.get("z_score", 0.0)) for k, v in a_metrics.items()],
        )

    return "\n".join(lines) + "\n"
