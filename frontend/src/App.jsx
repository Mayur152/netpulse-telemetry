import { memo, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  Cpu,
  HardDrive,
  Wifi,
  Server,
  ArrowDown,
  ArrowUp,
  Globe,
  Search,
  ArrowUpDown,
  Pause,
  Play,
  XOctagon,
  CheckCircle2,
  XCircle,
  Bell,
  Sliders,
  Trash2,
  Download,
  History,
  RefreshCw,
  RotateCcw,
  Send,
  Webhook,
  ShieldAlert,
  Layers,
  Radio,
  Sparkles,
  Square,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";

const API_BASE = window.location.port === "5173" ? "http://127.0.0.1:8000" : window.location.origin;
const DEFAULT_THRESHOLDS = { cpu: 80, memory: 85, dns_ms: 120, enabled: false };

const PROTO_COLORS = {
  "HTTPS / TLS": "bg-indigo-500",
  "QUIC / HTTP3": "bg-cyan-400",
  "DNS / mDNS": "bg-amber-400",
  "DNS": "bg-amber-400",
  "HTTP": "bg-emerald-400",
  "SSH / RDP": "bg-rose-400",
  "ICMP (Ping)": "bg-purple-400",
  "UDP Other": "bg-sky-400",
  "TCP Other": "bg-slate-400",
};

const ANOMALY_ORDER = ["overall", "cpu", "ram", "down_kbps", "up_kbps", "dns_ms", "pps"];

const TelemetryChart = memo(function TelemetryChart({
  chartMode,
  activeChartData,
  historyEnabled,
  loadingHistory,
  onChartModeChange,
  onToggleHistory,
  onRefreshHistory,
}) {
  return (
    <div className="lg:col-span-2 bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2">
          <History className="w-4 h-4 text-indigo-400" />
          <h2 className="text-sm font-semibold text-slate-200">
            {chartMode === "live"
              ? "CPU & Memory Utilization (Live 30s Stream)"
              : `Historical Telemetry Replay — Last ${
                  chartMode === 1440 ? "24 Hours" : `${chartMode} Minutes`
                } (${activeChartData.length} samples)`}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            role="switch"
            aria-checked={historyEnabled}
            onClick={onToggleHistory}
            title={
              historyEnabled
                ? "15m/1h/24h SQLite recording is ON — click to pause and save disk I/O"
                : "15m/1h/24h SQLite recording is OFF — click to enable background sampling"
            }
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition-all cursor-pointer ${
              historyEnabled
                ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-300"
                : "bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200"
            }`}
          >
            <span
              className={`w-6 h-3 flex items-center rounded-full p-0.5 transition-colors ${
                historyEnabled ? "bg-emerald-500" : "bg-slate-700"
              }`}
            >
              <span
                className={`bg-white w-2 h-2 rounded-full shadow transform transition-transform ${
                  historyEnabled ? "translate-x-3" : "translate-x-0"
                }`}
              />
            </span>
            <span>History {historyEnabled ? "ON" : "OFF"}</span>
          </button>

          <div className="flex items-center bg-slate-950 p-1 rounded-lg border border-slate-800 text-[11px]">
            {[
              { id: "live", label: "Live (1s)" },
              { id: 15, label: "15m" },
              { id: 60, label: "1h" },
              { id: 1440, label: "24h" },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => onChartModeChange(tab.id)}
                className={`px-2 py-0.5 rounded cursor-pointer transition-colors ${
                  chartMode === tab.id
                    ? "bg-indigo-600 text-white font-medium"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {chartMode !== "live" && (
            <button
              onClick={() => onRefreshHistory(chartMode)}
              disabled={loadingHistory}
              title="Refresh historical samples"
              className="p-1.5 rounded-lg bg-slate-950 border border-slate-800 text-slate-400 hover:text-slate-200 cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loadingHistory ? "animate-spin" : ""}`} />
            </button>
          )}
        </div>
      </div>

      {chartMode !== "live" && !historyEnabled && activeChartData.length === 0 ? (
        <div className="h-64 flex flex-col items-center justify-center text-center border border-dashed border-slate-800 rounded-xl p-4">
          <p className="text-xs text-slate-400 mb-2">
            Historical SQLite recording is currently{" "}
            <span className="font-semibold text-slate-200">OFF</span> to conserve disk & CPU
            resources.
          </p>
          <button
            type="button"
            onClick={onToggleHistory}
            className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium cursor-pointer"
          >
            Turn History Recording ON
          </button>
        </div>
      ) : (
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={activeChartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
              <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0f172a",
                  borderColor: "#334155",
                  borderRadius: "8px",
                }}
              />
              <Area
                type="monotone"
                dataKey="cpu"
                name="CPU %"
                stroke="#818cf8"
                fill="#818cf8"
                fillOpacity={0.2}
                isAnimationActive={true}
                animationDuration={350}
                animationEasing="linear"
              />
              <Area
                type="monotone"
                dataKey="ram"
                name="RAM %"
                stroke="#22d3ee"
                fill="#22d3ee"
                fillOpacity={0.15}
                isAnimationActive={true}
                animationDuration={350}
                animationEasing="linear"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
});

export default function App() {
  const [metrics, setMetrics] = useState(null);
  const [liveHistory, setLiveHistory] = useState([]);
  const [status, setStatus] = useState("Connecting...");

  // Historical Telemetry Replay State ("live" | 15 | 60 | 1440)
  const [chartMode, setChartMode] = useState("live");
  const [storedHistory, setStoredHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [historyEnabled, setHistoryEnabled] = useState(false);

  // Task Manager Table State
  const [sortConfig, setSortConfig] = useState({ key: "cpu_percent", direction: "desc" });
  const [searchQuery, setSearchQuery] = useState("");
  const [rowLimit, setRowLimit] = useState(10); // 10 | 60
  const [toast, setToast] = useState(null);

  // SQLite Alerts, Threshold Rules & Webhook State
  const [alerts, setAlerts] = useState([]);
  const [thresholds, setThresholds] = useState(DEFAULT_THRESHOLDS);
  const [savingThresholds, setSavingThresholds] = useState(false);
  const [highlightAlerts, setHighlightAlerts] = useState(false);

  const [webhookUrl, setWebhookUrl] = useState("");
  const [webhookCriticalOnly, setWebhookCriticalOnly] = useState(false);
  const [testingWebhook, setTestingWebhook] = useState(false);

  const incidentLogRef = useRef(null);

  const showToast = (type, text) => {
    setToast({ type, text });
    setTimeout(() => setToast(null), 3500);
  };

  const scrollToIncidentLog = () => {
    if (incidentLogRef.current) {
      incidentLogRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
      setHighlightAlerts(true);
      setTimeout(() => setHighlightAlerts(false), 1600);
    }
  };

  const fetchStoredHistory = async (minutes) => {
    setLoadingHistory(true);
    try {
      const res = await fetch(`${API_BASE}/api/history?minutes=${minutes}`);
      if (res.ok) {
        const data = await res.json();
        setStoredHistory(data.points || []);
      }
    } catch {
      showToast("error", "Failed to load historical telemetry from SQLite.");
    } finally {
      setLoadingHistory(false);
    }
  };

  const handleToggleHistory = async () => {
    const nextEnabled = !historyEnabled;
    setHistoryEnabled(nextEnabled);
    try {
      const res = await fetch(`${API_BASE}/api/history/config`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: nextEnabled }),
      });
      if (res.ok) {
        showToast(
          "success",
          nextEnabled
            ? "15m/1h/24h SQLite telemetry recording started."
            : "15m/1h/24h SQLite telemetry recording paused (OFF)."
        );
        if (nextEnabled && chartMode !== "live") {
          fetchStoredHistory(chartMode);
        }
      } else {
        setHistoryEnabled(!nextEnabled);
        showToast("error", "Failed to toggle history recording.");
      }
    } catch {
      setHistoryEnabled(!nextEnabled);
      showToast("error", "Network error toggling history recording.");
    }
  };

  const handleChartModeChange = (mode) => {
    setChartMode(mode);
    if (mode !== "live") {
      fetchStoredHistory(mode);
    }
  };

  const handleToggleAnomaly = async (nextEnabled) => {
    try {
      const res = await fetch(`${API_BASE}/api/anomaly/toggle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: nextEnabled }),
      });
      if (res.ok) {
        showToast(
          "success",
          nextEnabled
            ? "Anomaly engine ON — click Start to run a fresh 25s baseline."
            : "Anomaly engine OFF — baseline cleared."
        );
      }
    } catch {
      showToast("error", "Failed to toggle anomaly engine.");
    }
  };

  const handleStartAnomaly = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/anomaly/start`, { method: "POST" });
      if (res.ok) {
        showToast("success", "Baseline calibration started (25 seconds).");
      }
    } catch {
      showToast("error", "Failed to start anomaly calibration.");
    }
  };

  const handleStopAnomaly = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/anomaly/stop`, { method: "POST" });
      if (res.ok) {
        showToast("success", "Anomaly baseline/monitoring stopped.");
      }
    } catch {
      showToast("error", "Failed to stop anomaly engine.");
    }
  };

  useEffect(() => {
    fetch(`${API_BASE}/api/alerts`)
      .then((res) => res.json())
      .then((data) => setAlerts(data.alerts || []))
      .catch(() => {});

    fetch(`${API_BASE}/api/thresholds`)
      .then((res) => res.json())
      .then((data) => setThresholds({ ...DEFAULT_THRESHOLDS, ...data }))
      .catch(() => {});

    fetch(`${API_BASE}/api/history/config`)
      .then((res) => res.json())
      .then((data) => setHistoryEnabled(Boolean(data.enabled)))
      .catch(() => {});

    fetch(`${API_BASE}/api/webhook`)
      .then((res) => res.json())
      .then((data) => {
        setWebhookUrl(data.url || "");
        setWebhookCriticalOnly(Boolean(data.critical_only));
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    let ws;
    let reconnectTimer;
    let isMounted = true;

    const connect = () => {
      const wsUrl = window.location.port === "5173" ? "ws://127.0.0.1:8000/ws/telemetry" : `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}/ws/telemetry`;
      ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        if (isMounted) setStatus("Connected (Live 1s)");
      };

      ws.onclose = () => {
        if (isMounted) {
          setStatus("Reconnecting...");
          reconnectTimer = setTimeout(connect, 1500);
        }
      };

      ws.onerror = () => {
        ws.close();
      };

      ws.onmessage = (event) => {
        if (!isMounted) return;
        const data = JSON.parse(event.data);
        setMetrics(data);

        if (data.new_alerts && data.new_alerts.length > 0) {
          setAlerts((prev) => [...data.new_alerts, ...prev].slice(0, 50));
          showToast("alert", data.new_alerts[0].message);
        }

        const timeLabel = new Date(data.timestamp * 1000).toLocaleTimeString([], {
          hour12: false,
          minute: "2-digit",
          second: "2-digit",
        });

        setLiveHistory((prev) => [
          ...prev.slice(-29),
          {
            time: timeLabel,
            cpu: data.cpu.overall,
            ram: data.memory.percent,
            down: data.network.download_kbps,
            up: data.network.upload_kbps,
          },
        ]);
      };
    };

    const initTimer = setTimeout(connect, 100);

    return () => {
      isMounted = false;
      clearTimeout(initTimer);
      clearTimeout(reconnectTimer);
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.close();
      }
    };
  }, []);

  const handleSaveWebhook = async (e) => {
    e.preventDefault();
    try {
      const res = await fetch(`${API_BASE}/api/webhook`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: webhookUrl,
          critical_only: webhookCriticalOnly,
        }),
      });
      if (res.ok) {
        showToast("success", webhookUrl.trim() ? "Webhook saved to SQLite." : "Webhook disabled.");
      } else {
        showToast("error", "Failed to save webhook configuration.");
      }
    } catch {
      showToast("error", "Network error saving webhook.");
    }
  };

  const handleTestWebhook = async () => {
    setTestingWebhook(true);
    try {
      await fetch(`${API_BASE}/api/webhook`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: webhookUrl,
          critical_only: webhookCriticalOnly,
        }),
      });

      const res = await fetch(`${API_BASE}/api/webhook/test`, { method: "POST" });
      const data = await res.json();
      if (res.ok) {
        showToast("success", "Test alert delivered to your webhook!");
      } else {
        showToast("error", data.detail || "Webhook test failed.");
      }
    } catch {
      showToast("error", "Network error testing webhook.");
    } finally {
      setTestingWebhook(false);
    }
  };

  const handleToggleAlerts = async () => {
    const nextEnabled = !thresholds.enabled;
    const nextConfig = { ...thresholds, enabled: nextEnabled };
    setThresholds(nextConfig);
    try {
      const res = await fetch(`${API_BASE}/api/thresholds`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          cpu: Number(nextConfig.cpu),
          memory: Number(nextConfig.memory),
          dns_ms: Number(nextConfig.dns_ms),
          enabled: nextEnabled,
        }),
      });
      if (res.ok) {
        showToast(
          "success",
          nextEnabled
            ? "Incident alert logging enabled."
            : "Incident alert logging paused (OFF)."
        );
      } else {
        showToast("error", "Failed to toggle alert logging.");
      }
    } catch {
      showToast("error", "Network error toggling alert logging.");
    }
  };

  const handleSaveThresholds = async (e) => {
    e.preventDefault();
    setSavingThresholds(true);
    try {
      const res = await fetch(`${API_BASE}/api/thresholds`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          cpu: Number(thresholds.cpu),
          memory: Number(thresholds.memory),
          dns_ms: Number(thresholds.dns_ms),
          enabled: Boolean(thresholds.enabled),
        }),
      });
      if (res.ok) {
        showToast("success", "Alert thresholds updated live.");
      } else {
        showToast("error", "Failed to save thresholds.");
      }
    } catch {
      showToast("error", "Network error updating thresholds.");
    } finally {
      setSavingThresholds(false);
    }
  };

  const handleResetThresholds = async () => {
    setSavingThresholds(true);
    const resetPayload = { ...DEFAULT_THRESHOLDS, enabled: Boolean(thresholds.enabled) };
    try {
      const res = await fetch(`${API_BASE}/api/thresholds`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(resetPayload),
      });
      if (res.ok) {
        setThresholds(resetPayload);
        showToast("success", "Rules reset to defaults (CPU 80%, RAM 85%, DNS 120ms).");
      } else {
        showToast("error", "Failed to reset rules.");
      }
    } catch {
      showToast("error", "Network error resetting rules.");
    } finally {
      setSavingThresholds(false);
    }
  };

  const handleClearAlerts = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/alerts`, { method: "DELETE" });
      if (res.ok) {
        setAlerts([]);
        showToast("success", "SQLite incident log cleared.");
      }
    } catch {
      showToast("error", "Failed to clear incident log.");
    }
  };

  const handleProcessAction = async (pid, name, action) => {
    try {
      const res = await fetch(`${API_BASE}/api/process/${pid}/${action}`, {
        method: "POST",
      });
      const data = await res.json();

      if (!res.ok) {
        showToast("error", data.detail || `Failed to ${action} ${name}`);
      } else {
        const label =
          action === "suspend"
            ? `Suspended ${name} (PID ${pid})`
            : action === "resume"
            ? `Resumed ${name} (PID ${pid})`
            : `Terminated ${name} (PID ${pid})`;
        showToast("success", label);
      }
    } catch {
      showToast("error", `Network error while sending ${action} to PID ${pid}`);
    }
  };

  const handleSort = (key) => {
    setSortConfig((prev) => ({
      key,
      direction: prev.key === key && prev.direction === "desc" ? "asc" : "desc",
    }));
  };

  const displayedProcesses = useMemo(() => {
    if (!metrics?.top_processes) return [];

    const query = searchQuery.trim().toLowerCase();
    const filtered = query
      ? metrics.top_processes.filter(
          (p) =>
            p.name.toLowerCase().includes(query) ||
            String(p.pid).includes(query) ||
            (p.dns_target && p.dns_target.toLowerCase().includes(query))
        )
      : metrics.top_processes;

    const sorted = [...filtered].sort((a, b) => {
      const valA = a[sortConfig.key] ?? 0;
      const valB = b[sortConfig.key] ?? 0;

      if (typeof valA === "string" && typeof valB === "string") {
        return sortConfig.direction === "asc"
          ? valA.localeCompare(valB)
          : valB.localeCompare(valA);
      }
      return sortConfig.direction === "asc" ? valA - valB : valB - valA;
    });

    return sorted.slice(0, rowLimit);
  }, [metrics, searchQuery, sortConfig, rowLimit]);

  const getSeverityColor = (val, limit) => {
    if (val >= limit) return "text-rose-400 border-rose-500/40 bg-rose-500/10";
    if (val >= limit * 0.85) return "text-amber-400 border-amber-500/40 bg-amber-500/10";
    return "text-emerald-400 border-emerald-500/40 bg-emerald-500/10";
  };

  const renderSortIcon = (key) => {
    if (sortConfig.key !== key) {
      return <ArrowUpDown className="w-3 h-3 text-slate-600 inline ml-1" />;
    }
    return sortConfig.direction === "asc" ? (
      <ArrowUp className="w-3 h-3 text-indigo-400 inline ml-1" />
    ) : (
      <ArrowDown className="w-3 h-3 text-indigo-400 inline ml-1" />
    );
  };

  const activeChartData = chartMode === "live" ? liveHistory : storedHistory;
  const dpi = metrics?.dpi || { status: "unavailable", protocols: [], top_talkers: [], pps: 0 };
  const anomaly = metrics?.anomaly || {
    enabled: false,
    running: false,
    state: "off",
    overall_score: 0,
    overall_level: "off",
    samples: 0,
    warmup_target: 25,
    metrics: {},
  };

  const getAnomalyBadgeStyle = (level) => {
    if (level === "anomaly") return "bg-rose-500/15 border-rose-500/40 text-rose-300";
    if (level === "elevated") return "bg-amber-500/15 border-amber-500/40 text-amber-300";
    if (level === "normal") return "bg-emerald-500/15 border-emerald-500/30 text-emerald-300";
    if (level === "warming_up") return "bg-indigo-500/15 border-indigo-500/40 text-indigo-300";
    return "bg-slate-900 border-slate-800 text-slate-400";
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-6 font-sans">
      {/* Live Feedback Toast */}
      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 flex items-center gap-2.5 px-4 py-3 rounded-xl border shadow-xl text-xs font-medium backdrop-blur-md transition-all ${
            toast.type === "error" || toast.type === "alert"
              ? "bg-rose-950/90 border-rose-500/50 text-rose-200"
              : "bg-emerald-950/90 border-emerald-500/50 text-emerald-200"
          }`}
        >
          {toast.type === "error" || toast.type === "alert" ? (
            <XCircle className="w-4 h-4 text-rose-400 shrink-0" />
          ) : (
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
          )}
          <span>{toast.text}</span>
        </div>
      )}

      {/* Header */}
      <header className="max-w-7xl mx-auto flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-slate-800">
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-indigo-500/15 border border-indigo-500/30 rounded-xl">
            <Activity className="w-6 h-6 text-indigo-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">NetPulse Telemetry</h1>
            <p className="text-xs text-slate-400">
              Real-Time OS Kernel, Per-Parameter Anomaly Detection, DPI & SQLite Incident Engine
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={scrollToIncidentLog}
            title="Jump to SQLite Incident & Alert Log"
            className="flex items-center gap-2 text-xs font-medium px-3 py-1.5 rounded-full bg-slate-900 hover:bg-slate-800 border border-slate-800 hover:border-amber-500/40 transition-colors cursor-pointer"
          >
            <Bell className="w-3.5 h-3.5 text-amber-400" />
            <span className="text-slate-300">{alerts.length} Incidents</span>
          </button>

          <div className="flex items-center gap-2 text-xs font-medium px-3 py-1.5 rounded-full bg-slate-900 border border-slate-800">
            <span
              className={`w-2 h-2 rounded-full ${
                status.startsWith("Connected") ? "bg-emerald-400 animate-pulse" : "bg-rose-400"
              }`}
            />
            <span className="text-slate-300">{status}</span>
          </div>
        </div>
      </header>

      {!metrics ? (
        <div className="max-w-7xl mx-auto mt-20 text-center text-slate-400">
          Waiting for telemetry stream from FastAPI backend...
        </div>
      ) : (
        <main className="max-w-7xl mx-auto mt-6 space-y-6">
          {/* Top 4 KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
                <span>CPU UTILIZATION</span>
                <Cpu className="w-4 h-4 text-indigo-400" />
              </div>
              <div className="mt-3 flex items-baseline justify-between">
                <span className="text-3xl font-bold tabular-nums">{metrics.cpu.overall}%</span>
                <span
                  className={`text-xs px-2 py-0.5 rounded-md border ${getSeverityColor(
                    metrics.cpu.overall,
                    thresholds.cpu
                  )}`}
                >
                  {metrics.cpu.per_core.length} Threads
                </span>
              </div>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
                <span>MEMORY (RAM)</span>
                <HardDrive className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="mt-3 flex items-baseline justify-between">
                <span className="text-3xl font-bold tabular-nums">{metrics.memory.percent}%</span>
                <span
                  className={`text-xs px-2 py-0.5 rounded-md border ${getSeverityColor(
                    metrics.memory.percent,
                    thresholds.memory
                  )}`}
                >
                  {metrics.memory.used_gb} / {metrics.memory.total_gb} GB
                </span>
              </div>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
                <span>LIVE THROUGHPUT</span>
                <Wifi className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="mt-3 flex items-center gap-4 tabular-nums">
                <div className="flex items-center gap-1 text-emerald-400 font-semibold text-lg">
                  <ArrowDown className="w-4 h-4" />
                  {metrics.network.download_kbps}{" "}
                  <span className="text-xs font-normal text-slate-400">KB/s</span>
                </div>
                <div className="flex items-center gap-1 text-sky-400 font-semibold text-lg">
                  <ArrowUp className="w-4 h-4" />
                  {metrics.network.upload_kbps}{" "}
                  <span className="text-xs font-normal text-slate-400">KB/s</span>
                </div>
              </div>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
                <span>DNS RTT LATENCY (8.8.8.8)</span>
                <Server className="w-4 h-4 text-amber-400" />
              </div>
              <div className="mt-3 flex items-baseline justify-between">
                <span className="text-3xl font-bold tabular-nums">
                  {metrics.network.latency_ms !== null ? `${metrics.network.latency_ms} ms` : "Timeout"}
                </span>
                <span className="text-xs text-slate-400">TCP/53</span>
              </div>
            </div>
          </div>

          {/* Per-Parameter Behavioral Anomaly Engine with ON/OFF + Start / Stop Baseline Controls */}
          <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <Sparkles
                  className={`w-4 h-4 ${
                    anomaly.enabled ? "text-indigo-400" : "text-slate-500"
                  }`}
                />
                <div>
                  <div className="flex items-center gap-2.5">
                    <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
                      Per-Parameter Behavioral Anomaly Detection
                    </h2>

                    {/* ON / OFF Switch */}
                    <button
                      type="button"
                      role="switch"
                      aria-checked={anomaly.enabled}
                      onClick={() => handleToggleAnomaly(!anomaly.enabled)}
                      title={
                        anomaly.enabled
                          ? "Turn OFF to stop and reset the learned baseline"
                          : "Turn ON to enable baseline learning & anomaly scoring"
                      }
                      className={`inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full border text-[11px] font-semibold transition-all cursor-pointer ${
                        anomaly.enabled
                          ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-300"
                          : "bg-slate-950 border-slate-700 text-slate-400"
                      }`}
                    >
                      <span
                        className={`w-7 h-3.5 flex items-center rounded-full p-0.5 transition-colors ${
                          anomaly.enabled ? "bg-emerald-500" : "bg-slate-700"
                        }`}
                      >
                        <span
                          className={`bg-white w-2.5 h-2.5 rounded-full shadow transform transition-transform ${
                            anomaly.enabled ? "translate-x-3.5" : "translate-x-0"
                          }`}
                        />
                      </span>
                      <span>{anomaly.enabled ? "ON" : "OFF"}</span>
                    </button>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    {!anomaly.enabled
                      ? "Engine is OFF. Turn ON, then click Start to record a fresh 25-second baseline."
                      : anomaly.state === "warming_up"
                      ? `Learning normal baseline across all 6 parameters (${anomaly.samples}/${anomaly.warmup_target}s)...`
                      : anomaly.state === "monitoring"
                      ? `Active monitoring (${anomaly.samples} baseline samples) — Overall Anomaly: ${anomaly.overall_score}%`
                      : anomaly.state === "stopped"
                      ? `Stopped (${anomaly.samples}/${anomaly.warmup_target}s recorded). Click Start to run baseline again.`
                      : "Ready — click Start to begin 25-second baseline reading."}
                  </p>
                </div>
              </div>

              {/* Start & Stop Controls */}
              <div className="flex items-center gap-2.5">
                <button
                  type="button"
                  onClick={handleStartAnomaly}
                  disabled={!anomaly.enabled || anomaly.running}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white text-xs font-medium cursor-pointer transition-colors"
                >
                  <Play className="w-3.5 h-3.5" />
                  {anomaly.state === "stopped" ? "Restart Baseline (25s)" : "Start (25s Baseline)"}
                </button>

                <button
                  type="button"
                  onClick={handleStopAnomaly}
                  disabled={
                    !anomaly.enabled ||
                    !anomaly.running ||
                    anomaly.state === "monitoring" ||
                    (anomaly.samples ?? 0) >= (anomaly.warmup_target ?? 25)
                  }
                  title={
                    anomaly.state === "monitoring" || (anomaly.samples ?? 0) >= (anomaly.warmup_target ?? 25)
                      ? "Baseline complete ? Stop is only available while baseline calibration is running"
                      : "Stop baseline calibration"
                  }
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-600/80 hover:bg-rose-500 disabled:opacity-40 disabled:cursor-not-allowed text-white text-xs font-medium cursor-pointer transition-colors"
                >
                  <Square className="w-3.5 h-3.5" />
                  Stop
                </button>
              </div>
            </div>

            {/* Overall + 6 Individual Parameter Anomaly Cards */}
            <div
              className={`grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 transition-opacity ${
                anomaly.enabled ? "opacity-100" : "opacity-45"
              }`}
            >
              {ANOMALY_ORDER.map((key) => {
                const isOverall = key === "overall";
                const item = isOverall
                  ? {
                      label: "Overall",
                      unit: "%",
                      value: anomaly.overall_score ?? 0,
                      baseline: null,
                      z_score: null,
                      score: anomaly.overall_score ?? 0,
                      level: anomaly.overall_level || "idle",
                    }
                  : anomaly.metrics?.[key] || {
                      label: key.toUpperCase(),
                      unit: "",
                      value: 0,
                      baseline: null,
                      z_score: 0,
                      score: 0,
                      level: "idle",
                    };

                const showSubtext = isOverall
                  ? anomaly.state === "monitoring"
                    ? `${anomaly.model || "statistical"} score`
                    : "Combined anomaly"
                  : item.baseline !== null
                  ? `Base: ~${item.baseline} (z=${item.z_score})`
                  : "No baseline yet";

                return (
                  <div
                    key={key}
                    className={`rounded-xl p-3 flex flex-col justify-between gap-2 tabular-nums border ${
                      isOverall
                        ? "bg-indigo-950/25 border-indigo-500/30"
                        : "bg-slate-950/80 border-slate-800/90"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-[11px] font-semibold text-slate-300">
                        {item.label}
                      </span>
                      <span
                        className={`text-[10px] font-semibold px-1.5 py-0.5 rounded border uppercase ${getAnomalyBadgeStyle(
                          item.level
                        )}`}
                      >
                        {item.level === "warming_up"
                          ? `${anomaly.samples}/${anomaly.warmup_target}s`
                          : item.level === "idle" || item.level === "off"
                          ? "OFF"
                          : `${item.score}%`}
                      </span>
                    </div>

                    <div>
                      <div className="text-base font-bold text-slate-100">
                        {item.value}{" "}
                        <span className="text-[11px] font-normal text-slate-400">{item.unit}</span>
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5 truncate" title={showSubtext}>
                        {showSubtext}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Live Alert Thresholds Bar with ON/OFF Toggle (Default OFF) */}
          <form
            onSubmit={handleSaveThresholds}
            className="bg-slate-900/80 border border-slate-800 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4"
          >
            <div className="flex items-center gap-3">
              <Sliders
                className={`w-4 h-4 transition-colors ${
                  thresholds.enabled ? "text-indigo-400" : "text-slate-500"
                }`}
              />
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                Incident Alert Thresholds (Auto-Logged to SQLite)
              </span>

              <button
                type="button"
                role="switch"
                aria-checked={thresholds.enabled}
                onClick={handleToggleAlerts}
                title={
                  thresholds.enabled
                    ? "Alert logging is ON — click to pause"
                    : "Alert logging is OFF — click to enable"
                }
                className={`inline-flex items-center gap-2 px-2.5 py-1 rounded-full border text-[11px] font-semibold transition-all cursor-pointer ${
                  thresholds.enabled
                    ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-300"
                    : "bg-slate-950 border-slate-700 text-slate-400"
                }`}
              >
                <span
                  className={`w-7 h-3.5 flex items-center rounded-full p-0.5 transition-colors ${
                    thresholds.enabled ? "bg-emerald-500" : "bg-slate-700"
                  }`}
                >
                  <span
                    className={`bg-white w-2.5 h-2.5 rounded-full shadow transform transition-transform ${
                      thresholds.enabled ? "translate-x-3.5" : "translate-x-0"
                    }`}
                  />
                </span>
                <span>{thresholds.enabled ? "ON" : "OFF"}</span>
              </button>
            </div>

            <div
              className={`flex flex-wrap items-center gap-3 text-xs transition-opacity ${
                thresholds.enabled ? "opacity-100" : "opacity-45"
              }`}
            >
              <label className="flex items-center gap-1.5 text-slate-400">
                <span>CPU &gt;</span>
                <input
                  type="number"
                  min="1"
                  max="100"
                  disabled={!thresholds.enabled}
                  value={thresholds.cpu}
                  onChange={(e) => setThresholds({ ...thresholds, cpu: e.target.value })}
                  className="w-16 bg-slate-950 border border-slate-700 rounded-lg px-2 py-1 text-slate-100 tabular-nums focus:outline-none focus:border-indigo-500 disabled:cursor-not-allowed"
                />
                <span>%</span>
              </label>

              <label className="flex items-center gap-1.5 text-slate-400">
                <span>RAM &gt;</span>
                <input
                  type="number"
                  min="1"
                  max="100"
                  disabled={!thresholds.enabled}
                  value={thresholds.memory}
                  onChange={(e) => setThresholds({ ...thresholds, memory: e.target.value })}
                  className="w-16 bg-slate-950 border border-slate-700 rounded-lg px-2 py-1 text-slate-100 tabular-nums focus:outline-none focus:border-indigo-500 disabled:cursor-not-allowed"
                />
                <span>%</span>
              </label>

              <label className="flex items-center gap-1.5 text-slate-400">
                <span>DNS &gt;</span>
                <input
                  type="number"
                  min="1"
                  max="5000"
                  disabled={!thresholds.enabled}
                  value={thresholds.dns_ms}
                  onChange={(e) => setThresholds({ ...thresholds, dns_ms: e.target.value })}
                  className="w-20 bg-slate-950 border border-slate-700 rounded-lg px-2 py-1 text-slate-100 tabular-nums focus:outline-none focus:border-indigo-500 disabled:cursor-not-allowed"
                />
                <span>ms</span>
              </label>

              <button
                type="submit"
                disabled={savingThresholds || !thresholds.enabled}
                className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-medium cursor-pointer transition-colors"
              >
                {savingThresholds ? "Saving..." : "Apply Rules"}
              </button>

              <button
                type="button"
                onClick={handleResetThresholds}
                disabled={savingThresholds || !thresholds.enabled}
                title="Reset thresholds to defaults (80% CPU / 85% RAM / 120ms DNS)"
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-950 hover:bg-slate-800 disabled:opacity-50 text-slate-300 border border-slate-700 font-medium cursor-pointer transition-colors"
              >
                <RotateCcw className="w-3.5 h-3.5 text-slate-400" />
                Clear Rules
              </button>
            </div>
          </form>

          {/* Charts (Memoized for Smooth 1Hz Rendering) + Per-Core Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <TelemetryChart
              chartMode={chartMode}
              activeChartData={activeChartData}
              historyEnabled={historyEnabled}
              loadingHistory={loadingHistory}
              onChartModeChange={handleChartModeChange}
              onToggleHistory={handleToggleHistory}
              onRefreshHistory={fetchStoredHistory}
            />

            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
              <h2 className="text-sm font-semibold text-slate-200 mb-4">Logical Core Load</h2>
              <div className="grid grid-cols-2 gap-2.5">
                {metrics.cpu.per_core.map((load, idx) => (
                  <div key={idx} className="bg-slate-950/70 border border-slate-800/80 rounded-lg p-2">
                    <div className="flex justify-between text-[11px] text-slate-400 mb-1 tabular-nums">
                      <span>Core {idx}</span>
                      <span className="text-slate-200 font-medium">{load}%</span>
                    </div>
                    <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
                      <div
                        className="bg-indigo-500 h-full transition-all duration-300"
                        style={{ width: `${Math.min(load, 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Deep Packet Inspection (DPI): Protocol Breakdown & Top Bandwidth Talkers */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Layers className="w-4 h-4 text-cyan-400" />
                  <h2 className="text-sm font-semibold text-slate-200">
                    Deep Packet Inspection — Protocol Breakdown (10s Window)
                  </h2>
                </div>
                <span
                  className={`inline-flex items-center gap-1.5 text-[11px] px-2.5 py-0.5 rounded-full border tabular-nums ${
                    dpi.status === "active"
                      ? "bg-emerald-500/15 border-emerald-500/30 text-emerald-300"
                      : "bg-amber-500/15 border-amber-500/30 text-amber-300"
                  }`}
                >
                  <Radio className="w-3 h-3" />
                  {dpi.status === "active" ? `${dpi.pps} pkt/s` : dpi.status}
                </span>
              </div>

              {dpi.status !== "active" ? (
                <div className="p-4 rounded-xl bg-slate-950/80 border border-amber-500/30 text-xs text-amber-200 flex items-start gap-2.5">
                  <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-semibold">Packet Capture Inactive</p>
                    <p className="text-slate-400 mt-1">
                      {dpi.error ||
                        "Install Npcap and run NetPulse as Administrator to inspect live L3/L4 packets."}
                    </p>
                  </div>
                </div>
              ) : dpi.protocols.length === 0 ? (
                <p className="text-xs text-slate-500 py-8 text-center">
                  Listening on network interfaces — generate web or video traffic to see protocol breakdown...
                </p>
              ) : (
                <div className="space-y-3">
                  {dpi.protocols.map((item) => (
                    <div key={item.protocol} className="space-y-1">
                      <div className="flex justify-between text-xs tabular-nums">
                        <span className="font-medium text-slate-200">{item.protocol}</span>
                        <span className="text-slate-400">
                          <span className="text-slate-200 font-semibold">{item.kbps} KB/s</span> (
                          {item.percent}%)
                        </span>
                      </div>
                      <div className="w-full bg-slate-950 h-2 rounded-full overflow-hidden border border-slate-800/80">
                        <div
                          className={`${
                            PROTO_COLORS[item.protocol] || "bg-indigo-500"
                          } h-full transition-all duration-300`}
                          style={{ width: `${Math.min(item.percent, 100)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <div className="mt-4 pt-3 border-t border-slate-800/80 flex items-center justify-between text-[11px] text-slate-400 tabular-nums">
                <span>
                  NIC Packet Drops:{" "}
                  <strong className="text-slate-200">
                    {metrics.network.drops_in + metrics.network.drops_out}
                  </strong>{" "}
                  (In: {metrics.network.drops_in} / Out: {metrics.network.drops_out})
                </span>
                <span>
                  NIC Errors:{" "}
                  <strong className="text-slate-200">
                    {metrics.network.errors_in + metrics.network.errors_out}
                  </strong>
                </span>
              </div>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5 overflow-x-auto">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <Globe className="w-4 h-4 text-emerald-400" />
                  <h2 className="text-sm font-semibold text-slate-200">
                    Top Bandwidth Talkers (External Endpoints)
                  </h2>
                </div>
                <span className="text-[11px] text-slate-400">Rolling 10s</span>
              </div>

              {dpi.top_talkers.length === 0 ? (
                <p className="text-xs text-slate-500 py-8 text-center">
                  No external IP traffic captured in the current 10-second window.
                </p>
              ) : (
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="py-2">Remote Host / IP</th>
                      <th className="py-2">Protocol</th>
                      <th className="py-2 text-right">Packets</th>
                      <th className="py-2 text-right">Rate</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 tabular-nums">
                    {dpi.top_talkers.map((t) => (
                      <tr key={t.ip} className="hover:bg-slate-800/30">
                        <td className="py-2">
                          <div className="font-medium text-slate-200 truncate max-w-[210px]" title={t.host}>
                            {t.host}
                          </div>
                          {t.host !== t.ip && (
                            <div className="text-[10px] text-slate-500">{t.ip}</div>
                          )}
                        </td>
                        <td className="py-2">
                          <span className="px-2 py-0.5 rounded text-[10px] bg-slate-800 text-slate-300">
                            {t.protocol}
                          </span>
                        </td>
                        <td className="py-2 text-right text-slate-400">{t.packets}</td>
                        <td className="py-2 text-right font-semibold text-emerald-400">
                          {t.kbps} KB/s
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>

          {/* Task Manager Interactive Process Table + Controls */}
          <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5 overflow-x-auto">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
              <div>
                <h2 className="text-sm font-semibold text-slate-200">
                  Task Manager — Live Processes & Controls ({displayedProcesses.length} shown)
                </h2>
                <p className="text-[11px] text-slate-400">
                  Sort columns, filter processes, or Suspend / Resume / Kill non-system apps
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2.5">
                <div className="relative">
                  <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Filter name, PID, DNS..."
                    className="bg-slate-950 border border-slate-800 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 w-48"
                  />
                </div>

                <div className="flex items-center bg-slate-950 p-1 rounded-lg border border-slate-800 text-xs">
                  <button
                    onClick={() => setRowLimit(10)}
                    className={`px-2.5 py-1 rounded-md cursor-pointer transition-colors ${
                      rowLimit === 10
                        ? "bg-indigo-600 text-white font-medium"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    Top 10
                  </button>
                  <button
                    onClick={() => setRowLimit(60)}
                    className={`px-2.5 py-1 rounded-md cursor-pointer transition-colors ${
                      rowLimit === 60
                        ? "bg-indigo-600 text-white font-medium"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    All ({metrics.top_processes.length})
                  </button>
                </div>
              </div>
            </div>

            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-slate-800 select-none">
                <tr>
                  <th
                    onClick={() => handleSort("pid")}
                    className="py-2.5 cursor-pointer hover:text-slate-200 whitespace-nowrap"
                  >
                    PID {renderSortIcon("pid")}
                  </th>
                  <th
                    onClick={() => handleSort("name")}
                    className="py-2.5 cursor-pointer hover:text-slate-200 whitespace-nowrap"
                  >
                    Process Name {renderSortIcon("name")}
                  </th>
                  <th
                    onClick={() => handleSort("status")}
                    className="py-2.5 cursor-pointer hover:text-slate-200 whitespace-nowrap"
                  >
                    State {renderSortIcon("status")}
                  </th>
                  <th
                    onClick={() => handleSort("cpu_percent")}
                    className="py-2.5 text-right cursor-pointer hover:text-slate-200 whitespace-nowrap"
                  >
                    CPU % {renderSortIcon("cpu_percent")}
                  </th>
                  <th
                    onClick={() => handleSort("memory_percent")}
                    className="py-2.5 text-right cursor-pointer hover:text-slate-200 whitespace-nowrap"
                  >
                    RAM % {renderSortIcon("memory_percent")}
                  </th>
                  <th
                    onClick={() => handleSort("memory_mb")}
                    className="py-2.5 text-right cursor-pointer hover:text-slate-200 whitespace-nowrap"
                  >
                    Memory {renderSortIcon("memory_mb")}
                  </th>
                  <th
                    onClick={() => handleSort("sockets")}
                    className="py-2.5 text-right cursor-pointer hover:text-slate-200 whitespace-nowrap"
                  >
                    Sockets {renderSortIcon("sockets")}
                  </th>
                  <th
                    onClick={() => handleSort("dns_target")}
                    className="py-2.5 pl-6 cursor-pointer hover:text-slate-200 whitespace-nowrap"
                  >
                    Resolved DNS {renderSortIcon("dns_target")}
                  </th>
                  <th className="py-2.5 text-right whitespace-nowrap">Process Control</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 tabular-nums">
                {displayedProcesses.map((p) => {
                  const isSuspended = p.status === "stopped";
                  return (
                    <tr key={p.pid} className="hover:bg-slate-800/30">
                      <td className="py-2 text-slate-400">{p.pid}</td>
                      <td className="py-2 font-medium text-slate-200">{p.name}</td>
                      <td className="py-2">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-medium uppercase ${
                            isSuspended
                              ? "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                              : "bg-slate-800 text-slate-300"
                          }`}
                        >
                          {isSuspended ? "Suspended" : "Running"}
                        </span>
                      </td>
                      <td
                        className={`py-2 text-right font-semibold ${
                          p.cpu_percent >= 25
                            ? "text-rose-400"
                            : p.cpu_percent >= 5
                            ? "text-indigo-400"
                            : "text-slate-300"
                        }`}
                      >
                        {p.cpu_percent}%
                      </td>
                      <td className="py-2 text-right text-cyan-400 font-semibold">
                        {p.memory_percent}%
                      </td>
                      <td className="py-2 text-right text-slate-300">{p.memory_mb} MB</td>
                      <td className="py-2 text-right">
                        {p.sockets > 0 ? (
                          <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                            {p.sockets} TCP
                          </span>
                        ) : (
                          <span className="text-slate-500">0</span>
                        )}
                      </td>
                      <td className="py-2 pl-6 text-slate-300">
                        {p.dns_target !== "—" ? (
                          <span className="inline-flex items-center gap-1.5 text-amber-300">
                            <Globe className="w-3 h-3 text-amber-400" />
                            {p.dns_target}
                          </span>
                        ) : (
                          <span className="text-slate-500">—</span>
                        )}
                      </td>
                      <td className="py-2 text-right whitespace-nowrap space-x-1.5">
                        {isSuspended ? (
                          <button
                            onClick={() => handleProcessAction(p.pid, p.name, "resume")}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-500/15 hover:bg-emerald-500/30 text-emerald-400 border border-emerald-500/30 text-[11px] font-medium cursor-pointer"
                            title={`Resume PID ${p.pid}`}
                          >
                            <Play className="w-3 h-3" />
                            Resume
                          </button>
                        ) : (
                          <button
                            onClick={() => handleProcessAction(p.pid, p.name, "suspend")}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-500/15 hover:bg-amber-500/30 text-amber-400 border border-amber-500/30 text-[11px] font-medium cursor-pointer"
                            title={`Suspend PID ${p.pid}`}
                          >
                            <Pause className="w-3 h-3" />
                            Suspend
                          </button>
                        )}
                        <button
                          onClick={() => handleProcessAction(p.pid, p.name, "kill")}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-rose-500/15 hover:bg-rose-500/30 text-rose-400 border border-rose-500/30 text-[11px] font-medium cursor-pointer"
                          title={`Terminate PID ${p.pid}`}
                        >
                          <XOctagon className="w-3 h-3" />
                          Kill
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Active Network Connections & SQLite Incident Log */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5 overflow-x-auto">
              <h2 className="text-sm font-semibold text-slate-200 mb-3">
                Active Established Sockets (netstat)
              </h2>
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-2">Process</th>
                    <th className="py-2">Local Address</th>
                    <th className="py-2">Remote Endpoint</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 tabular-nums">
                  {metrics.network.connections.map((c, i) => (
                    <tr key={i} className="hover:bg-slate-800/30">
                      <td className="py-2 font-medium text-slate-200">{c.process}</td>
                      <td className="py-2 text-slate-400">{c.local}</td>
                      <td className="py-2 text-emerald-400">{c.remote}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div
              ref={incidentLogRef}
              className={`bg-slate-900/80 border rounded-2xl p-5 overflow-x-auto transition-all duration-500 ${
                highlightAlerts
                  ? "border-amber-400 ring-2 ring-amber-400/30 bg-slate-900"
                  : "border-slate-800"
              }`}
            >
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <Bell className="w-4 h-4 text-amber-400" />
                  <h2 className="text-sm font-semibold text-slate-200">
                    SQLite Incident & Alert Log
                  </h2>
                </div>

                <div className="flex items-center gap-3">
                  <a
                    href={`${API_BASE}/api/alerts/export.csv`}
                    download="netpulse_incidents.csv"
                    className="flex items-center gap-1 text-xs text-indigo-400 hover:text-indigo-300"
                  >
                    <Download className="w-3.5 h-3.5" />
                    Export CSV
                  </a>

                  {alerts.length > 0 && (
                    <button
                      onClick={handleClearAlerts}
                      className="flex items-center gap-1 text-xs text-slate-400 hover:text-rose-400 cursor-pointer"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                      Clear
                    </button>
                  )}
                </div>
              </div>

              {/* Discord / Slack Webhook Configuration Bar */}
              <form
                onSubmit={handleSaveWebhook}
                className="mb-4 p-3 rounded-xl bg-slate-950/80 border border-slate-800/90 space-y-2.5"
              >
                <div className="flex items-center justify-between text-[11px]">
                  <span className="inline-flex items-center gap-1.5 font-medium text-slate-300">
                    <Webhook className="w-3.5 h-3.5 text-indigo-400" />
                    Discord / Slack Webhook Alerts
                  </span>
                  <label className="inline-flex items-center gap-1.5 text-slate-400 cursor-pointer select-none">
                    <input
                      type="checkbox"
                      checked={webhookCriticalOnly}
                      onChange={(e) => setWebhookCriticalOnly(e.target.checked)}
                      className="accent-indigo-500 rounded cursor-pointer"
                    />
                    <span>CRITICAL only</span>
                  </label>
                </div>

                <div className="flex items-center gap-2">
                  <input
                    type="url"
                    value={webhookUrl}
                    onChange={(e) => setWebhookUrl(e.target.value)}
                    placeholder="https://discord.com/api/webhooks/... or Slack URL"
                    className="flex-1 bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
                  />
                  <button
                    type="submit"
                    className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium cursor-pointer transition-colors"
                  >
                    Save
                  </button>
                  <button
                    type="button"
                    onClick={handleTestWebhook}
                    disabled={testingWebhook || !webhookUrl.trim()}
                    title="Send a test alert to this webhook"
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white text-xs font-medium cursor-pointer transition-colors"
                  >
                    <Send className="w-3 h-3" />
                    {testingWebhook ? "Sending..." : "Test"}
                  </button>
                </div>
              </form>

              {alerts.length === 0 ? (
                <p className="text-xs text-slate-500 py-8 text-center">
                  No threshold breaches logged yet. Turn Incident Alert Thresholds ON above to begin logging.
                </p>
              ) : (
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="py-2">Time</th>
                      <th className="py-2">Severity</th>
                      <th className="py-2">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 tabular-nums">
                    {alerts.map((a) => (
                      <tr key={a.id} className="hover:bg-slate-800/30">
                        <td className="py-2 text-slate-400 whitespace-nowrap">
                          {a.timestamp.split(" ")[1]}
                        </td>
                        <td className="py-2">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                              a.severity === "CRITICAL"
                                ? "bg-rose-500/20 text-rose-400 border border-rose-500/30"
                                : "bg-amber-500/20 text-amber-400 border border-amber-500/30"
                            }`}
                          >
                            {a.severity}
                          </span>
                        </td>
                        <td className="py-2 text-slate-300">{a.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </main>
      )}
    </div>
  );
}
