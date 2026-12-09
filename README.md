# NetPulse — Real-Time OS Telemetry, Process Control & Incident Engine

A full-stack system observability and process management dashboard that streams live multi-core CPU utilization, memory consumption, active TCP sockets, reverse-DNS targets, and DNS round-trip latency from the OS kernel to a React interface over full-duplex WebSockets (`~1.6 KB/frame` at `1Hz`), backed by an opt-in SQLite incident and historical replay engine.

---

## Features
- **1Hz Live Telemetry Streaming:** Non-blocking WebSocket pipeline built with FastAPI, `asyncio`, and `psutil` for real-time kernel and network metric sampling.
- **Per-Core & System Metrics:** Overall CPU load, logical thread breakdown, RAM usage, upload/download bandwidth throughput (`KB/s`), and TCP/53 DNS round-trip latency (`8.8.8.8`).
- **Interactive Task Manager & Process Control:**
  - Live sorting across PID, process name, state, CPU %, RAM %, memory (`MB`), active TCP socket count, and resolved remote DNS hostnames (via `ThreadPoolExecutor`).
  - Instant search filtering and `Top 10` / `All (60)` view toggles.
  - Safe **Suspend**, **Resume**, and **Kill** actions protected by a kernel and critical OS process guard (`System`, `Registry`, `csrss.exe`, `lsass.exe`, `dwm.exe`, `explorer.exe`, and the backend's own PID).
- **Opt-In SQLite Incident & Alert Engine:**
  - Configurable CPU, RAM, and DNS latency thresholds with a persistent `ON/OFF` toggle (defaults to `OFF` to conserve disk I/O), **Apply Rules**, and **Clear Rules** reset.
  - 15-second per-metric cooldown deduplication (`WARNING` vs. `CRITICAL` severity) and one-click **CSV Export** (`netpulse_incidents.csv`).
- **Opt-In 24-Hour Historical Telemetry Replay:**
  - Toggleable 5-second background sampling (`History ON/OFF`, defaults to `OFF`) with automatic 24-hour retention pruning and downsampled chart views (`Live (1s)`, `15m`, `1h`, `24h`).
- **Asynchronous Discord & Slack Webhook Alerts:**
  - Zero-dependency background webhook dispatcher (`urllib.request` via `asyncio.create_task` + `asyncio.to_thread`) with rich embeds, `CRITICAL only` filtering, and a built-in connectivity test button.
- **One-Click Windows Launcher & Docker Support:** Includes `start.bat` for instant local startup on Windows alongside a containerized Docker option (`--pid=host`).

---

## System Architecture

```text
+-------------------------------------------------------------------+
|                        React + Vite Frontend                      |
|  - WebSocket Client (1Hz Live Stream + Auto-Reconnect)            |
|  - Memoized Recharts AreaChart (Live 30s & 15m/1h/24h Replay)     |
|  - Task Manager Table (Sort, Filter, Suspend/Resume/Kill)         |
|  - Threshold Rules, SQLite Incident Log & Webhook Config          |
+---------------------------------+---------------------------------+
                                  |  WebSocket (/ws/telemetry) & REST
                                  v
+-------------------------------------------------------------------+
|                         FastAPI Backend                           |
|  - Async Event Loop (1Hz broadcast without UI/IO blocking)        |
|  - asyncio.to_thread() -> psutil OS & Process Metrics Collector   |
|  - ThreadPoolExecutor  -> Non-Blocking Reverse-DNS Lookups        |
|  - PID & Critical Process Guard -> Safe Suspend / Resume / Kill   |
|  - Background Task     -> Discord / Slack Webhook Dispatcher      |
+---------------------------------+---------------------------------+
                                  |  Thread-Safe SQLite Writes
                                  v
+-------------------------------------------------------------------+
|                     SQLite Storage (netpulse.db)                  |
|  - alerts            (Threshold breaches, severity, CSV export)   |
|  - telemetry_history (5s samples with 24h auto-pruning)           |
|  - settings          (Persistent toggles & webhook configuration) |
+-------------------------------------------------------------------+
```

---

## Tech Stack
- **Backend:** Python 3.12, FastAPI, Uvicorn, WebSockets, `psutil`, SQLite3, `asyncio`
- **Frontend:** React.js (Vite), Tailwind CSS, Recharts, Lucide Icons
- **DevOps & Tooling:** Docker, Windows Batch (`start.bat`)

---

## Project Structure
```text
netpulse/
├── backend/
│   ├── collector.py       # Non-blocking OS & network sampling + reverse-DNS ThreadPoolExecutor
│   ├── database.py        # SQLite schema, 15s alert cooldown, 24h history pruning & CSV export
│   ├── main.py            # FastAPI server, WebSocket stream, process guard & webhook dispatcher
│   ├── Dockerfile         # Container configuration for the telemetry API
│   └── .dockerignore
├── frontend/
│   ├── src/
│   │   ├── App.jsx        # Memoized charts, Task Manager table, rules & incident controls
│   │   └── index.css      # Tailwind CSS configuration
│   ├── package.json
│   └── vite.config.js
├── start.bat              # One-click Windows launcher (cleans port 8000 & opens dashboard)
└── README.md
```

---

## How to Run Locally

### 1. Clone the Repository
```bash
git clone https://github.com/Mayur152/netpulse-telemetry.git
cd netpulse-telemetry
```

### 2. Quick Launch on Windows (`start.bat`)
After installing Python and Node dependencies once (see Steps 3 & 4), double-click **`start.bat`** in the project root (or run `.\start.bat` in PowerShell). It clears any stale listener on port `8000`, launches both Uvicorn and Vite servers, and opens **`http://localhost:5173`** automatically.

*(Tip: Run `start.bat` or your terminal as **Administrator** if you want to suspend or terminate elevated Windows processes.)*

### 3. Start the Backend Manually (Choose Option A or B)

#### Option A: Run Natively with Python (Recommended for Full Windows Process Control)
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

#### Option B: Run via Docker
*Requires [Docker Desktop](https://www.docker.com/products/docker-desktop/) running.*
```bash
cd backend
docker build -t netpulse-backend .
docker run -d --name netpulse-api --pid=host -p 8000:8000 netpulse-backend
```
*(To stop and remove the container later: `docker stop netpulse-api && docker rm netpulse-api`)*

### 4. Start the Frontend (Open a New Terminal)
*Requires Node.js 18+.*
```bash
cd frontend
npm install
npm run dev
```

### 5. Open the Dashboard
1. Open **http://localhost:5173** in your browser.
2. Verify the top-right status badge turns green (**`Connected (Live 1s)`**) and live metrics begin streaming.

---

## API & WebSocket Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `WS` | `/ws/telemetry` | Streams live 1Hz OS, per-core CPU, RAM, network, process, and alert snapshots |
| `GET` | `/api/health` | Returns backend status and server PID |
| `POST` | `/api/process/{pid}/{action}` | Executes `suspend`, `resume`, or `kill` with Windows system PID protection |
| `GET` / `POST` | `/api/thresholds` | Reads or updates CPU/RAM/DNS alert rules and persistent `enabled` state |
| `GET` / `DELETE` | `/api/alerts` | Fetches recent SQLite incident logs or clears history |
| `GET` | `/api/alerts/export.csv` | Downloads stored incidents as `netpulse_incidents.csv` |
| `GET` / `POST` | `/api/history/config` | Toggles background 5-second SQLite telemetry recording (`ON`/`OFF`) |
| `GET` | `/api/history?minutes=15` | Queries stored historical telemetry (`1` to `1440` minutes) |
| `GET` / `POST` | `/api/webhook` | Reads or saves Discord/Slack webhook URL and `critical_only` filter |
| `POST` | `/api/webhook/test` | Sends a test incident embed to the configured webhook URL |
