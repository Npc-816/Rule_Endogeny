"""
Rule_Endogeny · Description Length Tracker
Continuously tracks total description length L_total = L(model) + L(data|model).

This is the single evaluation metric for the entire system.
All decisions (compress/keep/discard) are based on whether
they reduce L_total.
"""

import time
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class DLMeasurement:
    """Single description length measurement"""
    timestamp: float
    l_model: float       # bits to encode model
    l_data_given_model: float  # bits to encode data given model
    l_total: float       # total description length
    model_version: int
    data_size: int
    note: str = ""


class DescriptionLengthTracker:
    """
    Tracks L_total over time.

    L_total(t) = L(model_t) + L(data_t | model_t)

    The system's goal is to minimize L_total.
    When L_total stops decreasing → steady state reached.
    """

    def __init__(self, data_dir: str = None, window_size: int = 100):
        self.data_dir = Path(data_dir) if data_dir else None
        self.window_size = window_size
        self.measurements: List[DLMeasurement] = []
        self._start_time = time.time()
        self._baseline_l_total: Optional[float] = None

    def record(self, l_model: float, l_data_given_model: float,
               model_version: int, data_size: int, note: str = "") -> DLMeasurement:
        """Record a new measurement."""
        l_total = l_model + l_data_given_model
        m = DLMeasurement(
            timestamp=time.time(),
            l_model=l_model,
            l_data_given_model=l_data_given_model,
            l_total=l_total,
            model_version=model_version,
            data_size=data_size,
            note=note,
        )
        self.measurements.append(m)

        if self._baseline_l_total is None:
            self._baseline_l_total = l_total

        if len(self.measurements) > self.window_size:
            self.measurements = self.measurements[-self.window_size:]

        return m

    def latest(self) -> Optional[DLMeasurement]:
        return self.measurements[-1] if self.measurements else None

    def delta(self, n: int = 1) -> Optional[float]:
        """
        Change in L_total over last n measurements.
        Negative → compression is working (L_total decreasing).
        """
        if len(self.measurements) < n + 1:
            return None
        return self.measurements[-1].l_total - self.measurements[-(n + 1)].l_total

    def trend(self, window: int = 10) -> Dict[str, Any]:
        """
        Analyze L_total trend over recent measurements.
        Returns: {'direction': 'decreasing'|'increasing'|'stable',
                   'slope': float, 'is_converging': bool}
        """
        if len(self.measurements) < 3:
            return {"direction": "insufficient_data", "slope": 0.0, "is_converging": False}

        recent = self.measurements[-min(window, len(self.measurements)):]
        l_values = [m.l_total for m in recent]

        # Simple linear regression for slope
        n = len(l_values)
        x = list(range(n))
        x_mean = sum(x) / n
        y_mean = sum(l_values) / n

        numerator = sum((x[i] - x_mean) * (l_values[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))

        slope = numerator / denominator if denominator != 0 else 0.0

        if slope < -0.01:
            direction = "decreasing"
        elif slope > 0.01:
            direction = "increasing"
        else:
            direction = "stable"

        # Converged: slope near zero AND recent variance low
        recent_var = sum((v - y_mean) ** 2 for v in l_values) / n
        is_converging = abs(slope) < 0.001 and recent_var < 0.01

        return {
            "direction": direction,
            "slope": round(slope, 6),
            "is_converging": is_converging,
            "recent_mean": round(y_mean, 4),
            "recent_variance": round(recent_var, 6),
        }

    def compression_efficiency(self) -> Dict[str, Any]:
        """
        Compute compression efficiency metrics.
        Returns: ratio of baseline to current L_total, bits saved, etc.
        """
        if not self.measurements or self._baseline_l_total is None:
            return {"efficiency": 0.0, "bits_saved": 0.0, "compression_ratio": 1.0}

        current = self.measurements[-1].l_total
        baseline = self._baseline_l_total

        bits_saved = max(0.0, baseline - current)
        compression_ratio = current / baseline if baseline > 0 else 1.0
        efficiency = 1.0 - compression_ratio  # 0.0 = no compression, 1.0 = perfect

        return {
            "baseline_l_total": round(baseline, 4),
            "current_l_total": round(current, 4),
            "bits_saved": round(bits_saved, 4),
            "compression_ratio": round(compression_ratio, 4),
            "efficiency": round(efficiency, 4),
        }

    def should_continue_compressing(self, threshold: float = 0.001) -> bool:
        """
        Decide if compression should continue.
        Stop when L_total improvement < threshold.
        """
        if len(self.measurements) < 5:
            return True

        recent = self.measurements[-5:]
        improvements = [
            abs(recent[i - 1].l_total - recent[i].l_total)
            for i in range(1, len(recent))
        ]
        avg_improvement = sum(improvements) / len(improvements)
        return avg_improvement >= threshold

    def summary(self) -> Dict[str, Any]:
        trend = self.trend()
        efficiency = self.compression_efficiency()
        latest = self.latest()
        return {
            "n_measurements": len(self.measurements),
            "latest_l_total": round(latest.l_total, 4) if latest else None,
            "latest_l_model": round(latest.l_model, 4) if latest else None,
            "latest_l_data": round(latest.l_data_given_model, 4) if latest else None,
            "trend": trend,
            "efficiency": efficiency,
            "elapsed": round(time.time() - self._start_time, 1),
            "should_continue": self.should_continue_compressing(),
        }

    def save(self, path: Optional[str] = None):
        """Persist measurements to disk."""
        p = Path(path) if path else (self.data_dir / "dl_tracker.json" if self.data_dir else None)
        if not p:
            return
        p.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "measurements": [
                {
                    "ts": m.timestamp,
                    "l_model": m.l_model,
                    "l_data": m.l_data_given_model,
                    "l_total": m.l_total,
                    "version": m.model_version,
                    "data_size": m.data_size,
                    "note": m.note,
                }
                for m in self.measurements
            ],
            "start_time": self._start_time,
            "baseline": self._baseline_l_total,
        }
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def load(self, path: Optional[str] = None):
        """Load measurements from disk."""
        p = Path(path) if path else (self.data_dir / "dl_tracker.json" if self.data_dir else None)
        if not p or not p.exists():
            return
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            self._start_time = data.get("start_time", self._start_time)
            self._baseline_l_total = data.get("baseline")
            self.measurements.clear()
            for m in data.get("measurements", []):
                self.measurements.append(DLMeasurement(
                    timestamp=m["ts"],
                    l_model=m["l_model"],
                    l_data_given_model=m["l_data"],
                    l_total=m["l_total"],
                    model_version=m.get("version", 0),
                    data_size=m.get("data_size", 0),
                    note=m.get("note", ""),
                ))
        except Exception:
            pass
