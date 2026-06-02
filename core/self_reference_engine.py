"""
Rule_Endogeny · Self-Reference Engine v3
=========================================
A truly endogenous system: perturbation is not external input but the system's
own structural incompleteness — the gap between actual description length and
the minimum possible given existing rules.

Core loop (each tick):
    1. Measure surprise across all subgraphs
    2. Attention: focus on highest-surprise region
    3. Select operator best suited to that region's topology
    4. Apply operator → measure ΔL → accept iff compression achieved
    5. Update operator weights and meta-rules
    6. Decay

No external perturbation needed. The system feeds on its own incompleteness.
"""

import time
import math
import random
import hashlib
from typing import Any, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from collections import defaultdict

from .symbol_space import SymbolSpace, Symbol, Relation


@dataclass
class EndogenousRule:
    id: str
    rule_type: str
    description: str
    symbols_involved: List[str]
    compression_benefit: float
    confidence: float
    creation_time: float
    evidence_count: int = 1
    last_applied: float = field(default_factory=time.time)
    meta_level: int = 0


@dataclass
class OperatorTrace:
    operator: str
    symbols: List[str]
    l_before: float
    l_after: float
    delta_l: float
    accepted: bool
    timestamp: float
    surprise_region: float = 0.0


@dataclass
class SurpriseRegion:
    """A subgraph with structural tension — actual complexity exceeds minimum."""
    node_ids: Set[str]
    surprise_score: float          # actual_L / min_possible_L
    actual_complexity: float
    min_possible_complexity: float
    dominant_topology: str         # 'clique', 'star', 'chain', 'sparse', 'dense_random'
    compression_potential: float   # estimated ΔL if compressed


