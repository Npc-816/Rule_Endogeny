"""
Rule_Endogeny · Batch Compression Scheduler
Periodic global compression scheduling and orchestration.

Periodically triggers batch compression when:
1. Data buffer has accumulated enough entries
2. Free energy has plateaued (dF/dt ≈ 0)
3. Scheduled interval has elapsed
"""

# ═══════════════════════════════════════════════════════════
# DEPRECATED - v1 module. No longer imported or used.
# System now driven by SelfReferenceEngine (v3):
#   SymbolSpace - Surprise - Topology-conditioned Operators
# Keep for reference only. Do not modify.
# ═══════════════════════════════════════════════════════════

import time
import threading
import math
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum


class BatchStrategy(Enum):
    """Batch compression strategies"""
    SCHEDULED = "scheduled"        # fixed interval
    BUFFER_SIZE = "buffer_size"    # data reaches threshold
    GRADIENT = "gradient"          # free energy plateau
    MANUAL = "manual"              # explicitly triggered


@dataclass
class BatchReport:
    """Result of a batch compression cycle"""
    timestamp: float
    strategy: BatchStrategy
    n_rules_before: int
    n_rules_after: int
    n_removed: int
    n_added: int
    l_total_before: float
    l_total_after: float
    improvement: float
    duration_seconds: float
    converged: bool


class BatchCompressor:
    """
    Scheduler for periodic batch compression.

    Triggers batch compression cycles based on configurable strategies.
    Each cycle:
    1. Evaluates all buffered data against current model
    2. Prunes rules that don't reduce L_total
    3. Mines new rules that reduce L_total
    4. Updates model and reports results

    Batch compression is more thorough than online compression:
    it can see the full dataset and make global optimization decisions.
    """

    def __init__(self,
                 compression_engine=None,
                 scheduler_interval: float = 60.0,
                 buffer_trigger: int = 100,
                 gradient_trigger: float = 0.0005,
                 max_rules: int = 1000,
                 auto_schedule: bool = True):
        """
        Args:
            compression_engine: CompressionEngine instance
            scheduler_interval: seconds between scheduled compressions
            buffer_trigger: data buffer size that triggers compression
            gradient_trigger: |dF/dt| threshold to trigger gradient-based compression
            max_rules: maximum number of rules to keep
            auto_schedule: enable periodic scheduled compression
        """
        self.engine = compression_engine
        self.scheduler_interval = scheduler_interval
        self.buffer_trigger = buffer_trigger
        self.gradient_trigger = gradient_trigger
        self.max_rules = max_rules
        self.auto_schedule = auto_schedule

        self.reports: List[BatchReport] = []
        self._last_batch_time = time.time()
        self._total_batches = 0
        self._last_f: Optional[float] = None
        self._f_plateau_count = 0
        self._scheduler_thread: Optional[threading.Thread] = None
        self._running = False
        self._lock = threading.Lock()

    def start(self):
        """Start the background scheduler thread."""
        if self._running:
            return
        self._running = True
        if self.auto_schedule:
            self._scheduler_thread = threading.Thread(
                target=self._scheduler_loop,
                daemon=True,
                name="batch-compressor-scheduler"
            )
            self._scheduler_thread.start()

    def stop(self):
        """Stop the background scheduler."""
        self._running = False
        if self._scheduler_thread:
            self._scheduler_thread.join(timeout=2)

    def _scheduler_loop(self):
        """Background scheduler loop."""
        while self._running:
            time.sleep(self.scheduler_interval)
            if not self._running:
                break
            try:
                if self._should_schedule():
                    report = self.run_batch(BatchStrategy.SCHEDULED)
                    self.reports.append(report)
            except Exception:
                pass

    def _should_schedule(self) -> bool:
        """Check if batch compression should be triggered."""
        if not self.engine:
            return False

        now = time.time()

        # Strategy 1: time elapsed
        if now - self._last_batch_time >= self.scheduler_interval:
            return True

        # Strategy 2: buffer size
        buffer_size = len(self.engine.data_buffer) if hasattr(self.engine, 'data_buffer') else 0
        if buffer_size >= self.buffer_trigger:
            return True

        return False

    def check_and_run(self, current_free_energy: float) -> Optional[BatchReport]:
        """
        Check if compression should be triggered and run if so.
        Call this from the main loop.
        """
        if not self.engine:
            return None

        # Strategy 3: gradient-based: plateau detection
        if self._last_f is not None:
            delta_f = abs(current_free_energy - self._last_f)
            if delta_f < self.gradient_trigger:
                self._f_plateau_count += 1
            else:
                self._f_plateau_count = 0

            self._last_f = current_free_energy

            if self._f_plateau_count >= 5:
                self._f_plateau_count = 0
                return self.run_batch(BatchStrategy.GRADIENT)

        if self._last_f is None:
            self._last_f = current_free_energy

        return None

    def run_batch(self, strategy: BatchStrategy) -> Optional[BatchReport]:
        """Execute a batch compression cycle."""
        if not self.engine:
            return None

        with self._lock:
            start_time = time.time()

            stats_before = self.engine.stats()
            rules_before = stats_before.get("rule_count", 0)
            l_before = stats_before.get("l_total", 0)

            result = self.engine.batch_compress()

            stats_after = self.engine.stats()
            rules_after = stats_after.get("rule_count", 0)
            l_after = stats_after.get("l_total", 0)

            duration = time.time() - start_time
            self._last_batch_time = time.time()
            self._total_batches += 1

            report = BatchReport(
                timestamp=start_time,
                strategy=strategy,
                n_rules_before=rules_before,
                n_rules_after=rules_after,
                n_removed=result.get("rules_removed", 0),
                n_added=result.get("rules_added", 0),
                l_total_before=round(l_before, 4),
                l_total_after=round(l_after, 4),
                improvement=round(l_before - l_after, 4),
                duration_seconds=round(duration, 4),
                converged=result.get("converged", False),
            )

            # Rule count cap
            if rules_after > self.max_rules and self.engine.model.get("rules"):
                self.engine.model["rules"] = self.engine.model["rules"][:self.max_rules]

            return report

    def stats(self) -> Dict[str, Any]:
        """Get batch compressor statistics."""
        recent = self.reports[-10:] if self.reports else []
        total_improvement = sum(r.improvement for r in self.reports) if self.reports else 0

        return {
            "total_batches": self._total_batches,
            "last_batch_time": self._last_batch_time,
            "total_improvement": round(total_improvement, 4),
            "recent_reports": [
                {
                    "ts": r.timestamp,
                    "strategy": r.strategy.value,
                    "rules": f"{r.n_rules_before} -> {r.n_rules_after}",
                    "improvement": r.improvement,
                    "converged": r.converged,
                }
                for r in recent
            ],
            "scheduler_interval": self.scheduler_interval,
            "scheduler_running": self._running,
        }

    def save_reports(self, path: str):
        """Persist reports to disk."""
        import json
        from pathlib import Path

        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "total_batches": self._total_batches,
            "scheduler_interval": self.scheduler_interval,
            "reports": [
                {
                    "timestamp": r.timestamp,
                    "strategy": r.strategy.value,
                    "n_rules_before": r.n_rules_before,
                    "n_rules_after": r.n_rules_after,
                    "n_removed": r.n_removed,
                    "n_added": r.n_added,
                    "l_total_before": r.l_total_before,
                    "l_total_after": r.l_total_after,
                    "improvement": r.improvement,
                    "duration_seconds": r.duration_seconds,
                    "converged": r.converged,
                }
                for r in self.reports
            ],
        }
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
