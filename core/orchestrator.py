"""
Rule_Endogeny · Main Orchestrator (v2)
======================================
Non-equilibrium steady-state rule endogenous system.

Architecture (v2):
    External Input → Perturbation (not data extraction)
    → Symbol Space (internal graph)
    → Self-Reference Engine (4 operators: INDUCE/RESOLVE/COMPOSE/DISSOLVE)
    → Endogenous Rules (compression artifacts)

Fundamental change from v1:
    v1: rules = pattern_match(external_data)
    v2: rules = graph_compression(internal_state)

External inputs are perturbations — they inject entropy into local regions of
the internal symbol graph. The system responds by applying internal operators
to compress the resulting disorder. Rules are the stable compression artifacts.
"""

import time
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from .event_bus import EventBus
from .symbol_space import SymbolSpace
from .self_reference_engine import SelfReferenceEngine, EndogenousRule
from .rule_endogeny_core import RuleEndogenyCore, CoreState
from .description_length_tracker import DescriptionLengthTracker
from .complexity_tracker import ComplexityTracker
from .memory_store import MemoryStore
from .perception import SystemSensor, LogScanner


class RuleEndogenyOrchestrator:
    """
    Main orchestrator for the v2 rule endogenous system.

    Core loop (autonomous):
    1. Internal tick: select operator → apply → measure L_total → accept/reject
    2. Decay: all nodes and edges lose activation over time
    3. Perturbation: external input injects entropy into symbol graph
    4. Rule emergence: compression artifacts are recorded as endogenous rules
    """

    def __init__(self, data_dir: str = None, config: dict = None):
        self.config = config or self._default_config()
        self.data_dir = Path(data_dir) if data_dir else Path("./data")
        self.data_dir.mkdir(parents=True, exist_ok=True)

        # ── New Core (replaces compression_engine + kl_gate + pattern_miner) ──
        self.core = RuleEndogenyCore(
            max_nodes=self.config.get("max_nodes", 10000),
            max_relations=self.config.get("max_relations", 50000),
            compression_threshold=self.config.get("compression_threshold", 0.01),
            tick_interval=self.config.get("tick_interval", 0.5),
            autonomous=self.config.get("autonomous", True),
        )

        # ── Event Bus ───────────────────────────────
        self.event_bus = EventBus("RuleEndogeny_v2")

        # ── Auxiliary modules ──────────────────────
        self.dl_tracker = DescriptionLengthTracker(
            data_dir=str(self.data_dir),
            window_size=self.config.get("dl_window", 100),
        )
        self.complexity_tracker = ComplexityTracker(
            window_size=self.config.get("complexity_window", 20),
        )
        self.memory = MemoryStore(
            wb_capacity=self.config.get("memory_wb_capacity", 50),
        )
        self.system_sensor = SystemSensor()
        self.log_scanner = LogScanner()

        # ── Runtime state ───────────────────────────
        self._running = False
        self._main_thread: Optional[threading.Thread] = None
        self._start_time = time.time()
        self._items_processed = 0
        self._items_accepted = 0
        self._items_rejected = 0
        self._audit_log: List[dict] = []

        # ── Wire event bus ──────────────────────────
        self._wire_event_handlers()

    def _default_config(self) -> dict:
        return {
            "max_nodes": 10000,
            "max_relations": 50000,
            "compression_threshold": 0.01,
            "tick_interval": 0.5,
            "autonomous": True,
            "dl_window": 100,
            "complexity_window": 20,
            "memory_wb_capacity": 50,
        }

    def _wire_event_handlers(self):
        self.event_bus.subscribe("data.ingest", self._on_data_ingest)
        self.event_bus.subscribe("data.accepted", self._on_data_accepted)
        self.event_bus.subscribe("data.rejected", self._on_data_rejected)
        self.event_bus.subscribe("compression.rule_emerged", self._on_rule_emerged)
        self.event_bus.subscribe("system.tick", self._on_system_tick)

    # ── Public API (compatible with v1 lab GUI) ───

    def start(self):
        """Start the orchestrator and autonomous core loop."""
        if self._running:
            return
        self._running = True
        self.core.start()

        self._main_thread = threading.Thread(
            target=self._main_loop,
            daemon=True,
            name="rule-endogeny-orchestrator",
        )
        self._main_thread.start()

    def stop(self):
        """Stop the orchestrator."""
        self._running = False
        self.core.stop()
        if self._main_thread:
            self._main_thread.join(timeout=5)

    def ingest(self, data_item: dict) -> dict:
        """
        Ingest a data item. In v2, this is perturbation — text activates
        symbol nodes, doesn't directly create rules.
        """
        self._items_processed += 1
        self.event_bus.emit("data.ingest", data_item, source="orchestrator")

        result = self.core.feed(data_item)

        if result.get("status") == "perturbed":
            self._items_accepted += 1
            self.event_bus.emit("data.accepted", {
                "item": data_item,
                "tick_result": result.get("tick"),
            }, source="core")
            return {"status": "accepted", "perturbation": "applied",
                    "tick": result.get("tick")}
        else:
            self._items_rejected += 1
            self.event_bus.emit("data.rejected", {
                "item": data_item,
            }, source="core")
            return {"status": "rejected", "reason": result.get("reason", "no_content")}

    def tick(self) -> dict:
        """Manual single tick — for demo / interactive mode."""
        return self.core.tick()

    # ── State & stats (compatible with lab GUI) ────

    def get_state(self) -> dict:
        """Get current state for lab GUI rendering."""
        st = self.core.get_state()
        return {
            "tick": st.tick,
            "l_total": st.l_total,
            "l_structure": st.l_structure,
            "l_entropy": st.l_entropy,
            "node_count": st.node_count,
            "relation_count": st.relation_count,
            "rule_count": st.rule_count,
            "total_compression": st.total_compression,
            "operator_weights": st.operator_weights,
            "recent_rules": st.recent_rules,
            "surprise_regions": st.surprise_regions,
            "top_surprise": st.top_surprise,
            "meta_rules": st.meta_rules,
            "items_processed": self._items_processed,
            "items_accepted": self._items_accepted,
            "items_rejected": self._items_rejected,
            "uptime": time.time() - self._start_time,
        }

    def get_rules(self, limit: int = 50, min_confidence: float = 0.0) -> List[dict]:
        """Get endogenous rules (for rule browser)."""
        return self.core.get_rules(limit=limit, min_confidence=min_confidence)

    def get_history(self) -> List[dict]:
        """Get L_total history for plotting (for dashboard)."""
        return self.core.get_history()

    def get_rules_as_list(self) -> List[dict]:
        """Get rules as list of dicts (compatible with old API)."""
        return self.get_rules(limit=100)

    def stats(self) -> dict:
        """Comprehensive stats."""
        return {
            **self.core.stats(),
            "items_processed": self._items_processed,
            "items_accepted": self._items_accepted,
            "items_rejected": self._items_rejected,
            "audit_log_size": len(self._audit_log),
        }

    # ── Audit log ──────────────────────────────────

    @property
    def audit_log(self) -> List[dict]:
        return self._audit_log[-100:]

    @property
    def items_processed(self) -> int:
        return self._items_processed

    @property
    def items_accepted(self) -> int:
        return self._items_accepted

    # ── Internal loop ──────────────────────────────

    def _main_loop(self):
        """Orchestrator main loop — monitors core, emits events, updates trackers."""
        while self._running:
            state = self.core.get_state()

            self.dl_tracker.record(
                l_model=state.l_structure,
                l_data_given_model=state.l_entropy,
                model_version=state.tick,
                data_size=state.node_count,
            )

            rules_for_tracker = [{"type": r["type"], "confidence": r["confidence"]}
                                 for r in state.recent_rules]
            self.complexity_tracker.measure(rules=rules_for_tracker)

            recent = state.recent_rules
            if recent:
                self.event_bus.emit("compression.rule_emerged", recent[0], source="core")

            if recent and recent[0].get("compression_benefit", 0) > 0.5:
                self._audit_log.append({
                    "timestamp": state.timestamp,
                    "event": "significant_compression",
                    "rule": recent[0],
                    "l_total": state.l_total,
                })
                if len(self._audit_log) > 500:
                    self._audit_log = self._audit_log[-500:]

            self.event_bus.emit("system.tick", state, source="orchestrator")
            time.sleep(0.5)

    # ── Event handlers ─────────────────────────────

    def _on_data_ingest(self, event):
        pass

    def _on_data_accepted(self, event):
        self.memory.write({
            "type": "accepted",
            "timestamp": time.time(),
            "data": str(event.data.get("item", {}))[:200],
        })

    def _on_data_rejected(self, event):
        pass

    def _on_rule_emerged(self, event):
        self.memory.write({
            "type": "rule",
            "timestamp": time.time(),
            "data": event.data,
        })

    def _on_system_tick(self, event):
        pass

    def get_model_rules(self) -> List[dict]:
        """Return current rules from the v3 engine for lab display."""
        rules = []
        for rule in self.core.engine.rules.values():
            rules.append({
                "id": rule.id,
                "type": rule.rule_type,
                "description": rule.description,
                "confidence": rule.confidence,
                "compression_benefit": rule.compression_benefit,
                "evidence_count": rule.evidence_count,
                "meta_level": rule.meta_level,
                "symbols_involved": rule.symbols_involved,
            })
        # Sort by compression_benefit descending
        rules.sort(key=lambda r: r["compression_benefit"], reverse=True)
        return rules

    def get_audit_log(self, n: int = 100) -> List[dict]:
        """Return recent audit log entries (v3 operator traces)."""
        if not hasattr(self.core.engine, 'operator_traces'):
            return self._audit_log[-n:] if self._audit_log else []
        traces = self.core.engine.operator_traces
        logs = []
        for i, trace in enumerate(traces[-n:]):
            logs.append({
                "id": i + 1,
                "timestamp": trace.timestamp,
                "action": trace.operator,
                "accepted": trace.accepted,
                "l_before": trace.l_before,
                "l_after": trace.l_after,
                "delta": trace.delta_l,
                "surprise": trace.surprise_region,
                "symbols": trace.symbols,
                "preview": f"{trace.operator} {'✓' if trace.accepted else '✗'} ΔL={trace.delta_l:.4f}"
            })
        return logs
