"""
Rule_Endogeny · Configuration
System-wide configuration parameters.
"""

import json
from pathlib import Path


# ═══════════════════════════════════════════════════
# Default Configuration
# ═══════════════════════════════════════════════════

DEFAULT_CONFIG = {
    # ── Compression Engine ─────────────────────────
    "compression_threshold": 0.05,   # min L_total improvement to accept rule
    "compression_window": 100,        # data buffer window size

    # ── KL Divergence Gate ─────────────────────────
    "kl_threshold": 0.1,              # KL(P||Q) threshold for accept/reject
    "kl_window": 50,                    # KL history window size

    # ── Description Length Tracker ─────────────────
    "dl_window": 100,                   # L_total history window

    # ── Free Energy Controller ─────────────────────
    "fe_gradient_window": 20,           # window for dF/dt computation
    "fe_convergence_threshold": 0.001, # |dF/dt| < this → converged

    # ── Batch Compressor ────────────────────────────
    "batch_interval": 60.0,             # seconds between scheduled batch compressions
    "batch_buffer_trigger": 100,        # data buffer size to trigger batch
    "batch_gradient_trigger": 0.0005,  # |dF/dt| threshold for gradient-triggered batch
    "batch_auto_schedule": True,        # enable background scheduler
    "batch_max_rules": 1000,           # max rules after batch compression

    # ── Pattern Miner ──────────────────────────────
    "pattern_window": 200,              # event window for pattern mining
    "pattern_min_support": 3,          # min frequency for pattern to be valid

    # ── Complexity Tracker ─────────────────────────
    "complexity_window": 20,            # measurement window for complexity

    # ── Memory Store ───────────────────────────────
    "memory_wb_capacity": 50,           # working buffer capacity
    "memory_lts_prune_threshold": 0,    # min access count to keep in LTS
    "memory_lts_max_age_hours": 72,     # max age for LTS entries

    # ── System ─────────────────────────────────────
    "data_dir": "./data",               # default data directory
    "log_level": "INFO",                # logging level
    "audit_log_max": 500,               # max audit log entries
}


def load_config(path: str = None) -> dict:
    """
    Load configuration from JSON file, falling back to defaults.
    """
    config = dict(DEFAULT_CONFIG)

    if path:
        p = Path(path)
        if p.exists():
            try:
                user_config = json.loads(p.read_text(encoding="utf-8"))
                config.update(user_config)
            except Exception:
                pass

    return config


def save_config(config: dict, path: str):
    """Save configuration to JSON file."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


# ═══════════════════════════════════════════════════
# Principle Annotation
# ═══════════════════════════════════════════════════
#
# L_total = L(model) + L(data|model)
#
# - compression_threshold: controls how aggressively to add rules.
#   Lower → more aggressive compression (may overfit).
#   Higher → more conservative (may underfit).
#
# - kl_threshold: controls input filtering.
#   Lower → accept more data (including redundant).
#   Higher → accept only highly novel data.
#
# - batch_interval: how often to run global optimization.
#   Shorter → faster convergence but more CPU.
#   Longer → less interruption but slower convergence.
#
# - fe_convergence_threshold: steady-state detection.
#   Lower → more sensitive to convergence (stop earlier).
#   Higher → require stronger evidence of convergence.
