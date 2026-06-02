"""
Rule_Endogeny v2 · Main Entry Point
Non-equilibrium Steady-State Rule Endogenous System

Usage:
    python -m Rule_Endogeny [--config CONFIG] [--data-dir DIR]

Principle:
    Rules emerge endogenously from internal graph compression.
    External input is perturbation — it activates symbol nodes,
    never directly creates rules.

Operators (applied to internal symbol graph):
    INDUCE:   Generalize a pattern into an abstraction
    RESOLVE:  Split an abstraction into finer components
    COMPOSE:  Combine co-occurring abstractions
    DISSOLVE: Remove useless symbols
"""

import argparse
import json
import sys
import time
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import load_config, save_config
from core.orchestrator import RuleEndogenyOrchestrator


def main():
    parser = argparse.ArgumentParser(
        description="Rule_Endogeny v2: Rule Endogenous System"
    )
    parser.add_argument("--config", type=str, help="Config file path")
    parser.add_argument("--data-dir", type=str, default="data", help="Data directory")
    parser.add_argument("--demo", action="store_true", help="Run demo with sample perturbations")
    parser.add_argument("--interactive", action="store_true", help="Interactive perturbation mode")
    parser.add_argument("--lab", action="store_true", help="Launch laboratory GUI")
    parser.add_argument("--web", action="store_true",
                        help="Launch web dashboard (FastAPI + browser)")
    parser.add_argument("--web-port", type=int, default=8080,
                        help="Web dashboard port (default: 8080)")
    parser.add_argument("--web-host", default="127.0.0.1",
                        help="Web dashboard bind address (default: 127.0.0.1)")
    parser.add_argument("--no-autonomous", action="store_true",
                        help="Disable autonomous ticking (manual mode)")
    args = parser.parse_args()

    config = {}
    if args.config:
        config = load_config(args.config)

    if args.no_autonomous:
        config["autonomous"] = False

    data_dir = Path(args.data_dir).resolve()
    print("=" * 60)
    print("  Rule_Endogeny v2")
    print("  Rule Endogenous System")
    print("=" * 60)
    print(f"  Data dir  : {data_dir}")
    print(f"  Operators : INDUCE | RESOLVE | COMPOSE | DISSOLVE")
    print(f"  Mode      : {'auto' if config.get('autonomous', True) else 'manual'}")
    print("=" * 60)
    print()

    orch = RuleEndogenyOrchestrator(
        data_dir=str(data_dir),
        config=config,
    )

    if args.lab:
        sys.argv = [sys.argv[0]]
        from lab.main import main as lab_main
        lab_main()
        return

    if args.web:
        sys.argv = [sys.argv[0], "--web", "--host", args.web_host, "--port", str(args.web_port)]
        from lab.main import main as lab_main
        lab_main()
        return

    try:
        orch.start()
        print("[OK] System started.")
        print()

        if args.demo:
            run_demo(orch)
        elif args.interactive:
            run_interactive(orch)
        else:
            run_background(orch)

    except KeyboardInterrupt:
        print("\n[!] Shutting down...")
    finally:
        orch.stop()
        print("[OK] Stopped.")
        print_summary(orch)


def run_demo(orch: RuleEndogenyOrchestrator):
    """Run demo with sample perturbations."""
    print("[DEMO] Injecting perturbations...")
    sample_data = [
        "system startup completed",
        "module A loaded successfully",
        "module B loaded successfully",
        "connection established to database",
        "query executed in 12ms",
        "module C loaded successfully",
        "batch processing started",
        "query executed in 8ms",
        "batch processing completed",
        "new pattern detected: periodic heartbeat",
        "temperature reading: 35.2C",
        "temperature reading: 35.5C",
        "temperature reading: 35.3C",
        "pressure reading: 1013.2 hPa",
        "pressure reading: 1013.5 hPa",
    ]

    for i, text in enumerate(sample_data):
        result = orch.ingest({"content": text, "source": "demo"})
        status = result.get("status", "?")
        tick_info = result.get("tick", {})
        op = tick_info.get("operator", "none")
        accepted = tick_info.get("accepted", False)
        rule_info = tick_info.get("rule")
        rule_desc = ""
        if rule_info:
            if isinstance(rule_info, dict):
                rule_desc = str(rule_info.get("description", ""))[-40:]
            else:
                rule_desc = str(rule_info)[-40:]
        print(f"  [{i+1:2d}] {status:10s} -> {op or '--':10s} "
              f"{'ok' if accepted else '--'} {rule_desc}")
        time.sleep(0.1)

    print()
    print("[DEMO] Done. Final state:")
    print_summary(orch)


