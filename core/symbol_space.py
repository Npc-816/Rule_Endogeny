"""
Rule_Endogeny · Internal Symbol Space
=========================================
The system's own internal state representation — a weighted directed graph
where nodes are atomic symbols and edges are relations.

This is the substrate upon which all endogenous operations occur.
External inputs are perturbations that inject disorder into local regions;
rules emerge from internal compression of this graph.

Principle:
    The system knows nothing about the external world.
    It only operates on its own graph, seeking to minimize
    its total description length.

    L_total(S) = L_structure(S) + L_entropy(S)

    Where:
    - L_structure(S): description cost of the graph topology
    - L_entropy(S): information-theoretic entropy of the graph state

Graph structure:
    nodes: {id: str, activation: float, entropy: float, history: [...]}
    edges: {source_id, target_id, weight: float, relation_type: str}
"""

import time
import math
import random
import hashlib
from typing import Any, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class Symbol:
    """Atomic unit of internal state."""
    id: str
    activation: float = 0.5       # current activation level [0, 1]
    entropy: float = 0.0          # local entropy (disorder)
    creation_time: float = field(default_factory=time.time)
    last_perturbed: float = field(default_factory=time.time)
    decay_rate: float = 0.001     # activation decay per tick
    meta_level: int = 0           # 0=base symbol, 1=meta (rule about rules), 2=meta-meta


@dataclass
class Relation:
    """Weighted directed edge between symbols."""
    source_id: str
    target_id: str
    weight: float = 1.0           # connection strength
    relation_type: str = "co-occurrence"  # co-occurrence | implication | abstraction | compression
    creation_time: float = field(default_factory=time.time)
    evidence_count: int = 1
    decay_rate: float = 0.0005


