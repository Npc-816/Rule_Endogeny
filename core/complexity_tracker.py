"""
Rule_Endogeny · Rule Complexity & Entropy Tracker

Tracks rule complexity growth over time. When complexity growth
rate drops to zero or negative, the system has converged on
a minimal sufficient description — the steady state.
"""

import time
import math
import re
from collections import Counter
from typing import Optional


class ComplexityTracker:
    """Tracks rule complexity and entropy over measurement windows"""

    def __init__(self, window_size: int = 20):
        self.history: list[dict] = []
        self.rule_count_history: list[int] = []
        self.entropy_history: list[float] = []
        self.window_size = window_size
        self._start_time = time.time()

    def measure(self, rules: list, dsl_rules: list = None) -> dict:
        """Measure current rule complexity and record history."""
        rule_count = len(rules)

        avg_length = 0.0
        if rules:
            total_chars = sum(len(str(r)) for r in rules)
            avg_length = total_chars / rule_count

        type_counter: dict[str, int] = {}
        for r in rules:
            t = r.get("type", "unknown") if isinstance(r, dict) else "unknown"
            type_counter[t] = type_counter.get(t, 0) + 1
        type_diversity = len(type_counter)

        entropy = self._calculate_entropy(rules)

        dsl_ratio = 0.0
        if dsl_rules is not None and rule_count > 0:
            dsl_ratio = len(dsl_rules) / rule_count

        measurement = {
            "timestamp": time.time(),
            "elapsed": round(time.time() - self._start_time, 1),
            "rule_count": rule_count,
            "avg_length": round(avg_length, 1),
            "type_diversity": type_diversity,
            "entropy": round(entropy, 4),
            "dsl_ratio": round(dsl_ratio, 3),
            "complexity_score": round(rule_count * avg_length / 100, 2),
        }

        self.history.append(measurement)
        self.rule_count_history.append(rule_count)
        self.entropy_history.append(entropy)

        if len(self.history) > self.window_size:
            self.history = self.history[-self.window_size:]
            self.rule_count_history = self.rule_count_history[-self.window_size:]
            self.entropy_history = self.entropy_history[-self.window_size:]

        return measurement

    def growth_rate(self) -> dict:
        """Compute complexity growth rate and trend."""
        if len(self.rule_count_history) < 2:
            return {
                "rule_count_growth": 0.0,
                "entropy_growth": 0.0,
                "trend": "insufficient_data",
                "is_converging": False,
            }

        window = min(5, len(self.rule_count_history))
        recent_counts = self.rule_count_history[-window:]
        recent_entropy = self.entropy_history[-window:]

        rc_start = recent_counts[0]
        rc_end = recent_counts[-1]
        rc_growth = (rc_end - rc_start) / max(rc_start, 1)

        e_start = recent_entropy[0]
        e_end = recent_entropy[-1]
        e_growth = (e_end - e_start) / max(abs(e_start), 0.001)

        if rc_growth <= 0 and e_growth <= 0:
            trend = "converging"
        elif rc_growth < -0.1:
            trend = "simplifying"
        elif abs(rc_growth) < 0.01 and abs(e_growth) < 0.01:
            trend = "stable"
        elif rc_growth > 0.1:
            trend = "expanding"
        else:
            trend = "fluctuating"

        return {
            "rule_count_growth": round(rc_growth, 4),
            "entropy_growth": round(e_growth, 4),
            "trend": trend,
            "is_converging": trend in ("converging", "simplifying", "stable"),
        }

    def is_at_steady_state(self) -> bool:
        """Check if the system has reached steady state (convergence)."""
        growth = self.growth_rate()
        return bool(
            growth["is_converging"] and abs(growth["rule_count_growth"]) < 0.05
        )

    def latest(self) -> Optional[dict]:
        return self.history[-1] if self.history else None

    def summary(self) -> dict:
        growth = self.growth_rate()
        latest = self.latest()
        return {
            "latest": latest,
            "growth": growth,
            "history_len": len(self.history),
            "at_steady_state": self.is_at_steady_state(),
        }

    def _calculate_entropy(self, rules: list) -> float:
        """Calculate Shannon entropy of rule descriptions."""
        if not rules:
            return 0.0

        words: list[str] = []
        for r in rules:
            desc = str(r).lower()
            tokens = re.findall(r"\b[a-z]{3,}\b", desc)
            words.extend(tokens)

        if not words:
            return 0.0

        freq: dict[str, int] = dict(Counter(words))
        total = len(words)
        entropy = 0.0
        for count in freq.values():
            p = count / total
            entropy -= p * math.log(p)

        return entropy

    def save(self, path: str):
        import json
        from pathlib import Path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        data = {
            "history": self.history,
            "rule_count_history": self.rule_count_history,
            "entropy_history": self.entropy_history,
            "window_size": self.window_size,
            "_start_time": self._start_time,
        }
        Path(path).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def load(self, path: str):
        import json
        from pathlib import Path
        if not Path(path).exists():
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            self.history = data.get("history", [])
            self.rule_count_history = data.get("rule_count_history", [])
            self.entropy_history = data.get("entropy_history", [])
            self.window_size = data.get("window_size", self.window_size)
            self._start_time = data.get("_start_time", self._start_time)
        except Exception:
            pass
