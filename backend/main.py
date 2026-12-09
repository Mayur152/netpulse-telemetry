import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from collector import get_system_metrics

app = FastAPI(title="NetPulse Telemetry API")

# Allow our React frontend (running on a different port) to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {"status": "online", "service": "NetPulse Backend"}


@app.websocket("/ws/telemetry")
async def telemetry_websocket(websocket: WebSocket):
    await websocket.accept()
    # Prime non-blocking CPU reading
    get_system_metrics()
    try:
        while True:
            await asyncio.sleep(1.0)
            metrics = get_system_metrics()
            await websocket.send_json(metrics)
    except WebSocketDisconnect:
        print("Client disconnected from telemetry stream.")