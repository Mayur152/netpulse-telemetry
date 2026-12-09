import asyncio
import os
import traceback
import psutil
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from collector import get_system_metrics

app = FastAPI(title="NetPulse Telemetry & Process Control")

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


@app.get("/api/health")
def health_check():
    return {"status": "online", "pid": os.getpid()}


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
            await websocket.send_json(snapshot)
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        pass
    except Exception:
        traceback.print_exc()
