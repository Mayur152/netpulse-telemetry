# NetPulse — Real-Time OS Telemetry, Deep Packet Inspection, Anomaly Detection & Incident Engine

**NetPulse** is a full-stack Windows systems observability, L3/L4 packet inspection, behavioral anomaly scoring, and process control platform built with **FastAPI**, **React (Vite)**, **psutil**, **Scapy**, **scikit-learn**, and **SQLite**.

It streams multi-core CPU metrics, virtual memory usage, active TCP sockets, reverse-DNS endpoints, live network protocol distributions, and per-parameter anomaly scores from the OS kernel to a React dashboard over full-duplex WebSockets at **1Hz**, paired with an opt-in SQLite incident and 24-hour historical replay engine.

## Table of Contents

 1. [Core Capabilities](#core-capabilities)
 2. [System Architecture & Data Flow](#system-architecture--data-flow)
 3. [Deep Dive: Subsystems & Algorithms](#deep-dive-subsystems--algorithms)
 4. [Tech Stack](#tech-stack)
 5. [Project Structure](#project-structure)
 6. [Prerequisites & Installation](#prerequisites--installation)
 7. [Running NetPulse](#running-netpulse)
 8. [REST API & WebSocket Specification](#rest-api--websocket-specification)
 9. [SQLite Database Schema](#sqlite-database-schema)
10. [Security & Safety Guardrails](#security--safety-guardrails)
11. [Troubleshooting](#troubleshooting)

## Core Capabilities

### 1. 1Hz Non-Blocking Telemetry Pipeline
* **Kernel & Hardware Sampling (`collector.py`):** Captures overall CPU load, per-logical-thread utilization, physical RAM usage (`GB` and `%`), live download/upload bandwidth (`KB/s`), active `ESTABLISHED` TCP sockets (`netstat`), NIC packet drops/errors, and TCP/53 DNS round-trip latency (`8.8.8.8`).
* **Non-Blocking Reverse-DNS Resolution:** Uses a dedicated 4-worker `ThreadPoolExecutor` with in-memory caching and deduplication so `socket.gethostbyaddr()` lookups never stall the 1-second WebSocket broadcast loop.

### 2. Deep Packet Inspection (DPI) & Top Bandwidth Talkers (`sniffer.py`)
* **Background Packet Capture:** Runs Scapy's `AsyncSniffer` in an isolated daemon thread with a rolling 10-second sliding window (`WINDOW_SECONDS = 10`).
* **L3/L4 Protocol Classification:** Categorizes live traffic into `HTTPS / TLS` (TCP/443), `QUIC / HTTP3` (UDP/443), `DNS / mDNS` (TCP/UDP 53 & 5353), `HTTP` (TCP 80/8080), `SSH / RDP` (TCP 22/3389), `ICMP (Ping)`, `TCP Other`, and `UDP Other`.
* **External Endpoint Ranking:** Filters out private, loopback, link-local, and multicast ranges (`ipaddress`) to rank the top 8 external IP talkers by byte volume, packet count, and `KB/s`, resolving hostnames asynchronously in background threads.

### 3. Per-Parameter Behavioral Anomaly Detection (`anomaly.py`)
* **7 Independent Score Cards:** Evaluates **Overall**, **CPU**, **RAM**, **Download**, **Upload**, **DNS RTT**, and **Packet Rate (`pkt/s`)** independently so you can immediately identify which subsystem deviated from its baseline.
* **Hybrid Statistical + ML Scoring:**
  * **Robust MAD Z-Score:** Computes median and scaled Median Absolute Deviation ($1.4826 \times \text{MAD}$) over a rolling 180-second window so transient spikes do not corrupt the baseline.
  * **Isolation Forest (`scikit-learn`):** Fits an `IsolationForest` (`n_estimators=60`, `contamination=0.06`) on the 6-dimensional feature vector once 25 warm-up samples are collected, refitting every 15 ticks and blending statistical + ML anomaly scores (`55% MAD + 45% Isolation Forest`, with automatic pure-Python MAD fallback if `scikit-learn` is unavailable).
* **Explicit Lifecycle Controls:**
  * **ON / OFF Switch:** Defaults to `OFF`; turning `OFF` clears all learned samples so toggling `ON` again guarantees a clean recalibration.
  * **Start (25s Baseline) & Stop:** Initiates the 25-second calibration phase and allows halting calibration mid-run; once monitoring begins (`25/25s`), the **Stop** button automatically disables.

### 4. Interactive Task Manager & Windows Process Control
* **Live Process Table:** Displays up to 60 processes sorted by CPU/RAM with normalized multi-core CPU percentages, RSS memory (`MB`), active TCP socket counts, and resolved remote DNS targets.
* **Search, Sort & View Controls:** Instant filtering by process name, PID, or DNS hostname, multi-column ascending/descending sorting, and `Top 10` / `All (60)` toggles.
* **Process Actions:** Supports **Suspend** (`psutil.Process.suspend()`), **Resume** (`resume()`), and **Kill** (`terminate()`) protected by a kernel and critical OS process blocklist.

### 5. Opt-In SQLite Incident Engine, 24h Replay & Webhooks (`database.py`)
* **Threshold Alerting (`ON/OFF`, Default `OFF`):** Evaluates CPU %, RAM %, and DNS latency (`ms`) against live rules with a 15-second per-metric cooldown deduplicator (`WARNING` vs. `CRITICAL` severity at `1.2x` threshold) and one-click CSV export (`netpulse_incidents.csv`).
* **Historical Telemetry Replay (`ON/OFF`, Default `OFF`):** Records downsampled 5-second snapshots into SQLite with automatic 24-hour retention pruning and interactive `Live (1s)`, `15m`, `1h`, and `24h` chart modes.
* **Discord & Slack Webhook Dispatcher:** Zero-dependency `urllib.request` background worker (`asyncio.create_task` + `asyncio.to_thread`) supporting rich embeds, `CRITICAL only` filtering, and live test alerts.

## System Architecture & Data Flow

```text
+-----------------------------------------------------------------------------+
|                           React 18 + Vite Frontend                          |
|  - WebSocket Client (1Hz Live Stream + Exponential/Fixed Auto-Reconnect)    |
|  - Memoized Recharts AreaChart (React.memo + 350ms Linear Interpolation)    |
|  - Per-Parameter Anomaly Grid (ON/OFF Switch + Start/Stop 25s Calibration)  |
|  - Deep Packet Inspection Panel (Protocol Bars + Top External Talkers)      |
|  - Task Manager Table (Sort, Search, Top 10/All, Suspend/Resume/Kill)       |
|  - Threshold Rules, SQLite Incident Log, CSV Export & Webhook Config        |
+--------------------------------------+--------------------------------------+
                                       |  WebSocket (/ws/telemetry) & REST
                                       v
+-----------------------------------------------------------------------------+
|                            FastAPI Async Server                             |
|  - Lifespan Manager -> Initializes SQLite & restores persistent toggles     |
|  - 1Hz Telemetry Loop -> Offloads blocking OS/DB work via asyncio.to_thread |
|  - Process Guard -> Blocks PIDs 0/1/4, self PID & Windows system binaries   |
|  - Async Webhook Worker -> Dispatches Discord/Slack JSON embeds off-loop    |
+----------+---------------------------+---------------------------+----------+
           |                           |                           |
           v                           v                           v
+---------------------+   +-------------------------+   +---------------------+
|    collector.py     |   |       sniffer.py        |   |     anomaly.py      |
| - psutil CPU/RAM/IO |   | - Scapy AsyncSniffer    |   | - 180s Rolling Ring |
| - TCP Socket Map    |   | - 10s Sliding Buckets   |   | - MAD Z-Score +     |
| - ThreadPool DNS    |   | - L3/L4 Port Classifier |   |   Isolation Forest  |
+---------------------+   +-------------------------+   +---------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
|                       SQLite Persistence (netpulse.db)                      |
|  - alerts            : Timestamped threshold breaches, severity, CSV export |
|  - telemetry_history : 5s downsampled CPU/RAM/Net/DNS with 24h auto-pruning |
|  - settings          : Persistent ON/OFF toggles & webhook URL config       |
+-----------------------------------------------------------------------------+
```

## Deep Dive: Subsystems & Algorithms

### Anomaly Scoring Formula (`anomaly.py`)
1. **Per-Feature Robust Z-Score:**
   For each feature $x_i \in \{\text{CPU}, \text{RAM}, \text{Download}, \text{Upload}, \text{DNS RTT}, \text{PPS}\}$ with rolling history $H_i$ ($|H_i| \le 180$):
   $$\text{scale}_i = \max\left(1.4826 \cdot \text{median}(|H_i - \text{median}(H_i)|),\ \sigma(H_i),\ 0.15 \cdot |\text{median}(H_i)|,\ 1.0\right)$$
   $$z_i = \frac{x_i - \text{median}(H_i)}{\text{scale}_i}, \quad \text{score}_i = \min\left(100,\ \text{round}(\max(0, z_i) \times 22)\right)$$
2. **Combined Multivariate Score:**
   * Statistical component: $S_{\text{stat}} = \min(100,\ 16 \cdot z_{(1)} + 6 \cdot z_{(2)})$ where $z_{(1)}, z_{(2)}$ are the two highest positive z-scores.
   * ML component (`IsolationForest` decision function $d(x)$): $S_{\text{iso}} = \text{clamp}((0.15 - d(x)) \times 260,\ 0,\ 100)$.
   * Final blended score: $S_{\text{overall}} = \text{round}(0.55 \cdot S_{\text{stat}} + 0.45 \cdot S_{\text{iso}})$.
   * Severity thresholds: `< 40%` = `NORMAL`, `40%–69%` = `ELEVATED`, `>= 70%` = `ANOMALY`.

### Alert Deduplication & Severity (`database.py`)
* **Cooldown:** Identical metrics are suppressed for **15 seconds** (`COOLDOWN_SECONDS = 15`) after logging an alert to prevent alert floods during sustained load.
* **Severity Escalation:** Values exceeding `threshold * 1.2` (or `>= 95%` for CPU/RAM) are classified as **`CRITICAL`**; breaches between `1.0x` and `1.2x` are classified as **`WARNING`**.

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend API & Streaming** | Python 3.12, FastAPI, Uvicorn, WebSockets, Pydantic, `asyncio` |
| **System & Network Telemetry** | `psutil`, `scapy` (with Windows Npcap driver), `socket`, `ipaddress`, `ThreadPoolExecutor` |
| **Anomaly Detection** | `scikit-learn` (`IsolationForest`), `numpy`, Python `statistics` (Median/MAD fallback) |
| **Persistence** | SQLite3 (`netpulse.db` with thread-safe `threading.Lock`) |
| **Frontend UI** | React 18, Vite, Tailwind CSS, Recharts (`React.memo` optimized), Lucide React Icons |
| **Deployment & Tooling** | Windows Batch (`start.bat`), Docker (`--pid=host`) |

## Project Structure

```text
netpulse/
├── backend/
│   ├── anomaly.py         # Per-parameter & overall MAD Z-Score + Isolation Forest engine
│   ├── collector.py       # Non-blocking psutil OS/process sampler & reverse-DNS pool
│   ├── database.py        # SQLite schema, 15s cooldown alerts, 24h history pruning & CSV export
│   ├── main.py            # FastAPI app, WebSocket loop, process guard & webhook dispatcher
│   ├── sniffer.py         # Scapy AsyncSniffer thread, protocol classifier & top IP talkers
│   ├── Dockerfile         # Container image definition for backend API
│   └── .dockerignore
├── frontend/
│   ├── src/
│   │   ├── App.jsx        # Memoized charts, anomaly grid, DPI panels, Task Manager & logs
│   │   ├── main.jsx       # React root mount
│   │   └── index.css      # Tailwind CSS entry
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── start.bat              # One-click Windows launcher (cleans port 8000 & opens browser)
└── README.md
```

## Prerequisites & Installation

### System Requirements
* **OS:** Windows 10 or Windows 11 (64-bit)
* **Python:** 3.10+ (`python --version`)
* **Node.js:** 18+ (`node --version`)
* **Npcap (Required for Live DPI Packet Sniffing on Windows):** Download and install [Npcap](https://npcap.com/) with default settings so Scapy can capture L2/L3 packets.

### 1. Clone the Repository
```bash
git clone https://github.com/Mayur152/netpulse-telemetry.git
cd netpulse-telemetry
```

### 2. Install Backend Dependencies
```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install fastapi uvicorn psutil websockets scapy scikit-learn numpy
```

### 3. Install Frontend Dependencies
```powershell
cd ..\frontend
npm install
```

## Running NetPulse

### Option A: One-Click Windows Launch (`start.bat` — Recommended)
1. Right-click **`start.bat`** in the project root and select **Run as administrator**.
   *(Administrator privileges allow Scapy to open raw network interfaces for DPI and allow `psutil` to suspend/terminate elevated processes.)*
2. `start.bat` automatically:
   * Terminates any stale process holding port `8000`.
   * Starts the FastAPI backend (`http://127.0.0.1:8000`).
   * Starts the Vite frontend (`http://localhost:5173`) and opens your browser.

### Option B: Manual Terminal Startup
**Terminal 1 (Administrator PowerShell — Backend):**
```powershell
cd backend
.\venv\Scripts\activate
uvicorn main:app --reload --port 8000
```

**Terminal 2 (PowerShell — Frontend):**
```powershell
cd frontend
npm run dev
```
*(To stop either terminal server later, press `Ctrl+C`.)*

### Option C: Docker Backend Container
*Requires [Docker Desktop](https://www.docker.com/products/docker-desktop/) running.*
```bash
cd backend
docker build -t netpulse-backend .
docker run -d --name netpulse-api --pid=host -p 8000:8000 netpulse-backend
```
*(To stop and remove the container later: `docker stop netpulse-api && docker rm netpulse-api`)*

*(Note: Inside a Windows Docker Desktop VM, `--pid=host` and `AsyncSniffer` observe the Linux container VM's processes and virtual NIC rather than the Windows host.)*

## REST API & WebSocket Specification

### Real-Time Stream
| Protocol | Path | Rate | Payload Summary |
| :--- | :--- | :--- | :--- |
| `WS` | `/ws/telemetry` | `1Hz` | Full telemetry snapshot: `timestamp`, `cpu`, `memory`, `network`, `dpi`, `anomaly`, `top_processes`, `thresholds`, `history_enabled`, `new_alerts` |

### Anomaly Detection Endpoints
| Method | Endpoint | Body / Query | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/anomaly/toggle` | `{"enabled": true\|false}` | Powers anomaly engine `ON` or `OFF` (wipes baseline buffers on `OFF`) |
| `POST` | `/api/anomaly/start` | — | Starts or restarts the 25-second baseline calibration window |
| `POST` | `/api/anomaly/stop` | — | Stops active baseline calibration mid-run |

### Process Control Endpoints
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/process/{pid}/suspend` | Suspends a non-system process (`SIGSTOP` / Windows `NtSuspendProcess`) |
| `POST` | `/api/process/{pid}/resume` | Resumes a suspended process |
| `POST` | `/api/process/{pid}/kill` | Terminates a non-system process |

### Thresholds, Incidents, History & Webhooks
| Method | Endpoint | Body / Query | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | — | Returns `{"status": "online", "pid": <int>}` |
| `GET` / `POST` | `/api/thresholds` | `{"cpu": 80, "memory": 85, "dns_ms": 120, "enabled": false}` | Reads or updates alert rules and persistent `ON/OFF` toggle |
| `GET` / `DELETE` | `/api/alerts` | — | Fetches up to 50 recent SQLite alerts or clears the `alerts` table |
| `GET` | `/api/alerts/export.csv` | — | Streams all logged incidents as `netpulse_incidents.csv` |
| `GET` / `POST` | `/api/history/config` | `{"enabled": true\|false}` | Toggles 5-second background SQLite telemetry recording (`ON/OFF`) |
| `GET` | `/api/history` | `?minutes=15` (`1..1440`) | Returns downsampled historical CPU, RAM, throughput & DNS points |
| `GET` / `POST` | `/api/webhook` | `{"url": "...", "critical_only": false}` | Reads or persists Discord/Slack webhook configuration |
| `POST` | `/api/webhook/test` | — | Sends a sample `CRITICAL` embed to verify webhook connectivity |

## SQLite Database Schema

NetPulse stores all persistent state locally in `backend/netpulse.db`:

* **`alerts`:** `id` (PK), `timestamp`, `metric`, `value`, `threshold`, `severity` (`WARNING` / `CRITICAL`), `message`
* **`telemetry_history`:** `id` (PK), `epoch` (indexed), `timestamp`, `cpu`, `ram`, `down_kbps`, `up_kbps`, `dns_ms` *(sampled every 5s when History is ON; rows older than 24 hours are automatically pruned)*
* **`settings`:** `key` (PK), `value` *(stores `alerts_enabled`, `history_enabled`, `webhook_url`, and `webhook_critical_only`)*

## Security & Safety Guardrails

* **Critical OS Process Protection:** `/api/process/{pid}/{action}` explicitly blocks kernel PIDs (`0`, `1`, `4`), the backend server's own PID (`os.getpid()`), and critical Windows binaries (`System`, `Registry`, `smss.exe`, `csrss.exe`, `wininit.exe`, `services.exe`, `lsass.exe`, `svchost.exe`, `winlogon.exe`, `dwm.exe`, `explorer.exe`) with HTTP `403`.
* **Disk I/O Conservation by Default:** Both SQLite incident logging (`Incident Alert Thresholds`) and 5-second historical recording (`History ON/OFF`) default to **`OFF`** on fresh installs until explicitly enabled.
* **Bounded Memory Buffers:** All in-memory sliding windows (`180s` anomaly history, `10s` DPI packet buckets, `30` DNS in-flight lookups, `30s` live chart points) enforce strict upper bounds to prevent unbounded memory growth.

## Troubleshooting

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| **DPI card shows `Packet Capture Inactive`** | Backend is not running as Administrator or Npcap is missing | Install [Npcap](https://npcap.com/) and run `start.bat` or PowerShell as **Administrator** |
| **Process Suspend/Kill returns `Access denied`** | Target process runs at higher integrity level | Restart backend terminal or `start.bat` as **Administrator** |
| **Dashboard stuck on `Reconnecting...`** | Stale Python process occupying port `8000` | Run `start.bat` (auto-kills stale port `8000` PIDs) or run `taskkill /F /IM python.exe` |
| **Anomaly panel stays `OFF` after refresh** | Anomaly engine intentionally resets to `OFF` on restart to avoid stale baselines | Toggle the switch **ON** and click **Start (25s Baseline)** |