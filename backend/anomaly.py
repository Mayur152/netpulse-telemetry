from collections import deque
import statistics

try:
    import numpy as np
    from sklearn.ensemble import IsolationForest
    SKLEARN_AVAILABLE = True
except Exception:
    SKLEARN_AVAILABLE = False


class TelemetryAnomalyDetector:
    """Per-parameter + multivariate anomaly detector with explicit ON/OFF and Start/Stop states."""

    FEATURES = [
        ("cpu", "CPU", "%"),
        ("ram", "RAM", "%"),
        ("down_kbps", "Download", "KB/s"),
        ("up_kbps", "Upload", "KB/s"),
        ("dns_ms", "DNS RTT", "ms"),
        ("pps", "Packet Rate", "pkt/s"),
    ]

    def __init__(self, window_size: int = 180, warmup_samples: int = 25):
        self.window_size = window_size
        self.warmup_samples = warmup_samples
        self.enabled = False
        self.running = False
        self._init_buffers()

    def _init_buffers(self):
        self.history: dict[str, deque[float]] = {
            key: deque(maxlen=self.window_size) for key, _, _ in self.FEATURES
        }
        self.matrix: deque[list[float]] = deque(maxlen=self.window_size)
        self._model = None
        self._samples_since_fit = 0
        self._last_result: dict | None = None

    def set_enabled(self, enabled: bool):
        self.enabled = bool(enabled)
        if not self.enabled:
            self.running = False
            self._init_buffers()

    def start(self):
        if not self.enabled:
            self.enabled = True
        # If stopped mid-warmup, reset so a clean 25s baseline is captured
        if len(self.matrix) < self.warmup_samples:
            self._init_buffers()
        self.running = True

    def stop(self):
        self.running = False

    @staticmethod
    def _extract_values(snapshot: dict) -> dict[str, float]:
        net = snapshot.get("network", {}) or {}
        raw_dns = net.get("latency_ms")
        return {
            "cpu": float(snapshot.get("cpu", {}).get("overall", 0.0) or 0.0),
            "ram": float(snapshot.get("memory", {}).get("percent", 0.0) or 0.0),
            "down_kbps": float(net.get("download_kbps", 0.0) or 0.0),
            "up_kbps": float(net.get("upload_kbps", 0.0) or 0.0),
            "dns_ms": float(raw_dns) if raw_dns is not None else 250.0,
            "pps": float((snapshot.get("dpi", {}) or {}).get("pps", 0.0) or 0.0),
        }

    def _empty_metrics_map(self, current_vals: dict[str, float] | None = None) -> dict:
        out = {}
        for key, label, unit in self.FEATURES:
            val = round(current_vals[key], 1) if current_vals else 0.0
            out[key] = {
                "label": label,
                "unit": unit,
                "value": val,
                "baseline": None,
                "z_score": 0.0,
                "score": 0,
                "level": "idle",
            }
        return out

    def get_status_payload(self, snapshot: dict | None = None) -> dict:
        current_vals = self._extract_values(snapshot) if snapshot else None
        total = len(self.matrix)

        if not self.enabled:
            return {
                "enabled": False,
                "running": False,
                "state": "off",
                "overall_score": 0,
                "overall_level": "off",
                "samples": 0,
                "warmup_target": self.warmup_samples,
                "model": "isolation_forest+mad" if SKLEARN_AVAILABLE else "robust_mad_zscore",
                "metrics": self._empty_metrics_map(current_vals),
            }

        if not self.running:
            if self._last_result is not None and total >= self.warmup_samples:
                paused = dict(self._last_result)
                paused["enabled"] = True
                paused["running"] = False
                paused["state"] = "stopped"
                return paused
            return {
                "enabled": True,
                "running": False,
                "state": "ready" if total == 0 else "stopped",
                "overall_score": 0,
                "overall_level": "ready" if total == 0 else "stopped",
                "samples": total,
                "warmup_target": self.warmup_samples,
                "model": "isolation_forest+mad" if SKLEARN_AVAILABLE else "robust_mad_zscore",
                "metrics": self._empty_metrics_map(current_vals),
            }

        if self._last_result is not None:
            return self._last_result

        return {
            "enabled": True,
            "running": True,
            "state": "warming_up",
            "overall_score": 0,
            "overall_level": "warming_up",
            "samples": total,
            "warmup_target": self.warmup_samples,
            "model": "isolation_forest+mad" if SKLEARN_AVAILABLE else "robust_mad_zscore",
            "metrics": self._empty_metrics_map(current_vals),
        }

    def _fit_if_needed(self):
        if not SKLEARN_AVAILABLE or len(self.matrix) < self.warmup_samples:
            return
        if self._model is None or self._samples_since_fit >= 15:
            X = np.array(self.matrix, dtype=float)
            model = IsolationForest(
                n_estimators=60,
                contamination=0.06,
                random_state=42,
            )
            model.fit(X)
            self._model = model
            self._samples_since_fit = 0

    def score(self, snapshot: dict) -> dict:
        if not self.enabled or not self.running:
            return self.get_status_payload(snapshot)

        vals = self._extract_values(snapshot)
        vec = [vals[key] for key, _, _ in self.FEATURES]

        per_metric = {}
        z_list = []

        for key, label, unit in self.FEATURES:
            val = vals[key]
            series = list(self.history[key])

            if len(series) >= 10:
                med = statistics.median(series)
                abs_devs = [abs(x - med) for x in series]
                mad = statistics.median(abs_devs)
                scale = 1.4826 * mad
                if scale < 1e-6 and len(series) >= 15:
                    stdev = statistics.pstdev(series)
                    scale = stdev if stdev > 1e-6 else max(abs(med) * 0.15, 1.0)
                elif scale < 1e-6:
                    scale = max(abs(med) * 0.15, 1.0)

                z = (val - med) / scale
                pos_z = max(0.0, z)
                m_score = int(round(min(100.0, pos_z * 22.0)))
                z_list.append(pos_z)

                if len(self.matrix) < self.warmup_samples:
                    m_level = "warming_up"
                    m_score = 0
                elif m_score >= 70:
                    m_level = "anomaly"
                elif m_score >= 40:
                    m_level = "elevated"
                else:
                    m_level = "normal"

                per_metric[key] = {
                    "label": label,
                    "unit": unit,
                    "value": round(val, 1),
                    "baseline": round(med, 1),
                    "z_score": round(z, 2),
                    "score": m_score,
                    "level": m_level,
                }
            else:
                per_metric[key] = {
                    "label": label,
                    "unit": unit,
                    "value": round(val, 1),
                    "baseline": None,
                    "z_score": 0.0,
                    "score": 0,
                    "level": "warming_up",
                }

        for key, _, _ in self.FEATURES:
            self.history[key].append(vals[key])
        self.matrix.append(vec)
        self._samples_since_fit += 1

        total_samples = len(self.matrix)
        if total_samples < self.warmup_samples:
            res = {
                "enabled": True,
                "running": True,
                "state": "warming_up",
                "overall_score": 0,
                "overall_level": "warming_up",
                "samples": total_samples,
                "warmup_target": self.warmup_samples,
                "model": "isolation_forest+mad" if SKLEARN_AVAILABLE else "robust_mad_zscore",
                "metrics": per_metric,
            }
            self._last_result = res
            return res

        pos_z_sorted = sorted(z_list, reverse=True)
        top_z = pos_z_sorted[0] if pos_z_sorted else 0.0
        second_z = pos_z_sorted[1] if len(pos_z_sorted) > 1 else 0.0
        stat_raw = min(100.0, (top_z * 16.0) + (second_z * 6.0))

        self._fit_if_needed()
        if self._model is not None:
            dec = float(self._model.decision_function(np.array([vec], dtype=float))[0])
            iso_raw = max(0.0, min(100.0, (0.15 - dec) * 260.0))
            overall_score = int(round(0.55 * stat_raw + 0.45 * iso_raw))
            model_name = "isolation_forest+mad"
        else:
            overall_score = int(round(stat_raw))
            model_name = "robust_mad_zscore"

        overall_score = max(0, min(100, overall_score))
        if overall_score >= 70:
            overall_level = "anomaly"
        elif overall_score >= 40:
            overall_level = "elevated"
        else:
            overall_level = "normal"

        res = {
            "enabled": True,
            "running": True,
            "state": "monitoring",
            "overall_score": overall_score,
            "overall_level": overall_level,
            "samples": total_samples,
            "warmup_target": self.warmup_samples,
            "model": model_name,
            "metrics": per_metric,
        }
        self._last_result = res
        return res
