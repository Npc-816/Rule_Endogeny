"""
Rule_Endogeny · Free Energy Controller
Free energy gradient computation and decision-making.

Based on the Free Energy Principle:
    F = D_KL(Q||P) + H(Q)  [variational free energy]
    In MDL terms: F ≈ L_total = L(model) + L(data|model)

The controller:
1. Computes free energy gradient (dF/dt)
2. Makes decisions to minimize F:
   - compress: add/refine rules to reduce L(model) + L(data|model)
   - discard: remove data that doesn't reduce F
   - merge: consolidate redundant model components
3. Tracks gradient to detect convergence (steady state)
"""

# ═══════════════════════════════════════════════════════════
# DEPRECATED - v1 module. No longer imported or used.
# System now driven by SelfReferenceEngine (v3):
#   SymbolSpace - Surprise - Topology-conditioned Operators
# Keep for reference only. Do not modify.
# ═══════════════════════════════════════════════════════════

import time
import math
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class FreeEnergyDecision:
    """Decision made by the free energy controller"""
    timestamp: float
    action: str          # 'compress' | 'discard' | 'merge' | 'idle'
    free_energy_before: float
    free_energy_after: float
    delta_f: float       # change in free energy (negative = improvement)
    reason: str
    metadata: dict = field(default_factory=dict)


class FreeEnergyController:
    """
    Free energy controller for the compression system.

    The single objective: minimize F = L_total = L(model) + L(data|model)

    Decision logic:
    - If dF/dt is negative and large → keep current strategy
    - If dF/dt ≈ 0 → system converged (steady state)
    - If dF/dt is positive → current action is bad, try different action
    - Periodically trigger batch compression when F plateaus
    """

    def __init__(self, data_dir: str = None, gradient_window: int = 20):
        self.data_dir = data_dir
        self.gradient_window = gradient_window
        self.free_energy_history: List[float] = []
        self.decision_history: List[FreeEnergyDecision] = []
        self._last_decision_time = time.time()
        self._batch_compression_counter = 0
        self._start_time = time.time()

        # Thresholds
        self.convergence_threshold = 0.001   # dF/dt < this → converged
        self.action_interval = 1.0             # min seconds between decisions
        self.batch_compression_interval = 100    # decisions before batch compress

    def compute_free_energy(self, l_model: float, l_data_given_model: float) -> float:
        """
        Compute free energy F = L_total = L(model) + L(data|model).
        This is the exact MDL formulation.
        """
        return l_model + l_data_given_model

    def update(self, l_model: float, l_data_given_model: float,
               model_version: int, data_size: int) -> Dict[str, Any]:
        """
        Update controller with new measurements.
        Returns decision dict.
        """
        f = self.compute_free_energy(l_model, l_data_given_model)
        self.free_energy_history.append(f)

        if len(self.free_energy_history) > self.gradient_window * 3:
            self.free_energy_history = self.free_energy_history[-self.gradient_window * 3:]

        # Make decision
        now = time.time()
        if now - self._last_decision_time < self.action_interval:
            return {"action": "idle", "reason": "too_soon", "free_energy": f}

        decision = self._make_decision(f, l_model, l_data_given_model,
                                      model_version, data_size)
        self._last_decision_time = now
        return decision

    def _make_decision(self, f: float, l_model: float, l_data: float,
                       model_version: int, data_size: int) -> Dict[str, Any]:
        """Core decision logic based on free energy gradient."""
        gradient = self._compute_gradient()

        if gradient is None:
            # No history yet → compress
            return self._decide("compress", f, f, "first_decision", {
                "gradient": None,
            })

        # Check convergence
        if self.is_converged():
            self._batch_compression_counter += 1
            if self._batch_compression_counter >= self.batch_compression_interval:
                    self._batch_compression_counter = 0
                    return self._decide("batch_compress", f, f, "converged_periodic_batch", {
                        "gradient": round(gradient, 6),
                    })
            return self._decide("idle", f, f, "converged", {
                "gradient": round(gradient, 6),
            })

        # Gradient negative (F decreasing) → keep compressing
        if gradient < -0.01:
            self._batch_compression_counter += 1
            if self._batch_compression_counter >= self.batch_compression_interval:
                self._batch_compression_counter = 0
                return self._decide("batch_compress", f, f, "periodic_batch", {
                    "gradient": round(gradient, 6),
                })
            return self._decide("compress", f, f, "gradient_negative", {
                "gradient": round(gradient, 6),
            })

        # Gradient ~0 but not converged → try merge
        if abs(gradient) < 0.01:
            return self._decide("merge", f, f, "gradient_plateau", {
                "gradient": round(gradient, 6),
            })

        # Gradient positive (F increasing) → discard recent changes
        if gradient > 0.01:
            return self._decide("discard", f, f, "gradient_positive", {
                "gradient": round(gradient, 6),
            })

        return self._decide("idle", f, f, "default", {"gradient": round(gradient, 6)})

    def _decide(self, action: str, f_before: float, f_after: float,
                reason: str, metadata: dict) -> Dict[str, Any]:
        """Record and return a decision."""
        delta = f_after - f_before
        d = FreeEnergyDecision(
            timestamp=time.time(),
            action=action,
            free_energy_before=f_before,
            free_energy_after=f_after,
            delta_f=delta,
            reason=reason,
        )
        self.decision_history.append(d)
        if len(self.decision_history) > 200:
            self.decision_history = self.decision_history[-200:]

        return {
            "action": action,
            "free_energy": f_before,
            "delta_f": round(delta, 6),
            "gradient": metadata.get("gradient"),
            "reason": reason,
            "should_continue": not self.is_converged(),
        }

    def _compute_gradient(self) -> Optional[float]:
        """
        Compute dF/dt as the slope of recent F values.
        Uses simple linear regression over the gradient window.
        """
        if len(self.free_energy_history) < 3:
            return None

        recent = self.free_energy_history[-self.gradient_window:]
        n = len(recent)

        x = list(range(n))
        x_mean = sum(x) / n
        y_mean = sum(recent) / n

        numerator = sum((x[i] - x_mean) * (recent[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))

        return numerator / denominator if denominator != 0 else 0.0

    def is_converged(self) -> bool:
        """
        Check if the system has converged (reached steady state).
        Converged when: |dF/dt| < convergence_threshold for N consecutive measurements.
        """
        if len(self.free_energy_history) < 10:
            return False

        recent = self.free_energy_history[-10:]
        gradient = self._compute_gradient()
        if gradient is None:
            return False

        # Check if F is no longer decreasing
        recent_improvements = [
            recent[i - 1] - recent[i]
            for i in range(1, len(recent))
        ]
        avg_improvement = sum(recent_improvements) / len(recent_improvements)

        return abs(gradient) < self.convergence_threshold and avg_improvement < self.convergence_threshold

    def stats(self) -> Dict[str, Any]:
        gradient = self._compute_gradient()
        latest = self.free_energy_history[-1] if self.free_energy_history else None
        action_counts: Dict[str, int] = {}
        for d in self.decision_history:
            action_counts[d.action] = action_counts.get(d.action, 0) + 1

        return {
            "free_energy": latest,
            "gradient": round(gradient, 6) if gradient is not None else None,
            "is_converged": self.is_converged(),
            "n_measurements": len(self.free_energy_history),
            "n_decisions": len(self.decision_history),
            "action_counts": action_counts,
            "elapsed": round(time.time() - self._start_time, 1),
        }

    def reset(self):
        """Reset controller state (use with caution)."""
        self.free_energy_history.clear()
        self.decision_history.clear()
        self._batch_compression_counter = 0
        self._start_time = time.time()
