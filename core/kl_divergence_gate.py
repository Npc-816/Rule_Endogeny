"""
Rule_Endogeny · KL Divergence Gate
Input gating based on KL divergence threshold.

Filters incoming data by measuring how much new information
the input contributes relative to the current model.
If KL(new_data || model) < threshold → discard (no new information).
If KL(new_data || model) >= threshold → accept and process.
"""

# ═══════════════════════════════════════════════════════════
# DEPRECATED - v1 module. No longer imported or used.
# System now driven by SelfReferenceEngine (v3):
#   SymbolSpace - Surprise - Topology-conditioned Operators
# Keep for reference only. Do not modify.
# ═══════════════════════════════════════════════════════════

import math
import time
from typing import Any, Dict, List, Optional
from collections import Counter


class KLDivergenceGate:
    """
    Input gate based on Kullback-Leibler divergence.

    Measures the information gain of new data relative to the current model.
    Low KL divergence → data is already well-explained by the model → discard.
    High KL divergence → data contains new information → accept.

    KL(P || Q) = sum( P(x) * log(P(x) / Q(x)) )
    where P = empirical distribution of new data
          Q = model's predicted distribution
    """

    def __init__(self, threshold: float = 0.1, window_size: int = 50):
        self.threshold = threshold
        self.window_size = window_size
        self.model_distribution: Dict[str, float] = {}   # Q: model's distribution
        self.recent_kl_values: List[float] = []
        self.accept_count: int = 0
        self.reject_count: int = 0
        self._history: List[dict] = []
        self._start_time = time.time()

    def update_model_distribution(self, rules: List[dict]):
        """
        Update the model's distribution Q from the current rule set.
        Each rule contributes to the model's predictive distribution.
        """
        self.model_distribution.clear()
        total_weight = 0.0

        for rule in rules:
            desc = str(rule.get("description", ""))
            confidence = rule.get("confidence", 0.5)
            applied = rule.get("applied", 1)
            weight = confidence * math.log2(applied + 2)
            # Tokenize description into features
            tokens = self._tokenize(desc)
            for token in tokens:
                self.model_distribution[token] = self.model_distribution.get(token, 0) + weight
                total_weight += weight

        # Normalize to probability distribution
        if total_weight > 0:
            for token in self.model_distribution:
                self.model_distribution[token] /= total_weight

    def compute_kl(self, data_item: dict) -> float:
        """
        Compute KL divergence between data item and model distribution.
        Returns KL(data_item || model).

        High value → data contains information not in the model → accept.
        Low value → data is well-explained by model → discard.
        """
        content = str(data_item.get("content", data_item.get("data", "")))
        if not content:
            return 0.0

        # P: empirical distribution of the data item
        p = self._build_distribution(content)

        # Q: model's distribution
        q = self.model_distribution

        if not p:
            return 0.0

        # KL(P || Q) = sum( P(x) * log(P(x) / Q(x)) )
        # Handle unseen tokens: add small epsilon to Q
        epsilon = 1e-12
        kl = 0.0
        for token, p_token in p.items():
            q_token = q.get(token, epsilon)
            kl += p_token * math.log2(p_token / q_token)

        return max(0.0, kl)  # KL is always non-negative

    def _build_distribution(self, text: str) -> Dict[str, float]:
        """Build empirical distribution from text (character n-gram model)."""
        tokens = self._tokenize(text)
        if not tokens:
            return {}
        counts = Counter(tokens)
        total = sum(counts.values())
        return {t: c / total for t, c in counts.items()}

    def _tokenize(self, text: str) -> List[str]:
        """Tokenize text into features."""
        import re
        # Character 3-grams + words
        chars = list(text)
        ngrams = ["".join(chars[i:i + 3]) for i in range(len(chars) - 2)]
        words = re.findall(r"\b\w{3,}\b", text.lower())
        return ngrams + words

    def evaluate(self, data_item: dict) -> dict:
        """
        Evaluate whether to accept or reject a data item.
        Returns: {'decision': 'accept'|'reject', 'kl': float, ...}
        """
        kl = self.compute_kl(data_item)

        # Record
        self.recent_kl_values.append(kl)
        if len(self.recent_kl_values) > self.window_size:
            self.recent_kl_values = self.recent_kl_values[-self.window_size:]

        if kl >= self.threshold:
            self.accept_count += 1
            decision = "accept"
        else:
            self.reject_count += 1
            decision = "reject"

        result = {
            "decision": decision,
            "kl_divergence": round(kl, 6),
            "threshold": self.threshold,
            "reason": f"KL {'>=' if kl >= self.threshold else '<'} threshold",
        }
        self._history.append({"ts": time.time(), **result})
        if len(self._history) > self.window_size * 2:
            self._history = self._history[-self.window_size * 2:]

        return result

    def set_threshold(self, threshold: float):
        """Dynamically adjust the KL threshold."""
        self.threshold = max(0.0, threshold)

    def adaptive_threshold(self):
        """
        Adapt threshold based on recent KL values.
        If too many items are rejected, lower threshold.
        If too many items are accepted, raise threshold.
        """
        if len(self.recent_kl_values) < 10:
            return

        mean_kl = sum(self.recent_kl_values) / len(self.recent_kl_values)
        std_kl = math.sqrt(
            sum((k - mean_kl) ** 2 for k in self.recent_kl_values) /
            len(self.recent_kl_values)
        )

        total = self.accept_count + self.reject_count
        if total < 10:
            return

        accept_rate = self.accept_count / total

        # Target: 30% accept rate (filter out redundant data)
        if accept_rate < 0.2:
            self.threshold = max(0.01, self.threshold * 0.9)
        elif accept_rate > 0.5:
            self.threshold = self.threshold * 1.1

    def stats(self) -> dict:
        recent = self.recent_kl_values[-20:] if self.recent_kl_values else []
        return {
            "threshold": self.threshold,
            "accept_count": self.accept_count,
            "reject_count": self.reject_count,
            "accept_rate": round(
                self.accept_count / max(1, self.accept_count + self.reject_count), 4
            ),
            "recent_kl_mean": round(sum(recent) / max(1, len(recent)), 6),
            "recent_kl_max": round(max(recent) if recent else 0, 6),
            "model_distribution_size": len(self.model_distribution),
        }
