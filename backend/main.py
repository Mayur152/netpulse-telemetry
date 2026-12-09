import asyncio
import os
import traceback
from contextlib import asynccontextmanager
import psutil
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from collector import get_system_metrics
from database import (
    init_db,
    record_telemetry_sample,
    get_telemetry_history,
    log_alert_if_needed,
    get_recent_alerts,
    clear_alerts,
    export_alerts_csv,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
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

thresholds = {
    "cpu": 80.0,
    "memory": 85.0,
    "dns_ms": 120.0,
}


class ThresholdConfig(BaseModel):
    cpu: float
    memory: float
    dns_ms: float


def persist_and_evaluate(snapshot: dict) -> list[dict]:
    record_telemetry_sample(snapshot)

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


@app.get("/api/health")
def health_check():
    return {"status": "online", "pid": os.getpid()}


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

            snapshot["thresholds"] = thresholds
            snapshot["new_alerts"] = triggered

            await websocket.send_json(snapshot)
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        pass
    except Exception:
        traceback.print_exc()
