"""
Rule_Endogeny · Environmental Perception Module
System state, file events, log monitoring.

Stripped of all biological metaphors. Pure data acquisition layer.
"""

import time
import re
import os
from typing import Any, Dict, List, Optional
from collections import defaultdict


class SystemSensor:
    """
    Lightweight system state sensor. Collects process-level metrics
    without external dependencies.
    """

    def __init__(self):
        self._last_sample = time.time()
        self._history: List[dict] = []

    def sample(self) -> Dict[str, Any]:
        """Collect current system state snapshot."""
        sample = {
            "timestamp": time.time(),
            "cpu_percent": self._get_cpu(),
            "memory_used_mb": self._get_memory(),
            "disk_usage_pct": self._get_disk(),
        }
        self._history.append(sample)
        if len(self._history) > 100:
            self._history = self._history[-100:]
        return sample

    def _get_cpu(self) -> float:
        try:
            import psutil
            return round(psutil.cpu_percent(interval=0.1), 1)
        except ImportError:
            return -1.0

    def _get_memory(self) -> float:
        try:
            import psutil
            mem = psutil.virtual_memory()
            return round(mem.used / (1024 * 1024), 1)
        except ImportError:
            return -1.0

    def _get_disk(self) -> float:
        try:
            import psutil
            d = psutil.disk_usage(os.getcwd())
            return round(d.percent, 1)
        except ImportError:
            return -1.0

    def summary(self) -> dict:
        if not self._history:
            return {"status": "no_data"}

        cpu_vals = [h["cpu_percent"] for h in self._history if h["cpu_percent"] >= 0]
        mem_vals = [h["memory_used_mb"] for h in self._history if h["memory_used_mb"] >= 0]

        return {
            "cpu_avg": round(sum(cpu_vals) / len(cpu_vals), 1) if cpu_vals else None,
            "cpu_max": round(max(cpu_vals), 1) if cpu_vals else None,
            "memory_avg_mb": round(sum(mem_vals) / len(mem_vals), 1) if mem_vals else None,
            "samples": len(self._history),
        }


class LogScanner:
    """
    Scans log files for structured patterns: errors, warnings, phase events.
    Produces structured event records for downstream processing.
    """

    ERROR_PATTERNS = [
        re.compile(r"(ERROR|CRITICAL|FATAL|Exception|Traceback)", re.IGNORECASE),
        re.compile(r"(fail(ed|ure)?|crash|abort|timeout)", re.IGNORECASE),
        re.compile(r"(Cannot|could not|unable to|denied)", re.IGNORECASE),
    ]
    WARNING_PATTERNS = [
        re.compile(r"(WARNING|WARN|deprecated|obsolete)", re.IGNORECASE),
        re.compile(r"(retry|degraded|fallback|slow)", re.IGNORECASE),
    ]
    PHASE_PATTERNS = [
        re.compile(r"(start(ing|ed)?|begin|init)", re.IGNORECASE),
        re.compile(r"(complete|finish|done|ready)", re.IGNORECASE),
        re.compile(r"(shutdown|stop|exit|terminate)", re.IGNORECASE),
    ]

    def __init__(self):
        self.scanned_files: Dict[str, int] = {}  # path → last_line scan
        self.events: List[dict] = []

    def scan_file(self, filepath: str, max_lines: int = 500) -> List[dict]:
        """Scan a log file and extract structured events."""
        events = []
        try:
            with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()

            start_line = self.scanned_files.get(filepath, 0)
            new_lines = lines[start_line:]
            self.scanned_files[filepath] = len(lines)

            for i, line in enumerate(new_lines[-max_lines:]):
                line_num = start_line + len(new_lines) - max_lines + i if len(new_lines) > max_lines else start_line + i

                event = self._classify_line(line, line_num)
                if event:
                    event["source"] = filepath
                    events.append(event)

        except Exception:
            pass

        self.events.extend(events)
        return events

    def scan_text(self, text: str, source: str = "stdin") -> List[dict]:
        """Scan raw text for patterns."""
        events = []
        for i, line in enumerate(text.splitlines()):
            event = self._classify_line(line, i + 1)
            if event:
                event["source"] = source
                events.append(event)
        self.events.extend(events)
        return events

    def _classify_line(self, line: str, line_num: int) -> Optional[dict]:
        line = line.strip()
        if not line:
            return None

        for pat in self.ERROR_PATTERNS:
            m = pat.search(line)
            if m:
                return {
                    "type": "error",
                    "pattern": m.group(1),
                    "content": line[:200],
                    "line": line_num,
                    "ts": time.time(),
                }

        for pat in self.WARNING_PATTERNS:
            m = pat.search(line)
            if m:
                return {
                    "type": "warning",
                    "pattern": m.group(1),
                    "content": line[:200],
                    "line": line_num,
                    "ts": time.time(),
                }

        for pat in self.PHASE_PATTERNS:
            m = pat.search(line)
            if m:
                return {
                    "type": "phase",
                    "event": m.group(1),
                    "content": line[:200],
                    "line": line_num,
                    "ts": time.time(),
                }

        return None

    def recent_events(self, event_type: str = None, n: int = 20) -> List[dict]:
        events = self.events[-n:] if n else self.events
        if event_type:
            events = [e for e in events if e.get("type") == event_type]
        return events

    def event_summary(self) -> dict:
        type_counts = defaultdict(int)
        for e in self.events:
            type_counts[e.get("type", "unknown")] += 1
        return {
            "total_events": len(self.events),
            "errors": type_counts.get("error", 0),
            "warnings": type_counts.get("warning", 0),
            "phase_events": type_counts.get("phase", 0),
        }
