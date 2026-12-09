import { useEffect, useState } from "react";
import { Activity, Cpu, HardDrive, Wifi, Server, ArrowDown, ArrowUp } from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";

export default function App() {
  const [metrics, setMetrics] = useState(null);
  const [history, setHistory] = useState([]);
  const [status, setStatus] = useState("Connecting...");

useEffect(() => {
    let ws;
    let reconnectTimer;
    let isMounted = true;

    const connect = () => {
      ws = new WebSocket("ws://127.0.0.1:8000/ws/telemetry");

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

        const timeLabel = new Date(data.timestamp * 1000).toLocaleTimeString([], {
          hour12: false,
          minute: "2-digit",
          second: "2-digit",
        });

        setHistory((prev) => [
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

    // Small 100ms delay avoids React StrictMode's instant mount/unmount handshake abort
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

  const getSeverityColor = (val) => {
    if (val >= 90) return "text-rose-400 border-rose-500/40 bg-rose-500/10";
    if (val >= 75) return "text-amber-400 border-amber-500/40 bg-amber-500/10";
    return "text-emerald-400 border-emerald-500/40 bg-emerald-500/10";
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-6 font-sans">
      {/* Header */}
      <header className="max-w-7xl mx-auto flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-slate-800">
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-indigo-500/15 border border-indigo-500/30 rounded-xl">
            <Activity className="w-6 h-6 text-indigo-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">NetPulse Telemetry</h1>
            <p className="text-xs text-slate-400">Real-Time OS Kernel & Network Observability</p>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs font-medium px-3 py-1.5 rounded-full bg-slate-900 border border-slate-800">
          <span
            className={`w-2 h-2 rounded-full ${
              status.startsWith("Connected") ? "bg-emerald-400 animate-pulse" : "bg-rose-400"
            }`}
          />
          <span className="text-slate-300">{status}</span>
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
            {/* CPU Card */}
            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
                <span>CPU UTILIZATION</span>
                <Cpu className="w-4 h-4 text-indigo-400" />
              </div>
              <div className="mt-3 flex items-baseline justify-between">
                <span className="text-3xl font-bold tabular-nums">{metrics.cpu.overall}%</span>
                <span className={`text-xs px-2 py-0.5 rounded-md border ${getSeverityColor(metrics.cpu.overall)}`}>
                  {metrics.cpu.per_core.length} Threads
                </span>
              </div>
            </div>

            {/* RAM Card */}
            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
                <span>MEMORY (RAM)</span>
                <HardDrive className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="mt-3 flex items-baseline justify-between">
                <span className="text-3xl font-bold tabular-nums">{metrics.memory.percent}%</span>
                <span className={`text-xs px-2 py-0.5 rounded-md border ${getSeverityColor(metrics.memory.percent)}`}>
                  {metrics.memory.used_gb} / {metrics.memory.total_gb} GB
                </span>
              </div>
            </div>

            {/* Live Throughput Card */}
            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs font-medium">
                <span>LIVE THROUGHPUT</span>
                <Wifi className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="mt-3 flex items-center gap-4 tabular-nums">
                <div className="flex items-center gap-1 text-emerald-400 font-semibold text-lg">
                  <ArrowDown className="w-4 h-4" />
                  {metrics.network.download_kbps} <span className="text-xs font-normal text-slate-400">KB/s</span>
                </div>
                <div className="flex items-center gap-1 text-sky-400 font-semibold text-lg">
                  <ArrowUp className="w-4 h-4" />
                  {metrics.network.upload_kbps} <span className="text-xs font-normal text-slate-400">KB/s</span>
                </div>
              </div>
            </div>

            {/* DNS Latency Card */}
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

          {/* Charts + Per-Core Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Live Time-Series Chart */}
            <div className="lg:col-span-2 bg-slate-900/80 border border-slate-800 rounded-2xl p-5">
              <h2 className="text-sm font-semibold text-slate-200 mb-4">
                CPU & Memory Utilization (Last 30s)
              </h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={history}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
                    <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", borderRadius: "8px" }}
                    />
                    <Area type="monotone" dataKey="cpu" name="CPU %" stroke="#818cf8" fill="#818cf8" fillOpacity={0.2} />
                    <Area type="monotone" dataKey="ram" name="RAM %" stroke="#22d3ee" fill="#22d3ee" fillOpacity={0.15} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Per-Core Logical Thread Bars */}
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

          {/* Bottom Tables: Active Sockets & Top Processes */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Active Network Connections (netstat) */}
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

            {/* Top Memory Processes */}
            <div className="bg-slate-900/80 border border-slate-800 rounded-2xl p-5 overflow-x-auto">
              <h2 className="text-sm font-semibold text-slate-200 mb-3">
                Top Processes by Memory
              </h2>
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-2">PID</th>
                    <th className="py-2">Process Name</th>
                    <th className="py-2 text-right">RAM %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 tabular-nums">
                  {metrics.top_processes.map((p) => (
                    <tr key={p.pid} className="hover:bg-slate-800/30">
                      <td className="py-2 text-slate-400">{p.pid}</td>
                      <td className="py-2 font-medium text-slate-200">{p.name}</td>
                      <td className="py-2 text-right text-cyan-400 font-semibold">{p.memory_percent}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </main>
      )}
    </div>
  );
}