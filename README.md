# NetPulse — Real-Time OS & Network Telemetry Dashboard

A full-stack system observability dashboard that streams live multi-core CPU utilization, memory consumption, active TCP sockets, and DNS round-trip latency from the OS kernel to a React interface over full-duplex WebSockets (~1.6 KB/frame at 1Hz).

## Features
- **Live Telemetry Streaming:** 1Hz WebSocket pipeline built with FastAPI and `psutil` for non-blocking kernel metric sampling.
- **Per-Core & System Metrics:** Real-time overall CPU load, logical thread breakdown, and memory usage tracking with semantic threshold alerts.
- **Network & Socket Inspection:** Live upload/download bandwidth throughput (KB/s), TCP/53 DNS round-trip latency probing, and active socket/process tables.
- **Containerized Backend:** Ready-to-run Docker image supporting host-level process and CPU visibility (`--pid=host`).

## Tech Stack
- **Backend:** Python 3.12, FastAPI, Uvicorn, WebSockets, `psutil`
- **Frontend:** React.js (Vite), Tailwind CSS, Recharts, Lucide Icons
- **DevOps:** Docker

---

## Project Structure
```text
netpulse/
├── backend/
│   ├── collector.py       # Non-blocking OS & network telemetry sampling
│   ├── main.py            # FastAPI server & WebSocket endpoint (/ws/telemetry)
│   ├── Dockerfile         # Container configuration for the telemetry API
│   └── .dockerignore
└── frontend/
    ├── src/
    │   ├── App.jsx        # Real-time WebSocket client & telemetry UI
    │   └── index.css      # Tailwind CSS configuration
    ├── package.json
    └── vite.config.js
```

---

## How to Run Locally

### 1. Clone the Repository
```bash
git clone https://github.com/Mayur152/netpulse-telemetry.git
cd netpulse-telemetry
```

### 2. Start the Backend (Choose Option A or B)

#### Option A: Run via Docker (Recommended)
*Requires [Docker Desktop](https://www.docker.com/products/docker-desktop/) running.*
```bash
cd backend
docker build -t netpulse-backend .
docker run -d --name netpulse-api --pid=host -p 8000:8000 netpulse-backend
```
*(To stop and remove the container later: `docker stop netpulse-api && docker rm netpulse-api`)*

#### Option B: Run Natively with Python
*Requires Python 3.10+.*
```bash
cd backend
python -m venv venv

# Activate virtual environment:
# Windows (PowerShell):
venv\Scripts\activate
# macOS / Linux:
# source venv/bin/activate

pip install fastapi uvicorn psutil websockets
uvicorn main:app --reload --port 8000
```
*(To stop it later press: `Ctrl+C`)*

### 3. Start the Frontend (Open a New Terminal)
*Requires Node.js 18+.*
```bash
cd frontend
npm install
npm run dev
```

### 4. Open the Dashboard
1. Open **http://localhost:5173** in your browser.
2. Verify the top-right status badge turns green (**`Connected (Live 1s)`**) and live metrics begin streaming.