class SelfReferenceEngine:

    def __init__(self, symbol_space: SymbolSpace,
                 compression_threshold: float = 0.01):
        self.space = symbol_space
        self.compression_threshold = compression_threshold

        self.rules: Dict[str, EndogenousRule] = {}
        self.rule_counter = 0
        self.operator_traces: List[OperatorTrace] = []
        self.l_total_history: List[float] = []
        self._max_trace_history = 200
        self._max_l_history = 500
        self._max_rules = 100

        # Operator weights — now topology-conditioned
        self.operator_weights = {
            "induce": 0.30,
            "compose": 0.25,
            "dissolve": 0.25,
            "resolve": 0.20,
        }
        self.operator_no_candidate_streak: Dict[str, int] = defaultdict(int)
        self._consecutive_failures = 0
        self._last_failed_op: Optional[str] = None

        # UCB tracking: per-operator attempt & success counts
        self.operator_attempts: Dict[str, int] = defaultdict(int)
        self.operator_successes: Dict[str, int] = defaultdict(int)
        self.ucb_c: float = 1.5  # exploration constant

        # Multi-level escape & re-exploration
        self.escape_level: int = 0
        self.exploration_override_ticks: int = 0  # remaining forced exploration ticks
        self._stagnation_since_last_success: int = 0
        self._stagnation_threshold: int = 3  # consecutive failures before escape

        # Rule diversity tracking
        self._rule_type_distribution: Dict[str, int] = defaultdict(int)
        self._diversity_decay_factor: float = 0.95

        # Surprise tracking
        self.surprise_regions: List[SurpriseRegion] = []
        self._surprise_accumulator: Dict[str, float] = defaultdict(float)
        # Maps node_id → accumulated surprise (for regions that resist compression)

        # Meta-rules: topology → best operator mapping
        self.meta_rules: Dict[str, Dict[str, float]] = defaultdict(
            lambda: defaultdict(float))
        # meta_rules[topology][operator] = success_count
        self._bootstrap_meta_rules()

        self.tick_count = 0
        self.total_compression = 0.0
        self._start_time = time.time()

    # ── Description length ─────────────────────────

    def _bootstrap_meta_rules(self):
        """Initialize meta-rules with topology heuristics as soft priors.
        
        These are intentionally weak (count=1) so real experience can override them.
        Without bootstrap, meta-rules start empty and operator selection degenerates
        to random after entering exploitation phase.
        """
        heuristics = {
            "clique": {"induce": 1, "compose": 1},
            "star": {"induce": 1, "resolve": 1},
            "chain": {"compose": 1, "induce": 1},
            "dense_random": {"induce": 1, "compose": 1, "dissolve": 1},
            "sparse": {"dissolve": 1, "resolve": 1},
            "hub": {"compose": 1, "resolve": 1},
            "tree": {"induce": 1, "compose": 1},
            "lattice": {"induce": 1, "compose": 1},
            "random": {"induce": 1, "dissolve": 1},
            "small_world": {"induce": 1, "compose": 1},
            "scale_free": {"induce": 1, "compose": 1},
        }
        for topo, ops in heuristics.items():
            for op in ops:
                self.meta_rules[topo][op] = 1.0  # float for EMA compatibility

    def _L_structure(self) -> float:
        n = len(self.space.nodes)
        if n == 0:
            return 0.0

        # Node cost weighted by activation — dead nodes cost almost nothing
        node_cost = 0.0
        for node in self.space.nodes.values():
            # Base cost 1.0, scaled by activation so suppressed nodes are cheap
            node_cost += 1.0 + node.activation * (0.5 + node.meta_level * 0.5)

        # Edge cost: weighted by source node activation and edge weight
        r = len(self.space.relations)
        rel_cost = 0.0
        if r > 0:
            for (src_id, _), rel in self.space.relations.items():
                src_node = self.space.nodes.get(src_id)
                src_act = src_node.activation if src_node else 0.5
                rel_cost += rel.weight * (0.3 + src_act * 0.7)
            
            # Rules reduce effective edge cost
            rule_discount = min(0.5, len(self.rules) * 0.02)
            rel_cost *= (1.0 - rule_discount)

        return node_cost + rel_cost

    def _L_entropy(self) -> float:
        acts = [n.activation for n in self.space.nodes.values()]
        if not acts:
            return 0.0
        total = sum(acts)
        if total < 1e-10:
            return 0.0
        entropy = 0.0
        for a in acts:
            if a > 0:
                p = a / total
                entropy -= p * math.log2(p + 1e-12)
        return entropy * len(acts)

    def _L_total(self) -> float:
        return self._L_structure() + 0.5 * self._L_entropy()

    # ── Surprise: the fuel of endogenous compression ──

    def _measure_surprise(self) -> List[SurpriseRegion]:
        """
        Scan the symbol space for regions where actual structural complexity
        exceeds the minimum possible given existing abstractions.

        Surprise = actual_description_length(region) / min_description_length(region)

        A region with surprise > 1.0 has structural tension — it costs more
        to describe than necessary. This tension is the driving force for
        operator application.
        """
        regions = []
        nodes = list(self.space.nodes.keys())
        n = len(nodes)
        if n < 3:
            return regions

        # Build adjacency for fast lookup
        adj = {nid: set(self.space._adjacency_out.get(nid, []))
               for nid in nodes}

        # Sample subgraphs by picking seed nodes and expanding
        seeds = random.sample(nodes, min(n, max(3, n // 3)))

        for seed in seeds:
            # Expand to 1-hop neighborhood
            region_nodes = {seed}
            region_nodes.update(adj.get(seed, set()))
            # Add 2-hop for richer structure
            for nbr in list(region_nodes):
                region_nodes.update(adj.get(nbr, set()))
            region_nodes = {nid for nid in region_nodes if nid in self.space.nodes}

            if len(region_nodes) < 3:
                continue

            # Compute actual complexity of this region
            actual = self._region_complexity(region_nodes)

            # Compute minimum possible complexity
            # (what it would cost if perfectly compressed by existing rules)
            minimum = self._region_min_complexity(region_nodes)

            if minimum < 1e-10:
                continue

            surprise = actual / minimum

            # Classify topology
            topology = self._classify_topology(region_nodes, adj)

            # Estimate compression potential
            potential = max(0.0, actual - minimum)

            if surprise > 1.05 and potential > 0.01:
                regions.append(SurpriseRegion(
                    node_ids=region_nodes,
                    surprise_score=surprise,
                    actual_complexity=actual,
                    min_possible_complexity=minimum,
                    dominant_topology=topology,
                    compression_potential=potential,
                ))

        # Sort by compression potential descending
        regions.sort(key=lambda r: r.compression_potential, reverse=True)
        return regions

    def _region_complexity(self, node_ids: Set[str]) -> float:
        """Actual description length of a subgraph."""
        cost = 0.0
        for nid in node_ids:
            node = self.space.nodes.get(nid)
            if node:
                cost += 1.0 + node.activation
                # Count edges within region
                for nbr in self.space._adjacency_out.get(nid, []):
                    if nbr in node_ids:
                        rel = self.space.relations.get((nid, nbr))
                        if rel:
                            cost += 1.0 + rel.weight * 0.5
        return cost

    def _region_min_complexity(self, node_ids: Set[str]) -> float:
        """
        Minimum possible complexity if existing abstractions fully explain
        this region. Abstractions (meta_level > 0 nodes) reduce the cost
        of their children.
        """
        # Find abstractions that cover nodes in this region
        covered: Set[str] = set()
        abstraction_discount = 0.0

        for nid, node in self.space.nodes.items():
            if node.meta_level > 0:
                # Check if this abstraction covers region nodes
                children = set(self.space._adjacency_out.get(nid, []))
                overlap = children & node_ids
                if len(overlap) >= 2:
                    covered.update(overlap)
                    abstraction_discount += len(overlap) * 0.5

        # Uncovered nodes cost full price
        uncovered = node_ids - covered
        base_cost = sum(
            1.0 + self.space.nodes[nid].activation
            for nid in uncovered
            if nid in self.space.nodes
        )

        # Covered nodes cost reduced price
        covered_cost = sum(
            0.3 + self.space.nodes[nid].activation * 0.3
            for nid in covered
            if nid in self.space.nodes
        )

        # Edge cost: edges between covered nodes are "free" (explained by abstraction)
        edge_cost = 0.0
        for nid in node_ids:
            for nbr in self.space._adjacency_out.get(nid, []):
                if nbr in node_ids:
                    if nid in covered and nbr in covered:
                        continue  # Free — explained by abstraction
                    rel = self.space.relations.get((nid, nbr))
                    if rel:
                        edge_cost += 1.0 + rel.weight * 0.5

        return base_cost + covered_cost + edge_cost

    def _classify_topology(self, node_ids: Set[str],
                           adj: Dict[str, Set[str]]) -> str:
        """Classify the dominant topology of a subgraph."""
        n = len(node_ids)
        if n < 2:
            return "sparse"

        # Count internal edges
        internal_edges = 0
        degrees = []
        for nid in node_ids:
            deg = len(adj.get(nid, set()) & node_ids)
            degrees.append(deg)
            internal_edges += deg
        internal_edges //= 2  # undirected count

        max_possible = n * (n - 1) // 2
        density = internal_edges / max_possible if max_possible > 0 else 0

        avg_deg = sum(degrees) / n if n > 0 else 0
        max_deg = max(degrees) if degrees else 0

        # Clique: very high density
        if density > 0.7:
            return "clique"

        # Star: one node connects to almost all others
        if max_deg > n * 0.7 and avg_deg < n * 0.3:
            return "star"

        # Chain: low density, low max degree, roughly linear
        if density < 0.3 and max_deg <= 3:
            return "chain"

        # Dense random: medium-high density but not clique
        if density > 0.4:
            return "dense_random"

        return "sparse"

    # ── Attention: focus on highest-surprise region ──

    def _attention_focus(self) -> Optional[SurpriseRegion]:
        """
        Select the region with highest compression potential,
        weighted by accumulated surprise (regions that resisted
        compression get bonus attention).
        """
        regions = self._measure_surprise()
        self.surprise_regions = regions

        if not regions:
            return None

        # Boost regions with accumulated surprise
        for region in regions:
            acc = sum(
                self._surprise_accumulator.get(nid, 0.0)
                for nid in region.node_ids
            ) / max(1, len(region.node_ids))
            region.surprise_score *= (1.0 + acc * 0.5)

        # Re-sort after boost
        regions.sort(key=lambda r: r.compression_potential, reverse=True)
        return regions[0] if regions else None

    # ── Topology-conditioned operator selection (UCB) ──

    def _select_operator_for_region(self,
                                     region: SurpriseRegion) -> str:
        """
        Select operator using UCB (Upper Confidence Bound) to balance 
        exploitation of known-good operators with exploration of under-tested ones.
        """
        topology = region.dominant_topology
        meta = self.meta_rules.get(topology, {})
        ops = list(self.operator_weights.keys())
        total_attempts = sum(self.operator_attempts.values())

        if total_attempts == 0:
            return random.choice(ops)

        # 10% pure random exploration
        if random.random() < 0.10:
            return random.choice(ops)

        scores = {}
        for op in ops:
            attempts = self.operator_attempts[op]
            successes = self.operator_successes[op]
            if attempts == 0:
                scores[op] = float('inf')  # prioritize untested
            else:
                success_rate = successes / attempts
                exploration_bonus = self.ucb_c * math.sqrt(
                    math.log(total_attempts + 1) / attempts
                )
                # Blend with topology-specific meta-rule score
                meta_score = meta.get(op, 0) / max(1.0, sum(meta.values()))
                scores[op] = success_rate * 0.5 + meta_score * 0.2 + exploration_bonus * 0.3

        return max(scores, key=scores.get)

    # ── Jaccard helper ─────────────────────────────

    @staticmethod
    def _jaccard(a: Set[str], b: Set[str]) -> float:
        if not a and not b:
            return 1.0
        if not a or not b:
            return 0.0
        return len(a & b) / len(a | b)

    # ── Operator: INDUCE (similarity-based) ────────

    def _induce(self, focus_nodes: Optional[Set[str]] = None) -> Optional[EndogenousRule]:
        if len(self.space.nodes) < 3 or len(self.space.relations) < 2:
            return None

        # Build neighbor sets for base-level nodes only
        node_sets: Dict[str, Set[str]] = {}
        for nid, node in self.space.nodes.items():
            if node.meta_level > 0:
                continue
            # If focus is specified, only consider nodes in focus region
            if focus_nodes and nid not in focus_nodes:
                continue
            nbrs = set(self.space._adjacency_out.get(nid, [])[:15])
            if len(nbrs) >= 1:
                node_sets[nid] = nbrs

        if len(node_sets) < 2:
            return None

        # Find the best pair by Jaccard similarity (relaxed threshold)
        best_pair = None
        best_sim = 0.0
        nids = list(node_sets.keys())
        n = len(nids)
        for i in range(n):
            for j in range(i + 1, n):
                sim = self._jaccard(node_sets[nids[i]], node_sets[nids[j]])
                if sim > best_sim and sim >= 0.10:
                    best_sim = sim
                    best_pair = (nids[i], nids[j])

        if best_pair is None:
            return None

        # Cluster around the anchor pair
        a, b = best_pair
        group = [a, b]
        anchor_set = node_sets[a] | node_sets[b]
        for nid in nids:
            if nid in group:
                continue
            if self._jaccard(node_sets[nid], anchor_set) >= 0.50:
                group.append(nid)
                anchor_set |= node_sets[nid]

        group_ids = sorted(group)
        abst_id = f"abs_{hashlib.md5(''.join(group_ids).encode()).hexdigest()[:10]}"
        if abst_id in self.space.nodes:
            return None

        self.space.add_node(abst_id, activation=0.5, meta_level=1)

        # Wire abstraction to union of external neighbors
        union_nbrs: Set[str] = set()
        for nid in group_ids:
            for nbr in self.space._adjacency_out.get(nid, []):
                if nbr not in group_ids:
                    union_nbrs.add(nbr)
        for nbr in union_nbrs:
            self.space.relate(abst_id, nbr, weight=0.5,
                              relation_type="abstraction")

        # Redirect edges: remove external edges from group members,
        # relying on the abstraction node to carry those connections.
        for nid in group_ids:
            self.space.nodes[nid].activation *= 0.01
            self.space.nodes[nid].entropy = 0.95
            # Remove external edges from group members
            ext_nbrs = [nbr for nbr in self.space._adjacency_out.get(nid, [])
                        if nbr not in group_ids]
            for nbr in ext_nbrs:
                self.space.relations.pop((nid, nbr), None)
                if nbr in self.space._adjacency_in:
                    in_list = self.space._adjacency_in[nbr]
                    if isinstance(in_list, list) and nid in in_list:
                        in_list.remove(nid)
            self.space._adjacency_out[nid] = [n for n in self.space._adjacency_out.get(nid, [])
                                               if n in group_ids]

        self.rule_counter += 1
        return EndogenousRule(
            id=f"rule_induce_{self.rule_counter}",
            rule_type="induce",
            description=f"Induced abstraction over {len(group_ids)} symbols "
                        f"(similarity {best_sim:.2f})",
            symbols_involved=[abst_id] + group_ids,
            compression_benefit=0.0,
            confidence=0.5,
            creation_time=time.time(),
            meta_level=1,
        )

    # ── Operator: RESOLVE ──────────────────────────

    def _resolve(self, focus_nodes: Optional[Set[str]] = None) -> Optional[EndogenousRule]:
        # Collect meta-level abstraction candidates
        meta = [(nid, n) for nid, n in self.space.nodes.items()
                if n.meta_level > 0]
        
        # Also collect base-level nodes that are stuck (low activation, high entropy)
        stuck = [(nid, n) for nid, n in self.space.nodes.items()
                 if n.meta_level == 0 and n.activation < 0.15 and n.entropy > 0.7]

        candidates = meta + stuck
        if not candidates:
            return None

        # If focus specified, prefer candidates connected to focus region
        if focus_nodes:
            connected = []
            for nid, node in candidates:
                children = set(self.space._adjacency_out.get(nid, []))
                if children & focus_nodes:
                    connected.append((nid, node))
            if connected:
                candidates = connected

        # Find the weakest candidate (lowest activation)
        target_id, target_node = min(candidates, key=lambda x: x[1].activation)
        if target_node.activation > 0.65:
            return None

        affected = []
        for nid in set(
            self.space._adjacency_out.get(target_id, [])
            + self.space._adjacency_in.get(target_id, [])
        ):
            node = self.space.nodes.get(nid)
            if node and node.meta_level == 0:
                affected.append(nid)
        if not affected:
            affected = [target_id]

        target_node.activation = 0.05
        target_node.entropy = 1.0
        for nid in affected:
            if nid in self.space.nodes:
                cur = self.space.nodes[nid].activation
                self.space.nodes[nid].activation = min(1.0, cur * 2.0)

        self.rule_counter += 1
        return EndogenousRule(
            id=f"rule_resolve_{self.rule_counter}",
            rule_type="resolve",
            description=f"Decomposed {target_id}, restored {len(affected)} symbols",
            symbols_involved=[target_id] + affected,
            compression_benefit=0.0,
            confidence=0.4,
            creation_time=time.time(),
            meta_level=1,
        )

    # ── Operator: COMPOSE ──────────────────────────

    def _compose(self, focus_nodes: Optional[Set[str]] = None) -> Optional[EndogenousRule]:
        best = None
        best_w = 0.0
        for (src, tgt), rel in self.space.relations.items():
            if src >= tgt:
                continue
            # If focus specified, prefer edges within focus region
            if focus_nodes and (src not in focus_nodes or tgt not in focus_nodes):
                continue
            if rel.weight > best_w and rel.weight >= 0.20:
                best_w = rel.weight
                best = (src, tgt)

        if best is None:
            return None

        src, tgt = best
        src_m = self.space.nodes.get(src, Symbol(id=src))
        tgt_m = self.space.nodes.get(tgt, Symbol(id=tgt))
        mlev = max(src_m.meta_level, tgt_m.meta_level) + 1

        comp_id = f"comp_{hashlib.md5((src + tgt).encode()).hexdigest()[:10]}"
        if comp_id in self.space.nodes:
            return None

        self.space.add_node(comp_id, activation=0.6, meta_level=mlev)
        self.space.relate(comp_id, src, weight=best_w * 0.5,
                          relation_type="composition")
        self.space.relate(comp_id, tgt, weight=best_w * 0.5,
                          relation_type="composition")

        # Redirect: suppress members and remove their external edges
        for nid in (src, tgt):
            if nid in self.space.nodes:
                self.space.nodes[nid].activation *= 0.02
                self.space.nodes[nid].entropy = 0.90
                # Remove external edges from composed members
                ext_nbrs = [nbr for nbr in self.space._adjacency_out.get(nid, [])
                            if nbr != src and nbr != tgt]
                for nbr in ext_nbrs:
                    self.space.relations.pop((nid, nbr), None)
                    if nbr in self.space._adjacency_in:
                        # Remove nid from adjacency_in[nbr] list
                        in_list = self.space._adjacency_in[nbr]
                        if isinstance(in_list, list) and nid in in_list:
                            in_list.remove(nid)
                self.space._adjacency_out[nid] = [
                    n for n in self.space._adjacency_out.get(nid, [])
                    if n == src or n == tgt
                ]

        self.rule_counter += 1
        return EndogenousRule(
            id=f"rule_compose_{self.rule_counter}",
            rule_type="compose",
            description=f"Composed {src[:12]}+{tgt[:12]} → L{mlev}",
            symbols_involved=[comp_id, src, tgt],
            compression_benefit=0.0,
            confidence=0.35,
            creation_time=time.time(),
            meta_level=mlev,
        )

    # ── Operator: DISSOLVE ─────────────────────────

    def _dissolve(self, focus_nodes: Optional[Set[str]] = None) -> Optional[EndogenousRule]:
        candidates = []
        for nid, node in self.space.nodes.items():
            if node.meta_level > 0:
                continue
            # If focus specified, prefer nodes in focus region
            if focus_nodes and nid not in focus_nodes:
                continue
            total_deg = (len(self.space._adjacency_out.get(nid, []))
                         + len(self.space._adjacency_in.get(nid, [])))
            score = total_deg + node.activation * 10
            if score < 3 and node.activation < 0.3:
                candidates.append((nid, score))

        if not candidates:
            return None

        target_id, _ = min(candidates, key=lambda x: x[1])
        out_nbrs = list(self.space._adjacency_out.get(target_id, []))
        in_nbrs = list(self.space._adjacency_in.get(target_id, []))
        for nbr in out_nbrs:
            self.space.relations.pop((target_id, nbr), None)
        for nbr in in_nbrs:
            self.space.relations.pop((nbr, target_id), None)
        self.space._adjacency_out.pop(target_id, None)
        self.space._adjacency_in.pop(target_id, None)
        self.space.nodes.pop(target_id, None)

        self.rule_counter += 1
        return EndogenousRule(
            id=f"rule_dissolve_{self.rule_counter}",
            rule_type="dissolve",
            description=f"Dissolved {target_id}",
            symbols_involved=[target_id],
            compression_benefit=0.0,
            confidence=0.85,
            creation_time=time.time(),
            meta_level=0,
        )

    # ── Meta-rule update ───────────────────────────

    def _update_meta_rules(self, topology: str, operator: str, success: bool):
        """Learn which operators work best for which topologies."""
        if success:
            self.meta_rules[topology][operator] += 1
        else:
            # Small penalty for failed attempts
            self.meta_rules[topology][operator] = max(
                0, self.meta_rules[topology][operator] - 0.1)

    def _update_operator_weight(self, operator: str, success: bool,
                                 delta_l: float, had_candidate: bool):
        if not had_candidate:
            self.operator_no_candidate_streak[operator] += 1
            return
        self.operator_no_candidate_streak[operator] = 0
        if success:
            boost = min(0.08, abs(delta_l) * 0.02)
            self.operator_weights[operator] = min(
                0.5, self.operator_weights[operator] + boost)
            total_other = sum(
                self.operator_weights[o] for o in self.operator_weights
                if o != operator)
            if total_other > 0:
                factor = (1.0 - self.operator_weights[operator]) / total_other
                for o in self.operator_weights:
                    if o != operator:
                        self.operator_weights[o] = max(
                            0.05, self.operator_weights[o] * factor)

    # ── Surprise accumulation ──────────────────────

    def _accumulate_surprise(self, region: SurpriseRegion, compressed: bool):
        """
        If a region was NOT compressed, accumulate its surprise.
        Accumulated surprise increases attention weight in future ticks,
        creating a natural gradient toward stubborn regions.
        """
        if compressed:
            # Compression succeeded — dissipate accumulated surprise
            for nid in region.node_ids:
                self._surprise_accumulator[nid] *= 0.3
        else:
            # Compression failed — accumulate
            for nid in region.node_ids:
                self._surprise_accumulator[nid] += region.surprise_score * 0.1
                # Cap to prevent runaway
                self._surprise_accumulator[nid] = min(
                    5.0, self._surprise_accumulator[nid])

    # ── Main tick (v3: surprise-driven) ────────────

    def tick(self) -> dict:
        self.tick_count += 1
        l_before = self._L_total()

        # Decay rule confidences each tick
        for rule in self.rules.values():
            rule.confidence *= 0.995  # ~5% per 100 ticks
            if rule.confidence < 0.05:
                rule.confidence = 0.05

        if self.tick_count <= 1:
            self.l_total_history.append(l_before)
            return {"tick": self.tick_count, "l_before": l_before,
                    "l_after": l_before, "delta": 0.0, "operator": None,
                    "accepted": False, "rule": None, "reason": "init",
                    "surprise": 0.0}

        # ── Phase detection: exploration vs exploitation ──
        # Dynamic: exploration if few rules, diversity collapsed, or forced by escape
        n_rules = len(self.rules)
        diversity = self._measure_rule_diversity() if n_rules >= 8 else 1.0
        diversity_collapsed = n_rules >= 8 and diversity < 0.25

        # Forced exploration override (after multi-level escape recovery)
        if self.exploration_override_ticks > 0:
            in_exploration = True
            self.exploration_override_ticks -= 1
        elif len(self.rules) < 8:
            in_exploration = True
        elif diversity_collapsed:
            # Diversity collapsed while in exploitation → force re-exploration
            in_exploration = True
            for topo in self.meta_rules:
                for op in self.meta_rules[topo]:
                    self.meta_rules[topo][op] = max(0.3, self.meta_rules[topo][op] * 0.5)
        else:
            in_exploration = False

        if in_exploration:
            result = self._exploration_tick(l_before)
        else:
            result = self._exploitation_tick(l_before)

        self.l_total_history.append(result["l_after"])
        if len(self.l_total_history) > self._max_l_history:
            self.l_total_history = self.l_total_history[-self._max_l_history:]
        return result

    def _exploration_tick(self, l_before: float) -> dict:
        """Aggressively try all operators; accept even small compression."""
        operators = [
            ("induce", self._induce_explore),
            ("compose", self._compose_explore),
            ("dissolve", self._dissolve_explore),
            ("resolve", self._resolve),
        ]
        random.shuffle(operators)

        for op_name, op_fn in operators:
            rule = op_fn() if op_name != "dissolve" else op_fn(aggressive=False)
            self.operator_attempts[op_name] += 1
            if rule is None:
                continue
            l_after = self._L_total()
            delta_l = l_after - l_before
            if delta_l < -self.compression_threshold * 0.3:
                self.operator_successes[op_name] += 1
                rule.compression_benefit = -delta_l
                rule.confidence = min(1.0, 0.3 + abs(delta_l) * 10)
                self._add_rule(rule)
                self.total_compression += abs(delta_l)
                self._track_rule_diversity(rule)
                self._update_operator_weight(op_name, True, delta_l, True)
                self.space.decay(dt=1.0)
                self._record_trace(OperatorTrace(
                    operator=op_name, symbols=rule.symbols_involved,
                    l_before=l_before, l_after=l_after,
                    delta_l=delta_l, accepted=True,
                    timestamp=time.time(), surprise_region=0.0))
                return {"tick": self.tick_count, "l_before": l_before,
                        "l_after": l_after, "delta": delta_l,
                        "operator": op_name, "accepted": True,
                        "rule": rule.id,
                        "reason": f"explore={delta_l:.4f}",
                        "surprise": 0.0, "phase": "exploration"}
            self._update_operator_weight(op_name, False, delta_l, True)

        # Last resort: aggressive dissolve
        rule = self._dissolve_explore(aggressive=True)
        if rule:
            self.operator_attempts["dissolve"] += 1
            l_after = self._L_total()
            delta_l = l_after - l_before
            if delta_l < -self.compression_threshold * 0.3:
                self.operator_successes["dissolve"] += 1
                rule.compression_benefit = -delta_l
                rule.confidence = 0.3
                self._add_rule(rule)
                self.total_compression += abs(delta_l)
                self._track_rule_diversity(rule)
                self.space.decay(dt=1.0)
                self._record_trace(OperatorTrace(
                    operator="dissolve", symbols=rule.symbols_involved,
                    l_before=l_before, l_after=l_after,
                    delta_l=delta_l, accepted=True,
                    timestamp=time.time(), surprise_region=0.0))
                return {"tick": self.tick_count, "l_before": l_before,
                        "l_after": l_after, "delta": delta_l,
                        "operator": "dissolve", "accepted": True,
                        "rule": rule.id,
                        "reason": f"explore_aggr={delta_l:.4f}",
                        "surprise": 0.0, "phase": "exploration"}

        self.space.decay(dt=1.0)
        return {"tick": self.tick_count, "l_before": l_before,
                "l_after": l_before, "delta": 0.0,
                "operator": None, "accepted": False,
                "rule": None, "reason": "explore_no_candidate",
                "surprise": 0.0, "phase": "exploration"}

    # ── Exploitation tick ──────────────────────────

    def _exploitation_tick(self, l_before: float) -> dict:
        """Surprise-driven focused compression with UCB operator selection."""
        focus_region = self._attention_focus()

        if focus_region is None:
            # UCB operator selection with forced cycling on repeated failures
            ops = list(self.operator_weights.keys())
            total_attempts = sum(self.operator_attempts.values())

            if total_attempts == 0:
                op_name = random.choice(ops)
            elif self._consecutive_failures >= 3:
                # Force switch: exclude last failed op, pick from remaining via UCB
                candidates = [o for o in ops if o != self._last_failed_op]
                if not candidates:
                    candidates = ops
                # UCB among candidates
                scores = {}
                for op in candidates:
                    att = self.operator_attempts[op] or 1
                    sr = self.operator_successes[op] / max(1, att)
                    bonus = self.ucb_c * math.sqrt(math.log(total_attempts + 1) / att)
                    scores[op] = sr * 0.6 + bonus * 0.4
                op_name = max(scores, key=scores.get)
            else:
                # UCB selection with failure penalty
                scores = {}
                for op in ops:
                    att = self.operator_attempts[op] or 1
                    sr = self.operator_successes[op] / max(1, att)
                    bonus = self.ucb_c * math.sqrt(math.log(total_attempts + 1) / att)
                    base = sr * 0.6 + bonus * 0.4
                    # Penalize recently-failed operator
                    if op == self._last_failed_op:
                        base *= 0.3
                    scores[op] = base
                op_name = max(scores, key=scores.get)

            rule = getattr(self, f"_{op_name}")()
            had_candidate = rule is not None
            self.operator_attempts[op_name] += 1
            l_after = self._L_total()
            delta_l = l_after - l_before
            accepted = False
            reason = "no_candidate"
            if had_candidate and delta_l < -self.compression_threshold:
                accepted = True
                self.operator_successes[op_name] += 1
                rule.compression_benefit = -delta_l
                rule.confidence = min(1.0, 0.3 + abs(delta_l) * 10)
                self._add_rule(rule)
                self.total_compression += abs(delta_l)
                self._track_rule_diversity(rule)
                reason = f"compressed={delta_l:.4f}"
            elif had_candidate:
                reason = f"weak_{delta_l:.4f}"

            # Track consecutive failures & stagnation
            if accepted:
                self._consecutive_failures = 0
                self._last_failed_op = None
                self._stagnation_since_last_success = 0
                self.escape_level = 0
            elif not had_candidate:
                self._consecutive_failures += 1
                self._last_failed_op = op_name
                self._stagnation_since_last_success += 1

            # Multi-level escape + exploration re-entry
            if self._consecutive_failures >= self._stagnation_threshold and not accepted:
                fallback_result = self._exploration_fallback_tick(l_before)
                if fallback_result:
                    # Fallback succeeded → force exploration for a few ticks
                    # to escape the local attractor, then return to normal
                    self.exploration_override_ticks = 3
                    self.escape_level = 0
                    self._consecutive_failures = 0
                    return fallback_result
                else:
                    # Fallback also failed → escalate escape level
                    self.escape_level += 1
                    if self.escape_level >= 2:
                        # Level 2+: force extended exploration
                        self.exploration_override_ticks = 8
                        self.escape_level = 0
                    self._consecutive_failures = 0

            self._update_operator_weight(op_name, accepted, delta_l, had_candidate)
            self.space.decay(dt=1.0)
            self._record_trace(OperatorTrace(
                operator=op_name if had_candidate else (op_name + "_null"),
                symbols=rule.symbols_involved if rule else [],
                l_before=l_before, l_after=l_after,
                delta_l=delta_l, accepted=accepted,
                timestamp=time.time(), surprise_region=0.0))
            return {"tick": self.tick_count, "l_before": l_before,
                    "l_after": l_after, "delta": delta_l,
                    "operator": op_name, "accepted": accepted,
                    "rule": rule.id if rule and accepted else None,
                    "reason": reason, "surprise": 0.0, "phase": "maintenance"}

        op_name = self._select_operator_for_region(focus_region)
        rule = getattr(self, f"_{op_name}")(focus_nodes=focus_region.node_ids)
        had_candidate = rule is not None
        self.operator_attempts[op_name] += 1
        l_after = self._L_total()
        delta_l = l_after - l_before
        accepted = False
        reason = "no_candidate"
        if had_candidate and delta_l < -self.compression_threshold:
            accepted = True
            self.operator_successes[op_name] += 1
            rule.compression_benefit = -delta_l
            rule.confidence = min(1.0, 0.3 + abs(delta_l) * 10)
            self._add_rule(rule)
            self.total_compression += abs(delta_l)
            self._track_rule_diversity(rule)
            reason = f"compressed={delta_l:.4f}"
        elif had_candidate:
            reason = f"weak_{delta_l:.4f}"

        # Track failures and downgrade to exploration operators if stuck
        if accepted:
            self._consecutive_failures = 0
            self._last_failed_op = None
            self._stagnation_since_last_success = 0
            self.escape_level = 0
        elif not had_candidate:
            self._consecutive_failures += 1
            self._last_failed_op = op_name
            self._stagnation_since_last_success += 1

        if self._consecutive_failures >= 4 and not accepted:
            fallback_result = self._exploration_fallback_tick(l_before)
            if fallback_result:
                self.exploration_override_ticks = 3
                self.escape_level = 0
                self._consecutive_failures = 0
                return fallback_result
            else:
                self.escape_level += 1
                if self.escape_level >= 2:
                    self.exploration_override_ticks = 8
                    self.escape_level = 0
                self._consecutive_failures = 0

        self._update_meta_rules(focus_region.dominant_topology, op_name, accepted)
        self._update_operator_weight(op_name, accepted, delta_l, had_candidate)
        self._accumulate_surprise(focus_region, accepted)
        self.space.decay(dt=1.0)

        self._record_trace(OperatorTrace(
            operator=op_name if had_candidate else (op_name + "_null"),
            symbols=rule.symbols_involved if rule else [],
            l_before=l_before, l_after=l_after,
            delta_l=delta_l, accepted=accepted,
            timestamp=time.time(),
            surprise_region=focus_region.surprise_score))

        return {"tick": self.tick_count, "l_before": l_before,
                "l_after": l_after, "delta": delta_l,
                "operator": op_name, "accepted": accepted,
                "rule": rule.id if rule and accepted else None,
                "reason": reason,
                "surprise": focus_region.surprise_score,
                "topology": focus_region.dominant_topology,
                "region_size": len(focus_region.node_ids),
                "phase": "exploitation"}

    # ── Exploration operators (relaxed thresholds) ──

    def _exploration_fallback_tick(self, l_before: float) -> Optional[dict]:
        """Exploration fallback used when exploitation gets stuck (no candidates).
        
        Uses exploration operators with relaxed thresholds to find any
        compression opportunity. Resets the failure counter on success.
        """
        operators = [
            ("induce", self._induce_explore),
            ("compose", self._compose_explore),
            ("dissolve", self._dissolve_explore),
            ("resolve", self._resolve),
        ]
        random.shuffle(operators)

        for op_name, op_fn in operators:
            rule = op_fn() if op_name != "dissolve" else op_fn(aggressive=False)
            self.operator_attempts[op_name] += 1
            if rule is None:
                continue
            l_after = self._L_total()
            delta_l = l_after - l_before
            if delta_l < -self.compression_threshold * 0.3:
                self.operator_successes[op_name] += 1
                rule.compression_benefit = -delta_l
                rule.confidence = min(1.0, 0.3 + abs(delta_l) * 10)
                self._add_rule(rule)
                self.total_compression += abs(delta_l)
                self._track_rule_diversity(rule)
                self._update_operator_weight(op_name, True, delta_l, True)
                self._consecutive_failures = 0
                self.space.decay(dt=1.0)
                self._record_trace(OperatorTrace(
                    operator=op_name, symbols=rule.symbols_involved,
                    l_before=l_before, l_after=l_after,
                    delta_l=delta_l, accepted=True,
                    timestamp=time.time(), surprise_region=0.0))
                return {"tick": self.tick_count, "l_before": l_before,
                        "l_after": l_after, "delta": delta_l,
                        "operator": op_name, "accepted": True,
                        "rule": rule.id,
                        "reason": f"fallback_explore={delta_l:.4f}",
                        "surprise": 0.0, "phase": "exploitation_fallback"}

        # Last resort: aggressive dissolve
        rule = self._dissolve_explore(aggressive=True)
        if rule:
            self.operator_attempts["dissolve"] += 1
            l_after = self._L_total()
            delta_l = l_after - l_before
            if delta_l < -self.compression_threshold * 0.3:
                self.operator_successes["dissolve"] += 1
                rule.compression_benefit = -delta_l
                rule.confidence = 0.3
                self._add_rule(rule)
                self.total_compression += abs(delta_l)
                self._track_rule_diversity(rule)
                self._consecutive_failures = 0
                self.space.decay(dt=1.0)
                self._record_trace(OperatorTrace(
                    operator="dissolve", symbols=rule.symbols_involved,
                    l_before=l_before, l_after=l_after,
                    delta_l=delta_l, accepted=True,
                    timestamp=time.time(), surprise_region=0.0))
                return {"tick": self.tick_count, "l_before": l_before,
                        "l_after": l_after, "delta": delta_l,
                        "operator": "dissolve", "accepted": True,
                        "rule": rule.id,
                        "reason": f"fallback_aggr={delta_l:.4f}",
                        "surprise": 0.0, "phase": "exploitation_fallback"}

        return None  # Signal caller to continue with normal flow

    def _induce_explore(self) -> Optional[EndogenousRule]:
        """Relaxed induce: Jaccard ≥ 0.30, no meta-level filter."""
        if len(self.space.nodes) < 3:
            return None
        node_sets: Dict[str, Set[str]] = {}
        for nid, node in self.space.nodes.items():
            if node.meta_level > 0:
                continue
            nbrs = set(self.space._adjacency_out.get(nid, [])[:10])
            if len(nbrs) >= 1:
                node_sets[nid] = nbrs
        if len(node_sets) < 2:
            return None

        best_pair = None
        best_sim = 0.0
        nids = list(node_sets.keys())
        for i in range(len(nids)):
            for j in range(i + 1, len(nids)):
                sim = self._jaccard(node_sets[nids[i]], node_sets[nids[j]])
                if sim > best_sim and sim >= 0.30:
                    best_sim = sim
                    best_pair = (nids[i], nids[j])

        if best_pair is None:
            return None

        a, b = best_pair
        group = [a, b]
        anchor_set = node_sets[a] | node_sets[b]
        for nid in nids:
            if nid in group:
                continue
            if self._jaccard(node_sets[nid], anchor_set) >= 0.30:
                group.append(nid)
                anchor_set |= node_sets[nid]

        group_ids = sorted(set(group))
        abst_id = f"abs_{hashlib.md5(''.join(group_ids).encode()).hexdigest()[:10]}"
        if abst_id in self.space.nodes:
            return None

        self.space.add_node(abst_id, activation=0.5, meta_level=1)

        union_nbrs: Set[str] = set()
        for nid in group_ids:
            for nbr in self.space._adjacency_out.get(nid, []):
                if nbr not in group_ids:
                    union_nbrs.add(nbr)
        for nbr in union_nbrs:
            self.space.relate(abst_id, nbr, weight=0.5,
                              relation_type="abstraction")

        for nid in group_ids:
            self.space.nodes[nid].activation *= 0.1
            for nbr in self.space._adjacency_out.get(nid, []):
                if nbr not in group_ids:
                    rel = self.space.relations.get((nid, nbr))
                    if rel:
                        rel.weight *= 0.2

        self.rule_counter += 1
        return EndogenousRule(
            id=f"rule_induce_{self.rule_counter}",
            rule_type="induce",
            description=f"Explore: induced abstraction over {len(group_ids)} symbols (sim {best_sim:.2f})",
            symbols_involved=[abst_id] + group_ids,
            compression_benefit=0.0, confidence=0.4,
            creation_time=time.time(), meta_level=1)

    def _compose_explore(self) -> Optional[EndogenousRule]:
        """Relaxed compose: weight ≥ 0.25."""
        best = None
        best_w = 0.0
        for (src, tgt), rel in self.space.relations.items():
            if src >= tgt:
                continue
            if rel.weight > best_w and rel.weight >= 0.25:
                best_w = rel.weight
                best = (src, tgt)
        if best is None:
            return None

        src, tgt = best
        m = self.space.nodes
        mlev = max(
            m.get(src, Symbol(id=src)).meta_level,
            m.get(tgt, Symbol(id=tgt)).meta_level
        ) + 1

        comp_id = f"comp_{hashlib.md5((src + tgt).encode()).hexdigest()[:10]}"
        if comp_id in self.space.nodes:
            return None

        self.space.add_node(comp_id, activation=0.6, meta_level=mlev)
        self.space.relate(comp_id, src, weight=best_w * 0.5,
                          relation_type="composition")
        self.space.relate(comp_id, tgt, weight=best_w * 0.5,
                          relation_type="composition")
        for nid in (src, tgt):
            if nid in self.space.nodes:
                self.space.nodes[nid].activation *= 0.3

        self.rule_counter += 1
        return EndogenousRule(
            id=f"rule_compose_{self.rule_counter}",
            rule_type="compose",
            description=f"Explore: composed {src[:12]}+{tgt[:12]} → L{mlev}",
            symbols_involved=[comp_id, src, tgt],
            compression_benefit=0.0, confidence=0.3,
            creation_time=time.time(), meta_level=mlev)

    def _dissolve_explore(self, aggressive: bool = False) -> Optional[EndogenousRule]:
        """Relaxed dissolve."""
        candidates = []
        for nid, node in self.space.nodes.items():
            if node.meta_level > 0:
                continue
            total_deg = (len(self.space._adjacency_out.get(nid, []))
                         + len(self.space._adjacency_in.get(nid, [])))
            threshold_deg = 3 if aggressive else 2
            threshold_act = 0.5 if aggressive else 0.4
            if total_deg <= threshold_deg and node.activation < threshold_act:
                candidates.append((nid, total_deg + node.activation * 5))
        if not candidates:
            return None

        target_id, _ = min(candidates, key=lambda x: x[1])
        out_nbrs = list(self.space._adjacency_out.get(target_id, []))
        in_nbrs = list(self.space._adjacency_in.get(target_id, []))
        for nbr in out_nbrs:
            self.space.relations.pop((target_id, nbr), None)
        for nbr in in_nbrs:
            self.space.relations.pop((nbr, target_id), None)
        self.space._adjacency_out.pop(target_id, None)
        self.space._adjacency_in.pop(target_id, None)
        self.space.nodes.pop(target_id, None)

        self.rule_counter += 1
        return EndogenousRule(
            id=f"rule_dissolve_{self.rule_counter}",
            rule_type="dissolve",
            description=f"Explore: dissolved {target_id}",
            symbols_involved=[target_id],
            compression_benefit=0.0, confidence=0.7,
            creation_time=time.time(), meta_level=0)

    def _record_trace(self, trace: OperatorTrace):
        """Record an operator trace with history cap."""
        self.operator_traces.append(trace)
        if len(self.operator_traces) > self._max_trace_history:
            self.operator_traces = self.operator_traces[-self._max_trace_history:]

    def _add_rule(self, rule):
        """Add or update rule with cap-based eviction and dedup."""
        # Dedup: skip if nearly identical rule already exists
        for existing in self.rules.values():
            if existing.rule_type == rule.rule_type and self._rules_similar(existing, rule):
                existing.evidence_count += 1
                existing.confidence = max(existing.confidence, rule.confidence)
                existing.last_applied = time.time()
                return
        self.rules[rule.id] = rule
        if len(self.rules) > self._max_rules:
            sorted_rules = sorted(
                self.rules.values(), key=lambda r: (r.confidence, r.evidence_count)
            )
            for stale in sorted_rules[:len(self.rules) - self._max_rules]:
                del self.rules[stale.id]

    def _rules_similar(self, a, b) -> bool:
        """Check if two rules are semantically redundant (Jaccard on symbols)."""
        if a.rule_type != b.rule_type:
            return False
        set_a, set_b = set(a.symbols_involved), set(b.symbols_involved)
        if not set_a or not set_b:
            return False
        intersection = set_a & set_b
        union = set_a | set_b
        jaccard = len(intersection) / len(union) if union else 0
        return jaccard > 0.6

    # ── Rule diversity ─────────────────────────────

    def _measure_rule_diversity(self) -> float:
        """Measure rule type entropy as a diversity indicator.
        Returns 0.0-1.0 where 0 = all same type, 1 = uniform across types."""
        total = sum(self._rule_type_distribution.values())
        if total == 0:
            return 0.0
        entropy = 0.0
        for count in self._rule_type_distribution.values():
            if count > 0:
                p = count / total
                entropy -= p * math.log2(p + 1e-12)
        max_entropy = math.log2(max(1, len(self._rule_type_distribution)))
        if max_entropy < 1e-10:
            return 0.0
        return entropy / max_entropy

    def _track_rule_diversity(self, rule: EndogenousRule):
        """Update rule type distribution with decay for recency weighting."""
        # Apply decay to all counts
        for k in list(self._rule_type_distribution.keys()):
            self._rule_type_distribution[k] *= self._diversity_decay_factor
            if self._rule_type_distribution[k] < 0.01:
                del self._rule_type_distribution[k]
        # Add new rule type
        self._rule_type_distribution[rule.rule_type] += 1.0

    # ── Perturbation (kept for initial seeding) ────

    def perturb(self, text: str, energy: float = 0.1):
        """Inject initial structure. After seeding, the system runs on surprise."""
        self.space.tokenize_and_perturb(text, energy)

    # ── Stats ──────────────────────────────────────

    def stats(self) -> dict:
        space_stats = self.space.stats()
        return {
            **space_stats,
            "rules": len(self.rules),
            "tick": self.tick_count,
            "total_compression": self.total_compression,
            "l_total_current": self._L_total(),
            "operator_weights": dict(self.operator_weights),
            "surprise_regions": len(self.surprise_regions),
            "top_surprise": (
                self.surprise_regions[0].surprise_score
                if self.surprise_regions else 0.0
            ),
            "meta_rules": {
                topo: dict(ops)
                for topo, ops in self.meta_rules.items()
            },
        }
