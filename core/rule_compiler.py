"""
Rule_Endogeny · Rule DSL Compiler
Compiles high-frequency patterns into a minimal domain-specific language
for efficient storage and execution.
"""

# ═══════════════════════════════════════════════════════════
# DEPRECATED - v1 module. No longer imported or used.
# System now driven by SelfReferenceEngine (v3):
#   SymbolSpace - Surprise - Topology-conditioned Operators
# Keep for reference only. Do not modify.
# ═══════════════════════════════════════════════════════════

import time


# ══════════════════════════════════════════════════
# DSL Grammar
# WHEN <condition> THEN <action>
# Conditions: complexity >|>=|<|<=|= VALUE, entropy >|>=|<|<=|= VALUE
# Actions: compress(), trigger_batch(), suggest_merge(DESC)
# ══════════════════════════════════════════════════


class RuleDSL:
    """Domain-specific language interpreter for compiled rules"""

    def __init__(self):
        self.rules = []
        self.execution_log = []
        self.compilation_count = 0

    def compile_rules(self, learned_rules: list) -> int:
        """Compile high-confidence rules into DSL expressions"""
        compiled = 0
        for rule in learned_rules:
            if rule.get("confidence", 0) > 0.7 and rule.get("applied", 0) > 3:
                dsl = self._to_dsl(rule)
                if dsl and dsl not in [r["dsl"] for r in self.rules]:
                    self.rules.append({
                        "dsl": dsl,
                        "source": rule.get("type", "unknown"),
                        "confidence": rule.get("confidence", 0),
                        "compiled_at": time.time()
                    })
                    compiled += 1
        self.compilation_count += compiled
        return compiled

    def _to_dsl(self, rule: dict) -> str | None:
        """Convert rule dict to DSL expression"""
        desc = (rule.get("description", "") + " " + rule.get("type", "")).lower()

        if "complexity" in desc and "threshold" in desc:
            return "WHEN complexity > 0.7 THEN compress()"
        if "entropy" in desc and "high" in desc:
            return "WHEN entropy > 0.8 THEN trigger_batch()"
        if "compression" in desc or "merge" in desc:
            return "WHEN complexity > 0.5 THEN suggest_merge(global compression)"
        if rule.get("confidence", 0) > 0.8:
            return "WHEN complexity > 0.5 THEN compress()"
        return None

    def execute(self, context: dict) -> list[str]:
        """Execute matching DSL rules against context"""
        triggered = []
        c = context.get("complexity", 0)
        entropy = context.get("entropy", 0)

        for rule_entry in self.rules:
            dsl = rule_entry["dsl"]
            try:
                if "complexity > " in dsl and "THEN" in dsl:
                    try:
                        threshold = float(
                            dsl.split("complexity > ")[1].split(" THEN")[0].strip()
                        )
                        if c > threshold:
                            triggered.append(dsl)
                    except (ValueError, IndexError):
                        pass

                if "entropy > " in dsl and "THEN" in dsl:
                    try:
                        threshold = float(
                            dsl.split("entropy > ")[1].split(" THEN")[0].strip()
                        )
                        if entropy > threshold:
                            triggered.append(dsl)
                    except (ValueError, IndexError):
                        pass
            except Exception:
                pass

        self.execution_log.append({
            "timestamp": time.time(),
            "context": context,
            "triggered": triggered
        })
        return triggered

    def stats(self) -> dict:
        return {
            "total_rules": len(self.rules),
            "compilation_count": self.compilation_count,
            "coverage": round(len(self.rules) / max(self.compilation_count, 1), 2),
            "sample_rules": [r["dsl"] for r in self.rules[:5]]
        }
