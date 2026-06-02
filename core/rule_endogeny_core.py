"""
Rule_Endogeny · Rule Endogeny Core
===================================
The top-level core that ties SymbolSpace + SelfReferenceEngine into
a complete rule endogenous system.

This replaces the old CompressionEngine + PatternMiner + KLDivergenceGate
pipeline. The only thing the old orchestrator needs to change is
swapping the compression pipeline with this core.

Architecture:
    External Input (text)
        │
        ▼ (perturbation only — activates symbols, injects entropy)
    ┌─────────────────────┐
    │   Symbol Space       │  ← internal state (weighted directed graph)
    │   nodes + relations  │
    └──────────┬──────────┘
               │
               ▼ (each tick: measure L_total → apply operator → measure → accept/reject)
    ┌─────────────────────┐
    │  Self-Reference      │  ← the core loop
    │  Engine              │
    └──────────┬──────────┘
               │
               ▼
          Endogenous Rules  ← compression artifacts, NOT extracted from input
"""

import time
import math
import threading
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

from .symbol_space import SymbolSpace
from .self_reference_engine import SelfReferenceEngine, EndogenousRule


@dataclass
class CoreState:
    """Snapshot of the core's state for external monitoring."""
    timestamp: float
    tick: int
    l_total: float
    l_structure: float
    l_entropy: float
    node_count: int
    relation_count: int
    rule_count: int
    total_compression: float
    operator_weights: Dict[str, float]
    recent_rules: List[dict]
    surprise_regions: int = 0
    top_surprise: float = 0.0
    meta_rules: dict = field(default_factory=dict)


