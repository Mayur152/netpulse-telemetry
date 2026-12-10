import sys
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import asyncio
import json
import os
import socket
import traceback
import urllib.request
import urllib.error
from contextlib import asynccontextmanager
from datetime import datetime
import psutil
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from collector import get_system_metrics

from anomaly import TelemetryAnomalyDetector
from metrics_exporter import format_prometheus_metrics

_anomaly_detector = TelemetryAnomalyDetector()
_latest_snapshot_cache: dict | None = None
from database import (
    init_db,
    get_alerts_enabled,
    set_alerts_enabled,
    get_history_enabled,
    set_history_enabled,
    get_webhook_config,
    save_webhook_config,
    record_telemetry_sample,
    get_telemetry_history,
    log_alert_if_needed,
    get_recent_alerts,
    clear_alerts,
    export_alerts_csv,
)


thresholds = {
    "cpu": 80.0,
    "memory": 85.0,
    "dns_ms": 120.0,
    "enabled": False,
}

history_state = {
    "enabled": False,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    thresholds["enabled"] = get_alerts_enabled()
    history_state["enabled"] = get_history_enabled()
    yield


app = FastAPI(title="NetPulse Telemetry & Incident Engine", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PROTECTED_PROCESS_NAMES = {
    "system",
    "system idle process",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "winlogon.exe",
    "dwm.exe",
    "explorer.exe",
}


class ThresholdConfig(BaseModel):
    cpu: float
    memory: float
    dns_ms: float
    enabled: bool = False


class HistoryConfig(BaseModel):
    enabled: bool


class WebhookConfig(BaseModel):
    url: str
    critical_only: bool = False


def send_webhook_sync(url: str, alert: dict):
    """Dispatches a payload compatible with both Discord and Slack incoming webhooks."""
    if not url:
        return

    hostname = socket.gethostname()
    is_crit = alert["severity"] == "CRITICAL"
    icon = "🚨" if is_crit else "⚠️"
    summary = f"{icon} **NetPulse [{alert['severity']}]** on `{hostname}` — {alert['message']} (`{alert['timestamp']}`)"

    payload = {
        "text": summary,     # Slack format
        "content": summary,  # Discord format
        "embeds": [
            {
                "title": f"{icon} NetPulse Incident: {alert['metric']}",
                "description": alert["message"],
                "color": 15548997 if is_crit else 16705372,
                "fields": [
                    {"name": "Host", "value": hostname, "inline": True},
                    {"name": "Severity", "value": alert["severity"], "inline": True},
                    {"name": "Timestamp", "value": alert["timestamp"], "inline": True},
                ],
            }
        ],
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "NetPulse-Telemetry/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=4.0) as resp:
        resp.read()


async def dispatch_webhooks_async(alerts: list[dict]):
    cfg = await asyncio.to_thread(get_webhook_config)
    url = cfg.get("url", "")
    if not url:
        return

    for alert in alerts:
        if cfg.get("critical_only") and alert["severity"] != "CRITICAL":
            continue
        try:
            await asyncio.to_thread(send_webhook_sync, url, alert)
        except Exception:
            pass


def persist_and_evaluate(snapshot: dict) -> list[dict]:
    if history_state["enabled"]:
        record_telemetry_sample(snapshot)

    if not thresholds["enabled"]:
        return []

    triggered = []
    cpu_val = snapshot.get("cpu", {}).get("overall", 0.0)
    mem_val = snapshot.get("memory", {}).get("percent", 0.0)
    dns_val = snapshot.get("network", {}).get("latency_ms")

    a1 = log_alert_if_needed("CPU Utilization", cpu_val, thresholds["cpu"], "%")
    a2 = log_alert_if_needed("Memory Usage", mem_val, thresholds["memory"], "%")
    if a1:
        triggered.append(a1)
    if a2:
        triggered.append(a2)
    if dns_val is not None:
        a3 = log_alert_if_needed("DNS Latency", dns_val, thresholds["dns_ms"], "ms")
        if a3:
            triggered.append(a3)
    return triggered



class AnomalyToggleConfig(BaseModel):
    enabled: bool


@app.post("/api/anomaly/toggle")
def toggle_anomaly(config: AnomalyToggleConfig):
    _anomaly_detector.set_enabled(config.enabled)
    return _anomaly_detector.get_status_payload()


@app.post("/api/anomaly/start")
def start_anomaly():
    _anomaly_detector.start()
    return _anomaly_detector.get_status_payload()


@app.post("/api/anomaly/stop")
def stop_anomaly():
    _anomaly_detector.stop()
    return _anomaly_detector.get_status_payload()



@app.get("/metrics")
async def prometheus_metrics():
    snap = _latest_snapshot_cache
    if snap is None:
        snap = await asyncio.to_thread(get_system_metrics)
        snap["anomaly"] = _anomaly_detector.score(snap)
    body = format_prometheus_metrics(snap)
    return PlainTextResponse(content=body, media_type="text/plain; version=0.0.4; charset=utf-8")


@app.get("/api/health")
def health_check():
    return {"status": "online", "pid": os.getpid()}


@app.get("/api/webhook")
def read_webhook():
    return get_webhook_config()


@app.post("/api/webhook")
def update_webhook(config: WebhookConfig):
    save_webhook_config(config.url, config.critical_only)
    return {"status": "saved", "config": get_webhook_config()}


@app.post("/api/webhook/test")
def test_webhook():
    cfg = get_webhook_config()
    url = cfg.get("url", "")
    if not url:
        raise HTTPException(status_code=400, detail="Enter and save a Discord or Slack webhook URL first.")

    sample_alert = {
        "severity": "CRITICAL",
        "metric": "Webhook Connectivity Test",
        "message": "Test incident alert from NetPulse Telemetry Engine.",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    try:
        send_webhook_sync(url, sample_alert)
        return {"status": "sent"}
    except urllib.error.HTTPError as e:
        raise HTTPException(status_code=400, detail=f"Webhook server returned HTTP {e.code}.")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to reach webhook URL: {str(e)}")


@app.get("/api/history/config")
def read_history_config():
    return history_state


@app.post("/api/history/config")
def update_history_config(config: HistoryConfig):
    history_state["enabled"] = config.enabled
    set_history_enabled(config.enabled)
    return {"status": "updated", "enabled": history_state["enabled"]}


@app.get("/api/history")
def read_history(minutes: int = Query(15, ge=1, le=1440)):
    return {"minutes": minutes, "points": get_telemetry_history(minutes=minutes)}


@app.get("/api/thresholds")
def read_thresholds():
    return thresholds


@app.post("/api/thresholds")
def update_thresholds(config: ThresholdConfig):
    thresholds["cpu"] = config.cpu
    thresholds["memory"] = config.memory
    thresholds["dns_ms"] = config.dns_ms
    thresholds["enabled"] = config.enabled
    set_alerts_enabled(config.enabled)
    return {"status": "updated", "thresholds": thresholds}


@app.get("/api/alerts")
def read_alerts():
    return {"alerts": get_recent_alerts()}


@app.delete("/api/alerts")
def delete_alerts():
    clear_alerts()
    return {"status": "cleared"}


@app.get("/api/alerts/export.csv")
def download_alerts_csv():
    csv_data = export_alerts_csv()
    return PlainTextResponse(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=netpulse_incidents.csv"},
    )


@app.post("/api/process/{pid}/{action}")
def control_process(pid: int, action: str):
    if action not in ("suspend", "resume", "kill"):
        raise HTTPException(status_code=400, detail="Invalid action. Use suspend, resume, or kill.")

    if pid in (0, 1, 4, os.getpid()):
        raise HTTPException(status_code=403, detail="Protected Windows kernel or NetPulse PID cannot be modified.")

    try:
        proc = psutil.Process(pid)
        proc_name = proc.name()

        if proc_name.lower() in PROTECTED_PROCESS_NAMES:
            raise HTTPException(
                status_code=403,
                detail=f"Protected Windows system process ({proc_name}) cannot be modified.",
            )

        if action == "suspend":
            proc.suspend()
            return {"status": "suspended", "pid": pid, "name": proc_name}
        elif action == "resume":
            proc.resume()
            return {"status": "running", "pid": pid, "name": proc_name}
        elif action == "kill":
            proc.terminate()
            return {"status": "terminated", "pid": pid, "name": proc_name}

    except HTTPException:
        raise
    except psutil.NoSuchProcess:
        raise HTTPException(status_code=404, detail=f"Process {pid} no longer exists.")
    except psutil.AccessDenied:
        raise HTTPException(
            status_code=403,
            detail=f"Access denied for PID {pid} (run backend as Administrator to control elevated processes).",
        )


@app.websocket("/ws/telemetry")
async def telemetry_websocket(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            snapshot = await asyncio.to_thread(get_system_metrics)
            triggered = await asyncio.to_thread(persist_and_evaluate, snapshot)

            if triggered:
                asyncio.create_task(dispatch_webhooks_async(triggered))

            snapshot["thresholds"] = thresholds
            snapshot["history_enabled"] = history_state["enabled"]
            snapshot["new_alerts"] = triggered

            global _latest_snapshot_cache
            snapshot["anomaly"] = _anomaly_detector.score(snapshot)
            _latest_snapshot_cache = snapshot
            await websocket.send_json(snapshot)
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        pass
    except Exception:
        traceback.print_exc()


@app.get("/api/snapshot")
async def live_snapshot():
    snap = _latest_snapshot_cache
    if snap is None:
        snap = await asyncio.to_thread(get_system_metrics)
        snap["anomaly"] = _anomaly_detector.score(snap)
    return snap


# --- Bundled Frontend Static Serving ---
_BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
_FRONTEND_DIST = _BASE_DIR / "frontend" / "dist"
print(f"[NetPulse] Frontend dist: {_FRONTEND_DIST} (exists={_FRONTEND_DIST.exists()})", flush=True)

if _FRONTEND_DIST.exists():
    _assets_dir = _FRONTEND_DIST / "assets"
    if _assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    @app.get("/")
    async def serve_index():
        return FileResponse(str(_FRONTEND_DIST / "index.html"))

    @app.get("/{full_path:path}")
    async def serve_spa_fallback(full_path: str):
        if full_path.startswith(("api/", "ws/", "metrics", "docs", "redoc", "openapi.json")):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if candidate.is_file() and _FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(str(candidate))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))
