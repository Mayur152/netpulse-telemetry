import csv
import io
import sqlite3
import time
from datetime import datetime

DB_PATH = "netpulse.db"
_last_alert_time: dict[str, float] = {}
COOLDOWN_SECONDS = 15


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
    conn.commit()
    conn.close()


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
