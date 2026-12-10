from pathlib import Path
import sys
import csv
import io
import sqlite3
import time
from datetime import datetime

if getattr(sys, "frozen", False):
    DB_PATH = str(Path(sys.executable).resolve().parent / "netpulse.db")
else:
    DB_PATH = str(Path(__file__).resolve().parent / "netpulse.db")
_last_alert_time: dict[str, float] = {}
_last_sample_time: float = 0.0

COOLDOWN_SECONDS = 15
SAMPLE_INTERVAL_SECONDS = 5
RETENTION_SECONDS = 86400  # Keep last 24 hours


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            metric TEXT NOT NULL,
            value REAL NOT NULL,
            threshold REAL NOT NULL,
            severity TEXT NOT NULL,
            message TEXT NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS telemetry_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            epoch REAL NOT NULL,
            time_label TEXT NOT NULL,
            cpu REAL NOT NULL,
            ram REAL NOT NULL,
            down_kbps REAL NOT NULL,
            up_kbps REAL NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_epoch ON telemetry_history(epoch)")
    conn.commit()
    conn.close()


def get_alerts_enabled() -> bool:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = 'alerts_enabled'")
    row = cursor.fetchone()
    conn.close()
    return (row[0] == "true") if row else False


def set_alerts_enabled(enabled: bool):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('alerts_enabled', ?)",
        ("true" if enabled else "false",),
    )
    conn.commit()
    conn.close()


def get_history_enabled() -> bool:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = 'history_enabled'")
    row = cursor.fetchone()
    conn.close()
    return (row[0] == "true") if row else False


def set_history_enabled(enabled: bool):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('history_enabled', ?)",
        ("true" if enabled else "false",),
    )
    conn.commit()
    conn.close()


def get_webhook_config() -> dict:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT key, value FROM settings WHERE key IN ('webhook_url', 'webhook_critical_only')")
    rows = dict(cursor.fetchall())
    conn.close()
    return {
        "url": rows.get("webhook_url", ""),
        "critical_only": rows.get("webhook_critical_only", "false") == "true",
    }


def save_webhook_config(url: str, critical_only: bool):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('webhook_url', ?)",
        (url.strip(),),
    )
    cursor.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('webhook_critical_only', ?)",
        ("true" if critical_only else "false",),
    )
    conn.commit()
    conn.close()


def record_telemetry_sample(snapshot: dict):
    """Persists one telemetry point every 5 seconds and prunes rows older than 24h."""
    global _last_sample_time
    now = time.time()
    if now - _last_sample_time < SAMPLE_INTERVAL_SECONDS:
        return

    _last_sample_time = now
    time_label = datetime.fromtimestamp(now).strftime("%H:%M:%S")
    cpu = snapshot.get("cpu", {}).get("overall", 0.0)
    ram = snapshot.get("memory", {}).get("percent", 0.0)
    down_kbps = snapshot.get("network", {}).get("download_kbps", 0.0)
    up_kbps = snapshot.get("network", {}).get("upload_kbps", 0.0)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO telemetry_history (epoch, time_label, cpu, ram, down_kbps, up_kbps) VALUES (?, ?, ?, ?, ?, ?)",
        (now, time_label, cpu, ram, down_kbps, up_kbps),
    )
    cursor.execute("DELETE FROM telemetry_history WHERE epoch < ?", (now - RETENTION_SECONDS,))
    conn.commit()
    conn.close()


def get_telemetry_history(minutes: int = 15, max_points: int = 240) -> list[dict]:
    """Fetches stored telemetry for the requested window, downsampled cleanly for charting."""
    cutoff = time.time() - (minutes * 60)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT time_label AS time, cpu, ram, down_kbps AS down, up_kbps AS up "
        "FROM telemetry_history WHERE epoch >= ? ORDER BY epoch ASC",
        (cutoff,),
    )
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()

    if len(rows) <= max_points:
        return rows

    step = max(1, len(rows) // max_points)
    return rows[::step]


def log_alert_if_needed(metric: str, value: float, threshold: float, unit: str) -> dict | None:
    if value <= threshold:
        return None

    now = time.time()
    if now - _last_alert_time.get(metric, 0.0) < COOLDOWN_SECONDS:
        return None

    _last_alert_time[metric] = now
    severity = "CRITICAL" if value >= threshold * 1.15 else "WARNING"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    message = f"{metric} spiked to {value}{unit} (threshold: {threshold}{unit})"

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO alerts (timestamp, metric, value, threshold, severity, message) VALUES (?, ?, ?, ?, ?, ?)",
        (timestamp, metric, value, threshold, severity, message),
    )
    conn.commit()
    alert_id = cursor.lastrowid
    conn.close()

    return {
        "id": alert_id,
        "timestamp": timestamp,
        "metric": metric,
        "value": value,
        "threshold": threshold,
        "severity": severity,
        "message": message,
    }


def get_recent_alerts(limit: int = 50) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def clear_alerts():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM alerts")
    conn.commit()
    conn.close()


def export_alerts_csv() -> str:
    alerts = get_recent_alerts(limit=500)
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["id", "timestamp", "severity", "metric", "value", "threshold", "message"],
    )
    writer.writeheader()
    writer.writerows(alerts)
    return output.getvalue()
