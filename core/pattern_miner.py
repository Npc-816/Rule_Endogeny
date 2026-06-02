"""
Rule_Endogeny · Pattern Mining Engine
Temporal pattern mining / association rules / anomaly detection / clustering.
Stripped of all biological metaphors.
"""

# ═══════════════════════════════════════════════════════════
# DEPRECATED - v1 module. No longer imported or used.
# System now driven by SelfReferenceEngine (v3):
#   SymbolSpace - Surprise - Topology-conditioned Operators
# Keep for reference only. Do not modify.
# ═══════════════════════════════════════════════════════════

import time
import math
from collections import defaultdict, Counter
from dataclasses import dataclass, field
from typing import Any

from .gpu_engine import GPUEngine


@dataclass
class TemporalPattern:
    """Temporal behavioral pattern"""
    name: str
    sequence: list[str]
    frequency: int
    avg_interval: float
    confidence: float
    first_seen: float
    last_seen: float


@dataclass
class AssociationRule:
    """Association rule A -> B"""
    antecedent: str
    consequent: str
    support: float
    confidence: float
    lift: float


@dataclass
class Anomaly:
    """Anomaly detection result"""
    topic: str
    expected_freq: float
    actual_freq: float
    deviation: float
    severity: str  # low / medium / high
    timestamp: float