class SymbolSpace:
    """
    Internal symbol graph — the system's entire world.
    All cognition is graph transformation.
    """

    def __init__(self, max_nodes: int = 10000, max_relations: int = 50000):
        self.nodes: Dict[str, Symbol] = {}
        self.relations: Dict[Tuple[str, str], Relation] = {}
        self.max_nodes = max_nodes
        self.max_relations = max_relations

        # Cache
        self._adjacency_out: Dict[str, List[str]] = defaultdict(list)
        self._adjacency_in: Dict[str, List[str]] = defaultdict(list)

        # Statistics
        self.total_operations = 0
        self.total_compressions = 0
        self.creation_time = time.time()

    # ── Core operations ────────────────────────────

    def add_node(self, symbol_id: str, activation: float = 0.5, meta_level: int = 0) -> Symbol:
        """Add or retrieve a symbol node."""
        if symbol_id in self.nodes:
            return self.nodes[symbol_id]
        if len(self.nodes) >= self.max_nodes:
            self._prune_least_active()
        node = Symbol(id=symbol_id, activation=activation, meta_level=meta_level)
        self.nodes[symbol_id] = node
        self._adjacency_out[symbol_id] = []
        self._adjacency_in[symbol_id] = []
        return node

    def relate(self, source: str, target: str, weight: float = 1.0,
               relation_type: str = "co-occurrence") -> Optional[Relation]:
        """Create or strengthen a relation between two symbols."""
        if source == target:
            return None
        key = (source, target)

        # Ensure nodes exist
        if source not in self.nodes:
            self.add_node(source)
        if target not in self.nodes:
            self.add_node(target)

        if key in self.relations:
            rel = self.relations[key]
            rel.weight = min(10.0, rel.weight + weight)
            rel.evidence_count += 1
            return rel

        if len(self.relations) >= self.max_relations:
            self._prune_weakest_relations(100)

        rel = Relation(
            source_id=source, target_id=target,
            weight=weight, relation_type=relation_type
        )
        self.relations[key] = rel
        self._adjacency_out[source].append(target)
        self._adjacency_in[target].append(source)
        return rel

    def get_activation(self, node_id: str) -> float:
        """Get current activation level."""
        node = self.nodes.get(node_id)
        return node.activation if node else 0.0

    def set_activation(self, node_id: str, value: float):
        """Set activation, clamped to [0, 1]."""
        if node_id in self.nodes:
            self.nodes[node_id].activation = max(0.0, min(1.0, value))

    def perturb(self, node_id: str, energy: float = 0.1):
        """
        External perturbation — injects disorder.
        This is the only way external input enters the system.
        It raises local entropy and activation, not content.
        """
        if node_id not in self.nodes:
            self.add_node(node_id, activation=0.3)
        node = self.nodes[node_id]
        node.activation = min(1.0, node.activation + energy * 0.3)
        node.entropy = min(1.0, node.entropy + energy * 0.5)
        node.last_perturbed = time.time()

        # Perturbation spreads to neighbors
        for neighbor_id in self._adjacency_out.get(node_id, []):
            if neighbor_id not in self.nodes:
                continue
            relation_key = (node_id, neighbor_id)
            if relation_key not in self.relations:
                continue
            spread = energy * 0.15 * self.relations[relation_key].weight
            neighbor = self.nodes[neighbor_id]
            neighbor.activation = min(1.0, neighbor.activation + spread)
            neighbor.entropy = min(1.0, neighbor.entropy + spread * 0.3)

    # ── Graph structure metrics ────────────────────

    def total_activation(self) -> float:
        """Sum of all node activations."""
        return sum(n.activation for n in self.nodes.values())

    def total_entropy(self) -> float:
        """Sum of local entropies — measure of internal disorder."""
        return sum(n.entropy for n in self.nodes.values())

    def node_count(self) -> int:
        return len(self.nodes)

    def relation_count(self) -> int:
        return len(self.relations)

    def average_clustering(self) -> float:
        """Average local clustering coefficient."""
        if len(self.nodes) < 3:
            return 0.0
        total = 0.0
        for node_id in self.nodes:
            neighbors = set(self._adjacency_out.get(node_id, []))
            if len(neighbors) < 2:
                continue
            edges = 0
            for a in neighbors:
                for b in neighbors:
                    if a < b and ((a, b) in self.relations or (b, a) in self.relations):
                        edges += 1
            possible = len(neighbors) * (len(neighbors) - 1) / 2
            if possible > 0:
                total += edges / possible
        return total / len(self.nodes) if self.nodes else 0.0

    def modularity(self) -> float:
        """Approximate network modularity (Q)."""
        if not self.relations:
            return 0.0
        total_weight = sum(r.weight for r in self.relations.values())
        if total_weight == 0:
            return 0.0

        # Simple stub: use clustering as proxy for modularity
        return self.average_clustering() * 0.8

    # ── Symbol generation ──────────────────────────

    def generate_symbol_id(self, seed: str) -> str:
        """Deterministic symbol ID from a seed string."""
        h = hashlib.sha256(seed.encode()).hexdigest()[:12]
        return f"s_{h}"

    def tokenize_and_perturb(self, text: str, energy: float = 0.05):
        """
        Convert external text into perturbation on internal symbols.
        Text is NOT stored — it only activates relevant symbol nodes.
        """
        # Chinese-aware tokenization
        tokens = set()
        
        # Check if text contains Chinese characters
        has_chinese = any('\u4e00' <= ch <= '\u9fff' for ch in text)
        
        if has_chinese:
            # For Chinese text, use character-level tokenization
            for ch in text:
                if '\u4e00' <= ch <= '\u9fff':
                    tokens.add(ch)
            # Also add common 2-char phrases
            for i in range(len(text) - 1):
                if '\u4e00' <= text[i] <= '\u9fff' and '\u4e00' <= text[i+1] <= '\u9fff':
                    tokens.add(text[i:i+2])
        else:
            # Non-Chinese text - split by whitespace
            for word in text.lower().split():
                if len(word) >= 2:
                    tokens.add(word)
            for ch in text:
                if ch.isalpha():
                    tokens.add(ch)

        for token in tokens:
            sym_id = self.generate_symbol_id(token)
            self.perturb(sym_id, energy)

            # Relate tokens that appear together
            for other in tokens:
                if token < other:
                    sid_a = self.generate_symbol_id(token)
                    sid_b = self.generate_symbol_id(other)
                    self.relate(sid_a, sid_b, weight=energy * 0.8)

    # ── Decay and maintenance ──────────────────────

    def decay(self, dt: float = 1.0):
        """Apply decay to all nodes and relations."""
        for node in self.nodes.values():
            node.activation = max(0.01, node.activation - node.decay_rate * dt)
            node.entropy *= 0.995  # Slow entropy dissipation

        to_remove = []
        for key, rel in self.relations.items():
            rel.weight = max(0.01, rel.weight - rel.decay_rate * dt)
            if rel.weight < 0.05:
                to_remove.append(key)

        for key in to_remove:
            self._remove_relation(key)

    def _prune_least_active(self, count: int = 50):
        """Remove least active nodes to stay under capacity."""
        sorted_nodes = sorted(self.nodes.items(), key=lambda x: x[1].activation)
        for node_id, _ in sorted_nodes[:count]:
            if node_id in self.nodes:
                # Remove relations first
                out_rels = list(self._adjacency_out.get(node_id, []))
                in_rels = list(self._adjacency_in.get(node_id, []))
                for target in out_rels:
                    self._remove_relation((node_id, target))
                for source in in_rels:
                    self._remove_relation((source, node_id))
                del self.nodes[node_id]
                self._adjacency_out.pop(node_id, None)
                self._adjacency_in.pop(node_id, None)

    def _prune_weakest_relations(self, count: int = 100):
        """Remove weakest relations."""
        sorted_rels = sorted(self.relations.items(), key=lambda x: x[1].weight)
        for key, _ in sorted_rels[:count]:
            self._remove_relation(key)

    def _remove_relation(self, key: Tuple[str, str]):
        if key in self.relations:
            src, tgt = key
            del self.relations[key]
            if src in self._adjacency_out and tgt in self._adjacency_out[src]:
                self._adjacency_out[src].remove(tgt)
            if tgt in self._adjacency_in and src in self._adjacency_in[tgt]:
                self._adjacency_in[tgt].remove(src)

    # ── Snapshot / stats ───────────────────────────

    def stats(self) -> dict:
        return {
            "nodes": len(self.nodes),
            "relations": len(self.relations),
            "total_activation": self.total_activation(),
            "total_entropy": self.total_entropy(),
            "avg_clustering": self.average_clustering(),
            "modularity": self.modularity(),
            "total_operations": self.total_operations,
            "total_compressions": self.total_compressions,
        }

    def to_dict(self) -> dict:
        """Serializable summary."""
        return {
            "nodes": {nid: {"activation": n.activation, "entropy": n.entropy,
                            "meta_level": n.meta_level}
                      for nid, n in self.nodes.items()},
            "relations": [{"source": r.source_id, "target": r.target_id,
                           "weight": r.weight, "type": r.relation_type}
                          for r in self.relations.values()],
            "stats": self.stats(),
        }
