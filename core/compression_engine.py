"""
Rule_Endogeny · Compression Engine
MDL-based online + batch compression.

Implements the Minimum Description Length principle:
    L_total = L(model) + L(data|model)
where:
    L(model)  = description length of the model (rules/structure)
    L(data|model) = error/residual cost of data given the model

Online mode: processes each input incrementally.
Batch mode: periodically re-compresses all accumulated data globally.
"""

# ═══════════════════════════════════════════════════════════
# DEPRECATED - v1 module. No longer imported or used.
# System now driven by SelfReferenceEngine (v3):
#   SymbolSpace - Surprise - Topology-conditioned Operators
# Keep for reference only. Do not modify.
# ═══════════════════════════════════════════════════════════

import math
import time
import hashlib
from typing import Any, Dict, List, Optional, Tuple


class CompressionEngine:
    """
    MDL-based compression engine.

    Core principle: the best model is the one that minimizes the total
    description length of model + data.

    L_total = L(model) + L(data|model)

    - L(model): bits needed to encode the model (rules, parameters)
    - L(data|model): bits needed to encode data given the model (error/residual)
    """

    def __init__(self, compression_threshold: float = 0.05, window_size: int = 100):
        self.compression_threshold = compression_threshold  # min improvement to accept
        self.window_size = window_size
        self.data_buffer: List[dict] = []
        self.model: dict = {  # current compressed model
            "rules": [],
            "params": {},
            "version": 0,
        }
        self.l_model_history: List[float] = []   # L(model) history
        self.l_data_history: List[float] = []   # L(data|model) history
        self.l_total_history: List[float] = []  # L_total history
        self.compression_log: List[dict] = []
        self._start_time = time.time()

    # ── Core MDL computation ────────────────────────

    def _L_model(self, model: dict) -> float:
        """
        Compute L(model): description length of the model in bits.
        Approximated as: sum of (rule_complexity × log2(rule_freq)).
        """
        rules = model.get("rules", [])
        if not rules:
            return 1.0  # minimal model cost

        total = 0.0
        for rule in rules:
            # Rule description length: character count × 8 bits
            desc_len = len(str(rule)) * 8
            freq = rule.get("applied", 1)
            # MDL: shorter rules that are used often cost less
            total += desc_len / max(1, math.log2(freq + 2))
        return total

    def _L_data_given_model(self, data: List[dict], model: dict) -> float:
        """
        Compute L(data|model): encoding cost of data given the model.
        Measured as: unexplained variance / residual error.
        """
        if not data:
            return 0.0

        rules = model.get("rules", [])
        explained = 0
        total = len(data)

        for entry in data:
            # Check if any rule "explains" this entry
            content = str(entry.get("content", entry))
            for rule in rules:
                rule_desc = str(rule.get("description", ""))
                if rule_desc and rule_desc in content:
                    explained += 1
                    break

        unexplained = total - explained
        # Encoding cost: -log2(p_explained) per bit
        if total == 0:
            return 0.0
        p_explained = explained / total
        if p_explained <= 0:
            return total * 8  # all bits unexplained
        if p_explained >= 1.0:
            return 0.0
        # Shannon: -sum(p * log2(p))
        cost = 0.0
        cost += -p_explained * math.log2(p_explained + 1e-12)
        cost += -(1 - p_explained) * math.log2((1 - p_explained) + 1e-12)
        return cost * total

    def _L_total(self, model: dict, data: List[dict]) -> float:
        """Total description length: L(model) + L(data|model)"""
        return self._L_model(model) + self._L_data_given_model(data, model)

    # ── Online compression (per input) ──────────────

    def ingest(self, data_item: dict) -> dict:
        """
        Online compression: ingest one data item.
        Returns decision: {'action': 'compress'|'keep'|'discard', ...}
        """
        self.data_buffer.append(data_item)

        # Trim buffer
        if len(self.data_buffer) > self.window_size * 2:
            self.data_buffer = self.data_buffer[-self.window_size:]

        # Compute current L_total
        l_total_before = self._L_total(self.model, self.data_buffer)

        # Try to compress: can we add a rule that reduces L_total?
        candidate_rule = self._extract_candidate_rule(data_item)
        if candidate_rule is None:
            return {
                "action": "keep",
                "reason": "no_candidate_rule",
                "l_total": l_total_before,
            }

        # Evaluate with candidate
        trial_model = dict(self.model)
        trial_model["rules"] = list(self.model.get("rules", [])) + [candidate_rule]
        l_total_after = self._L_total(trial_model, self.data_buffer)

        improvement = l_total_before - l_total_after

        if improvement > self.compression_threshold:
            # Accept: rule reduces total description length
            self.model["rules"].append(candidate_rule)
            self.model["version"] += 1
            self._record_l_history(l_total_after)
            return {
                "action": "compress",
                "reason": f"L_total reduced by {improvement:.4f}",
                "l_before": l_total_before,
                "l_after": l_total_after,
                "improvement": improvement,
                "rule": str(candidate_rule)[:100],
            }
        else:
            return {
                "action": "keep",
                "reason": f"insufficient improvement ({improvement:.4f})",
                "l_total": l_total_before,
                "improvement": improvement,
            }

    def _extract_candidate_rule(self, data_item: dict) -> Optional[dict]:
        """
        Extract a candidate compression rule from a data item.
        Looks for repeatable patterns in the data buffer.
        """
        content = str(data_item.get("content", ""))
        if len(content) < 3:
            return None

        # Count occurrences of this content pattern in buffer
        count = sum(
            1 for d in self.data_buffer
            if content in str(d.get("content", ""))
        )

        if count < 2:
            return None

        confidence = min(1.0, count / max(1, len(self.data_buffer)))
        return {
            "type": "pattern_match",
            "description": content[:80],
            "confidence": confidence,
            "applied": count,
            "source": "online_compression",
        }

    def _record_l_history(self, l_total: float):
        self.l_model_history.append(self._L_model(self.model))
        self.l_data_history.append(self._L_data_given_model(self.data_buffer, self.model))
        self.l_total_history.append(l_total)

        # Trim
        max_hist = 100
        if len(self.l_total_history) > max_hist:
            self.l_model_history = self.l_model_history[-max_hist:]
            self.l_data_history = self.l_data_history[-max_hist:]
            self.l_total_history = self.l_total_history[-max_hist:]

    # ── Batch compression ───────────────────────────

    def batch_compress(self) -> dict:
        """
        Batch compression: globally optimize the model against all buffered data.
        Uses greedy rule selection to minimize L_total.
        """
        if not self.data_buffer:
            return {"action": "none", "reason": "empty_buffer"}

        data = list(self.data_buffer)
        l_before = self._L_total(self.model, data)

        # Greedy: try removing each rule, keep if it reduces L_total
        new_rules = []
        removed = 0
        added = 0

        # Phase 1: prune useless rules
        for rule in self.model.get("rules", []):
            trial_rules = list(new_rules) + [rule]
            trial_model = {"rules": trial_rules, "params": self.model.get("params", {}), "version": 0}
            l_with = self._L_total(trial_model, data)
            l_without = self._L_total({"rules": new_rules, "params": {}, "version": 0}, data)
            if l_without - l_with > self.compression_threshold:
                new_rules.append(rule)  # rule is useful, keep it
            else:
                removed += 1

        # Phase 2: mine new rules from data
        candidates = self._mine_batch_candidates(data)
        for cand in candidates[:10]:  # limit new rules
            trial_rules = list(new_rules) + [cand]
            trial_model = {"rules": trial_rules, "params": self.model.get("params", {}), "version": 0}
            l_with = self._L_total(trial_model, data)
            l_without = self._L_total({"rules": new_rules, "params": {}, "version": 0}, data)
            if l_without - l_with > self.compression_threshold:
                new_rules.append(cand)
                added += 1

        # Update model
        self.model["rules"] = new_rules
        self.model["version"] += 1

        l_after = self._L_total(self.model, data)
        improvement = l_before - l_after

        result = {
            "action": "batch_compress",
            "l_before": l_before,
            "l_after": l_after,
            "improvement": improvement,
            "rules_before": len(self.model.get("rules", [])) + removed,
            "rules_after": len(new_rules),
            "rules_removed": removed,
            "rules_added": added,
            "converged": abs(improvement) < self.compression_threshold,
        }
        self.compression_log.append({"ts": time.time(), **result})
        self._record_l_history(l_after)
        return result

    def _mine_batch_candidates(self, data: List[dict]) -> List[dict]:
        """Mine candidate rules from batch data."""
        from collections import Counter
        pattern_counts = Counter()
        for entry in data:
            content = str(entry.get("content", ""))[:50]
            if len(content) >= 3:
                pattern_counts[content] += 1

        candidates = []
        for pattern, count in pattern_counts.most_common(20):
            if count < 2:
                break
            confidence = min(1.0, count / max(1, len(data)))
            candidates.append({
                "type": "batch_pattern",
                "description": pattern,
                "confidence": confidence,
                "applied": count,
                "source": "batch_mining",
            })
        return candidates

    # ── Query interface ─────────────────────────────

    def current_l_total(self) -> float:
        """Current total description length."""
        return self._L_total(self.model, self.data_buffer)

    def stats(self) -> dict:
        return {
            "l_model": round(self._L_model(self.model), 4),
            "l_data": round(self._L_data_given_model(self.data_buffer, self.model), 4),
            "l_total": round(self.current_l_total(), 4),
            "model_version": self.model["version"],
            "rule_count": len(self.model.get("rules", [])),
            "buffer_size": len(self.data_buffer),
            "history_len": len(self.l_total_history),
            "is_converged": self.is_converged(),
        }

    def is_converged(self) -> bool:
        """Check if L_total has stopped decreasing (steady state)."""
        if len(self.l_total_history) < 5:
            return False
        recent = self.l_total_history[-5:]
        delta = max(recent) - min(recent)
        return delta < self.compression_threshold

    def get_model_rules(self) -> List[dict]:
        return list(self.model.get("rules", []))

    def reset_model(self):
        """Reset the compressed model (use with caution)."""
        self.model = {"rules": [], "params": {}, "version": 0}
        self.l_model_history.clear()
        self.l_data_history.clear()
        self.l_total_history.clear()