def run_interactive(orch: RuleEndogenyOrchestrator):
    """Interactive mode: user types perturbations."""
    print("[INTERACTIVE] Type text to perturb the system. Empty line to quit.")
    print("  Prefix 'tick' to manually advance one tick.")
    print()

    while True:
        try:
            line = input(">> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            break

        if line.lower() == "tick":
            result = orch.tick()
            op = result.get("operator", "?")
            dl = result.get("delta", 0)
            ok = "ok" if result.get("accepted") else "--"
            print(f"  tick -> {op} | dL={dl:.3f} | {ok}")
        else:
            result = orch.ingest({"content": line, "source": "stdin"})
            status = result.get("status", "?")
            state = orch.get_state()
            print(f"  -> {status} | tick={state['tick']} | "
                  f"nodes={state['node_count']} | rules={state['rule_count']} | "
                  f"L={state['l_total']:.1f}")


def run_background(orch: RuleEndogenyOrchestrator):
    """Run in background, print stats periodically."""
    print("[BACKGROUND] Running... Press Ctrl+C to stop.")
    print()

    seeds = [
        "system initializing",
        "network connection established",
        "service discovery started",
        "service A registered",
        "service B registered",
    ]
    for s in seeds:
        orch.ingest({"content": s, "source": "init"})
        time.sleep(0.05)

    try:
        while True:
            time.sleep(10)
            state = orch.get_state()
            print(f"  [{time.strftime('%H:%M:%S')}] "
                  f"tick={state['tick']:4d} | "
                  f"nodes={state['node_count']:4d} | "
                  f"rules={state['rule_count']:3d} | "
                  f"L_total={state['l_total']:.1f} | "
                  f"comp={state['total_compression']:.1f}")
    except KeyboardInterrupt:
        pass


def print_summary(orch: RuleEndogenyOrchestrator):
    """Print final system summary."""
    state = orch.get_state()
    print()
    print("=" * 60)
    print("  System Summary")
    print("=" * 60)
    print(f"  Uptime       : {state['uptime']:.1f}s")
    print(f"  Ticks        : {state['tick']}")
    print(f"  Perturbations: {state['items_processed']} "
          f"(ok: {state['items_accepted']}, "
          f"skip: {state['items_rejected']})")
    print(f"  Nodes        : {state['node_count']}")
    print(f"  Relations    : {state['relation_count']}")
    print(f"  Rules        : {state['rule_count']}")
    print(f"  L_structure  : {state['l_structure']:.2f}")
    print(f"  L_entropy    : {state['l_entropy']:.2f}")
    print(f"  L_total      : {state['l_total']:.2f}")
    print(f"  Compression  : {state['total_compression']:.2f}")
    op_weights = state.get("operator_weights", {})
    if op_weights:
        print()
        print("  Operator weights:")
        for op, w in sorted(op_weights.items(), key=lambda x: -x[1]):
            print(f"    {op:10s}: {w:.3f}")
    recent = state.get("recent_rules", [])
    if recent:
        print()
        print("  Recent rules:")
        for r in recent[:5]:
            desc = str(r.get("description", ""))[:60]
            print(f"    [{r['type']:8s}] {desc}")
    print("=" * 60)


if __name__ == "__main__":
    main()