class RuleEndogenyCore:
    """
    The complete rule endogenous system.

    Usage:
        core = RuleEndogenyCore()
        core.start()

        # External input enters as perturbation:
        core.perturb("some text input")

        # Or just let it run autonomously:
        # (internal tick loop continuously generates rules)

        # Read state:
        state = core.get_state()
    """

    def __init__(self,
                 max_nodes: int = 10000,
                 max_relations: int = 50000,
                 compression_threshold: float = 0.01,
                 tick_interval: float = 1.0,
                 autonomous: bool = True):
        """
        Args:
            max_nodes: Max symbols in internal space
            max_relations: Max relations in internal space
            compression_threshold: Min ΔL to accept a rule
            tick_interval: Seconds between autonomous ticks
            autonomous: Whether to run internal tick loop automatically
        """
        self.space = SymbolSpace(max_nodes=max_nodes, max_relations=max_relations)
        self.engine = SelfReferenceEngine(
            symbol_space=self.space,
            compression_threshold=compression_threshold,
        )

        self.tick_interval = tick_interval
        self.autonomous = autonomous

        # Runtime
        self._running = False
        self._tick_thread: Optional[threading.Thread] = None
        self._start_time = time.time()
        self._perturbations_received = 0
        self._state_buffer: List[CoreState] = []
        self._max_state_buffer = 1000

    # ── Lifecycle ──────────────────────────────────

    def start(self):
        """Start the core loop."""
        if self._running:
            return
        self._running = True
        if self.autonomous:
            self._tick_thread = threading.Thread(
                target=self._tick_loop,
                daemon=True,
                name="rule-endogeny-core",
            )
            self._tick_thread.start()

    def stop(self):
        """Stop the core loop."""
        self._running = False
        if self._tick_thread:
            self._tick_thread.join(timeout=5)

    def _tick_loop(self):
        """Autonomous tick loop — self-seeding when empty, surprise-driven otherwise."""
        stagnant_ticks = 0
        while self._running:
            # Auto-seed: if space is nearly empty, inject entropy to bootstrap
            if self.space.node_count() < 5 and self._perturbations_received == 0:
                self._auto_seed()

            result = self.engine.tick()

            # Track stagnation: no surprise + no accepted rule = stagnant tick
            if (not self.engine.surprise_regions
                    and not result.get("accepted", False)):
                stagnant_ticks += 1
            else:
                stagnant_ticks = 0

            # When system is stuck (≥5 consecutive stagnant ticks),
            # inject controlled entropy to escape local minima
            if (stagnant_ticks >= 5
                    and self.engine.tick_count > 10
                    and self.space.node_count() > 5):
                self._inject_escape_entropy()
                stagnant_ticks = 0  # Reset after injection

            # Record state snapshot periodically
            if self.engine.tick_count % 10 == 0:
                self._record_state()
            time.sleep(self.tick_interval)

    def _auto_seed(self):
        """Inject initial entropy to create a seed structure."""
        seed_symbols = [
            "alpha", "beta", "gamma", "delta", "epsilon",
            "zeta", "eta", "theta", "iota", "kappa",
            "lambda", "mu", "nu", "xi", "omicron",
        ]
        # Create nodes with random activation
        import random
        for sym in seed_symbols:
            self.space.add_node(sym, activation=random.uniform(0.2, 0.8))

        # Create random initial relations
        symbols = list(self.space.nodes.keys())
        for i in range(len(symbols)):
            for j in range(i + 1, len(symbols)):
                if random.random() < 0.25:
                    self.space.relate(
                        symbols[i], symbols[j],
                        weight=random.uniform(0.1, 0.6),
                        relation_type="cooccurrence",
                    )

    def _inject_escape_entropy(self):
        """
        When system is stuck at equilibrium, inject controlled entropy
        by randomly perturbing existing node activations and relations.
        This is NOT external data — it's the system recognizing its own
        stagnation and perturbing itself to explore new configurations.
        """
        import random
        nodes = list(self.space.nodes.keys())
        if not nodes:
            return

        # Randomly boost activation of some nodes
        targets = random.sample(nodes, min(3, len(nodes)))
        for nid in targets:
            if nid in self.space.nodes:
                self.space.nodes[nid].activation = min(
                    1.0, self.space.nodes[nid].activation + random.uniform(0.1, 0.4))

        # Randomly strengthen some relations
        rels = list(self.space.relations.keys())
        if rels:
            targets = random.sample(rels, min(3, len(rels)))
            for key in targets:
                if key in self.space.relations:
                    self.space.relations[key].weight = min(
                        1.0, self.space.relations[key].weight + random.uniform(0.05, 0.2))

    def tick(self) -> dict:
        """Manual single tick."""
        return self.engine.tick()

    # ── Input ──────────────────────────────────────

    def perturb(self, text: str, energy: float = 0.1) -> dict:
        """
        Inject external input as perturbation.
        Text is NOT stored — it only activates symbol nodes.
        """
        self._perturbations_received += 1
        self.engine.perturb(text, energy)

        # After perturbation, run one tick to let the system respond
        tick_result = self.engine.tick()

        return {
            "perturbations": self._perturbations_received,
            "tick": tick_result,
        }

    def feed(self, data_item: dict) -> dict:
        """
        Compatibility method: feed a data item (like old orchestrator.ingest).
        Converts any data_item to text perturbation.
        """
        text = ""
        if isinstance(data_item, dict):
            text = str(data_item.get("content", data_item.get("text", "")))
        else:
            text = str(data_item)
        if not text.strip():
            return {"status": "empty", "reason": "no_content"}
        return {"status": "perturbed", **self.perturb(text)}

    # ── State ──────────────────────────────────────

    def _record_state(self):
        """Record a state snapshot."""
        st = self.get_state()
        self._state_buffer.append(st)
        if len(self._state_buffer) > self._max_state_buffer:
            self._state_buffer = self._state_buffer[-self._max_state_buffer:]

    def get_state(self) -> CoreState:
        """Get current system state."""
        recent_rules = []
        rule_list = sorted(
            self.engine.rules.values(),
            key=lambda r: r.creation_time,
            reverse=True,
        )
        for r in rule_list[:5]:
            recent_rules.append({
                "id": r.id,
                "type": r.rule_type,
                "description": r.description,
                "compression_benefit": r.compression_benefit,
                "confidence": r.confidence,
                "meta_level": r.meta_level,
            })

        return CoreState(
            timestamp=time.time(),
            tick=self.engine.tick_count,
            l_total=self.engine._L_total(),
            l_structure=self.engine._L_structure(),
            l_entropy=self.engine._L_entropy(),
            node_count=self.space.node_count(),
            relation_count=self.space.relation_count(),
            rule_count=len(self.engine.rules),
            total_compression=self.engine.total_compression,
            operator_weights=dict(self.engine.operator_weights),
            recent_rules=recent_rules,
            surprise_regions=len(self.engine.surprise_regions),
            top_surprise=(
                self.engine.surprise_regions[0].surprise_score
                if self.engine.surprise_regions else 0.0
            ),
            meta_rules={
                topo: dict(ops)
                for topo, ops in self.engine.meta_rules.items()
            },
        )

    def get_rules(self, limit: int = 50, min_confidence: float = 0.0) -> List[dict]:
        """Get endogenous rules."""
        rules = sorted(
            self.engine.rules.values(),
            key=lambda r: r.compression_benefit,
            reverse=True,
        )
        result = []
        for r in rules:
            if r.confidence >= min_confidence:
                result.append({
                    "id": r.id,
                    "type": r.rule_type,
                    "description": r.description,
                    "symbols": r.symbols_involved,
                    "compression_benefit": r.compression_benefit,
                    "confidence": r.confidence,
                    "evidence_count": r.evidence_count,
                    "meta_level": r.meta_level,
                })
            if len(result) >= limit:
                break
        return result

    def get_history(self) -> List[dict]:
        """Get L_total history for plotting."""
        return [
            {"tick": i + 1, "l_total": l, "timestamp": self._start_time + i * self.tick_interval}
            for i, l in enumerate(self.engine.l_total_history)
        ]

    def get_operator_traces(self, limit: int = 50) -> List[dict]:
        """Get recent operator traces."""
        traces = self.engine.operator_traces[-limit:]
        return [
            {
                "tick": getattr(t, "tick", 0),
                "operator": t.operator,
                "symbols": t.symbols,
                "l_before": t.l_before,
                "l_after": t.l_after,
                "delta_l": t.delta_l,
                "accepted": t.accepted,
                "timestamp": t.timestamp,
            }
            for t in traces
        ]

    # ── Stats ──────────────────────────────────────

    def stats(self) -> dict:
        """Comprehensive system statistics."""
        engine_stats = self.engine.stats()
        return {
            **engine_stats,
            "perturbations_received": self._perturbations_received,
            "uptime": time.time() - self._start_time,
            "autonomous": self.autonomous,
            "tick_interval": self.tick_interval,
        }

    def summary(self) -> str:
        """Human-readable summary."""
        s = self.stats()
        return (
            f"Rule Endogeny Core | tick={s['tick']} | "
            f"nodes={s['nodes']} | relations={s['relations']} | "
            f"rules={s['rules']} | L_total={s['l_total_current']:.1f} | "
            f"compression={s['total_compression']:.1f}"
        )
