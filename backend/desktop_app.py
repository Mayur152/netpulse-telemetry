from pathlib import Path
import asyncio
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import tkinter as tk
from tkinter import ttk, messagebox

if getattr(sys, "frozen", False):
    base_dir = sys._MEIPASS
    backend_dir = os.path.join(base_dir, "backend")
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
else:
    backend_dir = str(Path(__file__).resolve().parent)
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)

import uvicorn
from collector import get_system_metrics  # noqa: E402
import main as backend_main  # noqa: E402

API_BASE = "http://127.0.0.1:8000"


def _sampler_loop():
    while True:
        try:
            snap = get_system_metrics()
            triggered = backend_main.persist_and_evaluate(snap)
            if triggered:
                asyncio.run(backend_main.dispatch_webhooks_async(triggered))
            snap["anomaly"] = backend_main._anomaly_detector.score(snap)
            backend_main._latest_snapshot_cache = snap
        except Exception:
            pass
        time.sleep(1.0)


def _run_server():
    threading.Thread(target=_sampler_loop, daemon=True).start()
    uvicorn.run(backend_main.app, host="127.0.0.1", port=8000, log_level="error")


def _http_json(method: str, path: str, payload: dict | None = None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{API_BASE}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=2.5) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


class NetPulseNativeApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("NetPulse Telemetry ? Desktop Application")
        self.root.geometry("1140x740")
        self.root.minsize(900, 580)
        self.root.configure(bg="#0f172a")

        self._apply_styles()
        self._build_ui()

        threading.Thread(target=_run_server, daemon=True).start()
        self._poll_loop()

    def _apply_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("Dark.TFrame", background="#0f172a")
        style.configure("Card.TFrame", background="#1e293b")
        style.configure("Title.TLabel", background="#0f172a", foreground="#f8fafc", font=("Segoe UI", 16, "bold"))
        style.configure("Sub.TLabel", background="#0f172a", foreground="#94a3b8", font=("Segoe UI", 9))
        style.configure("CardTitle.TLabel", background="#1e293b", foreground="#94a3b8", font=("Segoe UI", 9, "bold"))
        style.configure("CardVal.TLabel", background="#1e293b", foreground="#f8fafc", font=("Segoe UI", 18, "bold"))
        style.configure("Status.TLabel", background="#1e293b", foreground="#34d399", font=("Segoe UI", 9, "bold"))
        style.configure("Treeview", background="#1e293b", foreground="#e2e8f0", fieldbackground="#1e293b", rowheight=24, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background="#0f172a", foreground="#cbd5e1", font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#334155")])

    def _build_ui(self):
        top = ttk.Frame(self.root, style="Dark.TFrame", padding=(16, 12))
        top.pack(fill="x")

        left_hdr = ttk.Frame(top, style="Dark.TFrame")
        left_hdr.pack(side="left")
        ttk.Label(left_hdr, text="NetPulse Telemetry", style="Title.TLabel").pack(anchor="w")
        ttk.Label(left_hdr, text="Native Windows System, Network & Anomaly Application", style="Sub.TLabel").pack(anchor="w")

        self.status_lbl = ttk.Label(top, text="Starting engine...", style="Status.TLabel", padding=(10, 6))
        self.status_lbl.pack(side="right")

        cards = ttk.Frame(self.root, style="Dark.TFrame", padding=(16, 4))
        cards.pack(fill="x")
        for i in range(4):
            cards.columnconfigure(i, weight=1, uniform="kpi")

        self.cpu_val = self._make_card(cards, 0, "CPU UTILIZATION", "--%")
        self.ram_val = self._make_card(cards, 1, "MEMORY (RAM)", "--%")
        self.net_val = self._make_card(cards, 2, "THROUGHPUT (DN / UP)", "-- / -- KB/s")
        self.dns_val = self._make_card(cards, 3, "DNS LATENCY (8.8.8.8)", "-- ms")

        ctrl = ttk.Frame(self.root, style="Dark.TFrame", padding=(16, 8))
        ctrl.pack(fill="x")

        self.alerts_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            ctrl,
            text="Enable SQLite Threshold Alerts",
            variable=self.alerts_var,
            command=self._toggle_alerts,
        ).pack(side="left", padx=(0, 14))

        ttk.Button(ctrl, text="Start 25s Anomaly Baseline", command=self._start_anomaly).pack(side="left", padx=(0, 10))
        ttk.Button(ctrl, text="Suspend Selected", command=lambda: self._proc_action("suspend")).pack(side="left", padx=(0, 6))
        ttk.Button(ctrl, text="Resume Selected", command=lambda: self._proc_action("resume")).pack(side="left", padx=(0, 6))
        ttk.Button(ctrl, text="Kill Selected", command=lambda: self._proc_action("kill")).pack(side="left")

        self.anomaly_lbl = ttk.Label(ctrl, text="Anomaly: OFF", style="Sub.TLabel")
        self.anomaly_lbl.pack(side="right")

        tabs = ttk.Notebook(self.root)
        tabs.pack(fill="both", expand=True, padx=16, pady=(4, 16))

        proc_tab = ttk.Frame(tabs, style="Card.TFrame", padding=8)
        inc_tab = ttk.Frame(tabs, style="Card.TFrame", padding=8)
        tabs.add(proc_tab, text="Live Processes")
        tabs.add(inc_tab, text="Incident Log")

        cols = ("pid", "name", "status", "cpu", "ram", "mem_mb", "sockets")
        self.proc_tree = ttk.Treeview(proc_tab, columns=cols, show="headings")
        headings = {
            "pid": ("PID", 75, "e"),
            "name": ("Process Name", 290, "w"),
            "status": ("State", 100, "center"),
            "cpu": ("CPU %", 90, "e"),
            "ram": ("RAM %", 90, "e"),
            "mem_mb": ("Memory (MB)", 110, "e"),
            "sockets": ("TCP Sockets", 100, "e"),
        }
        for col, (text, width, anchor) in headings.items():
            self.proc_tree.heading(col, text=text)
            self.proc_tree.column(col, width=width, anchor=anchor)
        self.proc_tree.pack(fill="both", expand=True)

        inc_cols = ("time", "severity", "message")
        self.inc_tree = ttk.Treeview(inc_tab, columns=inc_cols, show="headings")
        self.inc_tree.heading("time", text="Timestamp")
        self.inc_tree.heading("severity", text="Severity")
        self.inc_tree.heading("message", text="Details")
        self.inc_tree.column("time", width=170, anchor="w")
        self.inc_tree.column("severity", width=110, anchor="center")
        self.inc_tree.column("message", width=760, anchor="w")
        self.inc_tree.pack(fill="both", expand=True)

    def _make_card(self, parent, col: int, title: str, initial: str):
        frame = ttk.Frame(parent, style="Card.TFrame", padding=12)
        frame.grid(row=0, column=col, padx=5, sticky="nsew")
        ttk.Label(frame, text=title, style="CardTitle.TLabel").pack(anchor="w")
        lbl = ttk.Label(frame, text=initial, style="CardVal.TLabel")
        lbl.pack(anchor="w", pady=(6, 0))
        return lbl

    def _toggle_alerts(self):
        enabled = bool(self.alerts_var.get())
        try:
            _http_json("POST", "/api/thresholds", {"cpu": 80.0, "memory": 85.0, "dns_ms": 120.0, "enabled": enabled})
        except Exception as exc:
            messagebox.showerror("NetPulse", f"Could not update alert toggle: {exc}")

    def _start_anomaly(self):
        try:
            _http_json("POST", "/api/anomaly/toggle", {"enabled": True})
            _http_json("POST", "/api/anomaly/start", {})
            messagebox.showinfo("NetPulse", "Started 25-second anomaly baseline calibration.")
        except Exception as exc:
            messagebox.showerror("NetPulse", f"Could not start anomaly baseline: {exc}")

    def _selected_pid(self) -> tuple[int, str] | None:
        sel = self.proc_tree.selection()
        if not sel:
            messagebox.showwarning("NetPulse", "Select a process row first.")
            return None
        vals = self.proc_tree.item(sel[0], "values")
        return int(vals[0]), str(vals[1])

    def _proc_action(self, action: str):
        target = self._selected_pid()
        if not target:
            return
        pid, name = target
        try:
            res = _http_json("POST", f"/api/process/{pid}/{action}", {})
            messagebox.showinfo("NetPulse", f"{action.upper()} -> {name} (PID {pid}): {res.get('status', 'ok')}")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            messagebox.showerror("NetPulse", f"Action failed ({exc.code}): {detail}")
        except Exception as exc:
            messagebox.showerror("NetPulse", f"Action failed: {exc}")

    def _poll_loop(self):
        threading.Thread(target=self._fetch_once, daemon=True).start()
        self.root.after(1500, self._poll_loop)

    def _fetch_once(self):
        try:
            snap = _http_json("GET", "/api/snapshot")
            alerts_data = _http_json("GET", "/api/alerts")
            self.root.after(0, lambda: self._render(snap, alerts_data))
        except Exception:
            self.root.after(0, lambda: self.status_lbl.config(text="Starting engine..."))

    def _render(self, snap: dict, alerts_data: dict):
        self.status_lbl.config(text="Running (Native GUI)")

        cpu = snap.get("cpu", {}).get("overall", 0.0)
        ram = snap.get("memory", {}).get("percent", 0.0)
        net = snap.get("network", {})
        dn = net.get("download_kbps", 0.0)
        up = net.get("upload_kbps", 0.0)
        dns = net.get("latency_ms")

        self.cpu_val.config(text=f"{cpu:.1f}%")
        self.ram_val.config(text=f"{ram:.1f}%")
        self.net_val.config(text=f"{dn:.0f} / {up:.0f} KB/s")
        self.dns_val.config(text=f"{dns:.1f} ms" if dns is not None else "Timeout")

        anom = snap.get("anomaly", {})
        a_state = anom.get("state", "off")
        a_score = anom.get("overall_score", 0)
        if not anom.get("enabled"):
            self.anomaly_lbl.config(text="Anomaly: OFF")
        elif a_state == "warming_up":
            self.anomaly_lbl.config(text=f"Anomaly: Warming up ({anom.get('samples', 0)}/{anom.get('warmup_target', 25)}s)")
        else:
            self.anomaly_lbl.config(text=f"Anomaly: {a_score}% ({a_state})")

        self.proc_tree.delete(*self.proc_tree.get_children())
        for p in snap.get("top_processes", [])[:35]:
            self.proc_tree.insert(
                "",
                "end",
                values=(
                    p.get("pid", ""),
                    p.get("name", ""),
                    "Suspended" if p.get("status") == "stopped" else "Running",
                    f"{p.get('cpu_percent', 0.0):.1f}",
                    f"{p.get('memory_percent', 0.0):.1f}",
                    f"{p.get('memory_mb', 0.0):.1f}",
                    p.get("sockets", 0),
                ),
            )

        self.inc_tree.delete(*self.inc_tree.get_children())
        for a in alerts_data.get("alerts", [])[:50]:
            self.inc_tree.insert("", "end", values=(a.get("timestamp", ""), a.get("severity", ""), a.get("message", "")))


if __name__ == "__main__":
    root = tk.Tk()
    app_ui = NetPulseNativeApp(root)
    root.mainloop()
