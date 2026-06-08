# Rule_Endogeny

Surprise-Driven Self-Referential Rule Endogenous System (v3)

## 智能时代三部曲 / Ecosystem

本仓库是 **[智能时代三部曲](https://github.com/Npc-816/The-Intelligent-Era-Manifesto/blob/main/ECOSYSTEM.md)** 的第三环——**工程实现**。

| 环 | 仓库 | 角色 |
|----|------|------|
| ① | [The-Intelligent-Era-Manifesto](https://github.com/Npc-816/The-Intelligent-Era-Manifesto) | 定义智能时代的认知范式 |
| ② | [Silicon-Signal-Interpretation](https://github.com/Npc-816/Silicon-Signal-Interpretation) | 如何识别、解读硅基智能信号 |
| **③** | **本仓库** | 规则内生系统的工程验证 |

**思想来源**：宣言提出规则存于权重、被内化而非被执行；Silicon 提出把异常当语言信号；本系统将「惊奇」(Surprise) 量化为可观测的压缩驱动力，用符号图和自指引擎验证规则能否从结构不完备性中涌现。

Rule_Endogeny v3 is a system where rules are not extracted from external data, but **emerge endogenously** from the system's own structural incompleteness. The driving force is **surprise** — the gap between actual description length and the minimum possible given existing rules.


## Core Principle

```
L_total = L_structure + L_entropy

Surprise = actual_L / min_possible_L   (when > 1.0, structural tension exists)
```

- `L_structure`: bits required to encode the symbol graph structure (nodes, relations, rules)
- `L_entropy`: bits required to encode residual uncertainty (uncompressed activations)
- **Surprise regions**: subgraphs where `actual_L > min_possible_L` — these are the sites of rule emergence

External inputs are **perturbations** — they inject entropy into local regions of the internal symbol graph. The system responds by applying internal operators to compress the resulting disorder. **Rules are the stable compression artifacts**, not patterns extracted from data.


## Four Operators

The Self-Reference Engine applies four topology-conditioned operators each tick:

| Operator | Condition | Action |
|----------|-----------|--------|
| **INDUCE** | High surprise, sparse connectivity | Jaccard similarity aggregation — discover new nodes/relations |
| **COMPOSE** | High surprise, dense connectivity | Merge strongly-related nodes — compress dense subgraphs |
| **DISSOLVE** | Low surprise, sparse connectivity | Remove weak/unused nodes — prune dead structure |
| **RESOLVE** | Low surprise, dense connectivity | Abstract decomposition & reduction — extract higher-level rules |

Operator selection is conditioned on **subgraph topology** (clustering coefficient, density), not on external labels.


## Exploration / Exploitation Two-Phase Strategy

The system dynamically switches between exploration and exploitation based on rule count:

- **Exploration phase** (`rule_count <= 8`): Loose thresholds, all four operators active, high mutation rate — rapidly explore structure space
- **Exploitation phase** (`rule_count > 8`): Surprise-driven focus, tight thresholds, operator weights biased by historical success — refine existing structure

This prevents premature convergence while ensuring compression efficiency once sufficient rules exist.


## Topology Classification & Meta-Rule Learning

The system classifies each surprise region's topology (chain / star / clique / hub / tree / lattice / random / small_world / scale_free / other) and records which operator worked best for each topology. These **meta-rules** bias future operator selection:

```
meta_rules[topology] = {INDUCE: 0.7, COMPOSE: 0.2, DISSOLVE: 0.05, RESOLVE: 0.05}
```

Meta-rules are updated via exponential moving average after each successful compression.


## Escape Entropy Injection

When the system reaches equilibrium (no surprise for many ticks), it **recognizes its own stagnation** and injects controlled entropy into the symbol graph — randomly boosting node activations and strengthening relations. This is not external data; it is the system's self-awareness of being stuck in a local minimum, triggering its own perturbation to escape.


## Architecture

```
External Input (text)
  │
  ▼ (perturbation only — activates symbols, injects entropy)
┌─────────────────────────┐
│   Symbol Space           │  ← internal state (weighted directed graph)
│   nodes + relations      │
└──────────┬──────────────┘
           │
           ▼ (each tick: measure L_total → apply operator → measure → accept/reject)
┌─────────────────────────┐
│  Self-Reference Engine   │  ← the core loop (v3)
│  (4 operators)           │
└──────────┬──────────────┘
           │
           ▼
      Endogenous Rules  ← compression artifacts, NOT extracted from input
```

**Key difference from v1/v2**: There is no `compression_engine`, no `kl_divergence_gate`, no `pattern_miner`. The `SelfReferenceEngine` + `SymbolSpace` + `RuleEndogenyCore` replace the entire old pipeline.


## Installation

```bash
cd X:\Rule_Endogeny
pip install -e .
```

No GPU dependencies required. The system runs entirely on CPU with standard Python libraries.


## Usage

### Lab GUI (recommended)

```bash
python -m Rule_Endogeny --lab
```

| Panel | Function |
|-------|----------|
| **Dashboard** | Real-time L_total / L_structure / L_entropy trend chart |
| **Rule Base** | Browse endogenous rules, confidence, compression benefit |
| **Injector** | Manual input / batch file import / simulated real-time stream |
| **Control** | Start / pause / reset experiment, adjust parameters |
| **Log** | Real-time system decision log (operator applied, surprise measured) |
| **Convergence** | Auto-detect and report system convergence |
| **Export** | Export rules, statistics, experiment reports (JSON/CSV/HTML) |

Keyboard shortcuts: `Alt+1..7` to switch panels, `Ctrl+R` to refresh.

### Command Line

```bash
# Run demo
python -m Rule_Endogeny --demo

# Interactive mode
python -m Rule_Endogeny --interactive
```

### Python API

```python
from core.orchestrator import RuleEndogenyOrchestrator

orch = RuleEndogenyOrchestrator(data_dir="./data")
orch.start()

# External input enters as perturbation (not data to be compressed)
result = orch.ingest({"content": "system startup", "source": "init"})

# Read system state
state = orch.get_state()
print(state)

# Read emergent rules
rules = orch.get_rules(limit=50)
print(rules)

orch.stop()
```


## Project Structure

```
Rule_Endogeny/
├── __init__.py
├── __main__.py              # CLI entry point (supports --lab)
├── config/
│   └── __init__.py          # System configuration
├── core/
│   ├── __init__.py
│   ├── orchestrator.py       # Main orchestrator (v3 compatible)
│   ├── rule_endogeny_core.py # Top-level core (SymbolSpace + SelfReferenceEngine)
│   ├── self_reference_engine.py  # v3 engine: 4 operators, surprise-driven
│   ├── symbol_space.py       # Internal graph: nodes + relations
│   ├── description_length_tracker.py  # Tracks L_total over time
│   ├── complexity_tracker.py # Rule complexity growth monitoring
│   ├── memory_store.py       # Dual memory (working buffer + long-term)
│   ├── event_bus.py          # Pub-sub event system
│   ├── perception.py         # Data collection (renamed from old perception.py)
│   │
│   │  ─── DEPRECATED v1 modules (no longer imported or used) ───
│   ├── compression_engine.py # [DEPRECATED] v1 MDL compression
│   ├── kl_divergence_gate.py # [DEPRECATED] v1 KL gate
│   ├── batch_compressor.py   # [DEPRECATED] v1 batch scheduler
│   ├── pattern_miner.py      # [DEPRECATED] v1 pattern mining
│   ├── rule_compiler.py      # [DEPRECATED] v1 DSL compiler
│   ├── free_energy_controller.py  # [DEPRECATED] v1 free energy
│   └── gpu_engine.py         # [DEPRECATED] v1 GPU backend
├── lab/                     # Lab GUI interface
│   ├── __init__.py
│   ├── main.py              # Lab main entry point
│   ├── dashboard.py         # Real-time monitoring dashboard
│   ├── rule_browser.py      # Rule browser
│   ├── data_injector.py     # Data injection panel
│   ├── control_panel.py     # Experiment console (v3 updated)
│   ├── log_viewer.py        # Log viewer
│   ├── convergence_analyzer.py  # Convergence analyzer
│   ├── data_exporter.py     # Data exporter
│   └── utils.py             # Dark theme & utilities
├── data/                    # Runtime data (auto-created)
├── logs/                    # Logs (auto-created)
└── temp/                    # Temporary files (auto-created)
```


## Evaluation

The sole evaluation metric: **Does `L_total` decrease?**

- `L_total` consistently decreasing → compression is effective
- `L_total` stops decreasing → system reaches steady state (convergence)
- `dL_total/dt ≈ 0` for N consecutive ticks → convergence detected

Convergence is **not** a goal to be pursued; it is a signal that the current rule set has fully compressed the internal state. The system then either rests or injects escape entropy to continue exploring.


## License

MIT License