class PatternMiner:
    """
    Pattern recognition engine for event stream mining.
    Extracts temporal patterns, association rules, and anomalies
    from the event bus history.
    """

    def __init__(self, window_size: int = 200, min_support: int = 3):
        self.window_size = window_size
        self.min_support = min_support
        self._event_buffer: list[dict] = []
        self._temporal_patterns: list[TemporalPattern] = []
        self._association_rules: list[AssociationRule] = []
        self._anomalies: list[Anomaly] = []
        self._topic_freq_history: dict[str, list[float]] = defaultdict(list)
        self._last_analysis = 0.0
        self.gpu = GPUEngine()

    def feed(self, event: dict):
        """Feed an event into the buffer"""
        self._event_buffer.append({
            "topic": event.get("topic", ""),
            "data": str(event.get("data", ""))[:100],
            "timestamp": event.get("timestamp", time.time()),
        })
        if len(self._event_buffer) > self.window_size * 2:
            self._event_buffer = self._event_buffer[-self.window_size:]

    def analyze(self) -> dict:
        """Run full pattern analysis"""
        if len(self._event_buffer) < self.min_support:
            return {"status": "insufficient_data", "count": len(self._event_buffer)}

        self._last_analysis = time.time()
        self._mine_temporal_patterns()
        self._mine_association_rules()
        self._detect_anomalies()

        return {
            "temporal_patterns": len(self._temporal_patterns),
            "association_rules": len(self._association_rules),
            "anomalies": len(self._anomalies),
            "top_patterns": [p.name for p in self._temporal_patterns[:5]],
        }

    def _mine_temporal_patterns(self):
        """Mine frequent temporal patterns (simplified PrefixSpan)"""
        self._temporal_patterns = []
        events = self._event_buffer[-self.window_size:]

        windows = []
        current_window = []
        window_start = events[0]["timestamp"] if events else 0

        for e in events:
            if e["timestamp"] - window_start > 5.0:
                if current_window:
                    windows.append(current_window)
                current_window = []
                window_start = e["timestamp"]
            current_window.append(e["topic"])

        if current_window:
            windows.append(current_window)

        ngram_counts = Counter()
        ngram_timestamps: dict[tuple, list[float]] = defaultdict(list)

        for w in windows:
            for n in [2, 3]:
                for i in range(len(w) - n + 1):
                    ngram = tuple(w[i:i + n])
                    ngram_counts[ngram] += 1
                    ngram_timestamps[ngram].append(time.time())

        for ngram, count in ngram_counts.most_common(20):
            if count < self.min_support:
                continue
            tss = ngram_timestamps[ngram]
            intervals = [tss[i + 1] - tss[i] for i in range(len(tss) - 1)]
            avg_interval = sum(intervals) / len(intervals) if intervals else 0

            self._temporal_patterns.append(TemporalPattern(
                name=" -> ".join(ngram),
                sequence=list(ngram),
                frequency=count,
                avg_interval=avg_interval,
                confidence=min(1.0, count / max(1, len(windows))),
                first_seen=tss[0] if tss else 0,
                last_seen=tss[-1] if tss else 0,
            ))

    def _mine_association_rules(self):
        """Mine association rules between events (simplified Apriori)"""
        self._association_rules = []
        events = self._event_buffer[-self.window_size:]

        transactions = []
        current_tx = set()
        tx_start = events[0]["timestamp"] if events else 0

        for e in events:
            if e["timestamp"] - tx_start > 10.0:
                if current_tx:
                    transactions.append(current_tx)
                current_tx = set()
                tx_start = e["timestamp"]
            current_tx.add(e["topic"])

        if current_tx:
            transactions.append(current_tx)

        total_tx = len(transactions)
        if total_tx < self.min_support:
            return

        item_counts = Counter()
        for tx in transactions:
            item_counts.update(tx)

        pair_counts = Counter()
        for tx in transactions:
            items = list(tx)
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    pair_counts[(items[i], items[j])] += 1

        for (a, b), pair_count in pair_counts.most_common(30):
            support = pair_count / total_tx
            if support < 0.05:
                continue

            conf_ab = pair_count / max(1, item_counts[a])
            lift_ab = conf_ab / max(0.01, item_counts[b] / total_tx)

            if conf_ab > 0.3 and lift_ab > 1.2:
                self._association_rules.append(AssociationRule(
                    antecedent=a, consequent=b,
                    support=round(support, 3),
                    confidence=round(conf_ab, 3),
                    lift=round(lift_ab, 2),
                ))

    def _detect_anomalies(self):
        """Detect anomalies via frequency deviation"""
        self._anomalies = []
        events = self._event_buffer[-self.window_size:]

        topic_windows: dict[str, list[int]] = defaultdict(list)
        window_size_sec = 30.0
        current_counts = Counter()
        window_start = events[0]["timestamp"] if events else 0

        for e in events:
            if e["timestamp"] - window_start > window_size_sec:
                for topic, count in current_counts.items():
                    topic_windows[topic].append(count)
                current_counts = Counter()
                window_start = e["timestamp"]
            current_counts[e["topic"]] += 1

        for topic, counts in topic_windows.items():
            if len(counts) < 3:
                continue
            mean = sum(counts) / len(counts)
            variance = sum((c - mean) ** 2 for c in counts) / len(counts)
            std = math.sqrt(variance) if variance > 0 else 1.0

            latest = counts[-1]
            deviation = abs(latest - mean) / std if std > 0 else 0

            if deviation > 2.0:
                severity = "high" if deviation > 3.0 else "medium"
                self._anomalies.append(Anomaly(
                    topic=topic,
                    expected_freq=round(mean, 2),
                    actual_freq=latest,
                    deviation=round(deviation, 2),
                    severity=severity,
                    timestamp=time.time(),
                ))

    def get_temporal_patterns(self, min_confidence: float = 0.3) -> list[dict]:
        return [
            {"name": p.name, "frequency": p.frequency, "confidence": round(p.confidence, 2),
             "avg_interval": round(p.avg_interval, 1)}
            for p in self._temporal_patterns
            if p.confidence >= min_confidence
        ]

    def get_association_rules(self, min_lift: float = 1.0) -> list[dict]:
        return [
            {"antecedent": r.antecedent, "consequent": r.consequent,
             "support": r.support, "confidence": r.confidence, "lift": r.lift}
            for r in self._association_rules
            if r.lift >= min_lift
        ]

    def get_anomalies(self, severity: str = None) -> list[dict]:
        result = self._anomalies
        if severity:
            result = [a for a in result if a.severity == severity]
        return [
            {"topic": a.topic, "expected": a.expected_freq, "actual": a.actual_freq,
             "deviation": a.deviation, "severity": a.severity}
            for a in result
        ]

    def summary(self) -> dict:
        return {
            "temporal_patterns": len(self._temporal_patterns),
            "association_rules": len(self._association_rules),
            "anomalies": len(self._anomalies),
            "top_pattern": self._temporal_patterns[0].name if self._temporal_patterns else None,
            "top_rule": f"{self._association_rules[0].antecedent} -> {self._association_rules[0].consequent}"
            if self._association_rules else None,
            "last_analysis": self._last_analysis,
        }
