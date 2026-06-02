"""
Rule_Endogeny · Lab Data Exporter
Export rule base, system statistics, and experiment reports
in multiple formats (JSON, CSV, TXT, HTML).
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
import csv
import time
import os

from .utils import DARK_THEME, safe_float


class DataExporter(ttk.Frame):
    """Data export panel for rules, stats, and reports."""

    def __init__(self, parent, orchestrator_getter):
        ttk.Frame.__init__(self, parent, style="Dark.TFrame")
        self._get_orch = orchestrator_getter
        self.theme = DARK_THEME

        self._build_ui()

    def _build_ui(self):
        t = self.theme

        # ── Header ──────────────────────────────────
        header_frame = tk.Frame(self, bg=t["bg_primary"])
        header_frame.pack(fill=tk.X, padx=0, pady=(0, 4))

        tk.Label(
            header_frame, text="数据导出",
            font=("Segoe UI", 14, "bold"), fg=t["accent_blue"], bg=t["bg_primary"],
        ).pack(side=tk.LEFT)

        # ── Sub-panels ──────────────────────────────
        # Panel 1: Rule Base Export
        self._build_panel("规则库导出",
                          "以 JSON 格式导出压缩规则库。\n"
                          "包含规则、置信度、使用次数和来源。",
                          "JSON", self._export_rules)

        tk.Frame(self, height=1, bg=t["divider"]).pack(fill=tk.X, padx=8, pady=8)

        # Panel 2: Statistics Export
        self._build_panel("系统统计",
                          "导出当前系统统计信息（L_total、压缩\n"
                          "指标、收敛状态等），支持 JSON 或 CSV 格式。",
                          "JSON / CSV", self._export_stats)

        tk.Frame(self, height=1, bg=t["divider"]).pack(fill=tk.X, padx=8, pady=8)

        # Panel 3: Full Report
        self._build_panel("完整实验报告",
                          "生成全面的实验报告，包括\n"
                          "规则、统计、收敛分析和审计日志。",
                          "TXT / HTML / JSON", self._export_full_report)

        tk.Frame(self, height=1, bg=t["divider"]).pack(fill=tk.X, padx=8, pady=8)

        # Panel 4: Audit Log Export
        self._build_panel("审计日志",
                          "以 JSON 格式导出完整的审计日志（决策追踪），\n"
                          "用于离线分析。",
                          "JSON", self._export_audit_log)

        # ── Status bar ──────────────────────────────
        self._status_label = tk.Label(
            self, text="就绪",
            font=("Segoe UI", 9), fg=t["text_muted"], bg=t["bg_primary"],
            anchor="w",
        )
        self._status_label.pack(fill=tk.X, padx=0, pady=(8, 0))

    def _build_panel(self, title: str, description: str, format_label: str, callback):
        """Build a single export panel."""
        t = self.theme

        panel = tk.Frame(self, bg=t["bg_secondary"],
                         highlightbackground=t["border"],
                         highlightthickness=1)
        panel.pack(fill=tk.X, padx=0, pady=(4, 0))

        inner = tk.Frame(panel, bg=t["bg_secondary"])
        inner.pack(fill=tk.X, padx=12, pady=10)

        # Left: info
        info_col = tk.Frame(inner, bg=t["bg_secondary"])
        info_col.pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Label(info_col, text=title,
                 font=("Segoe UI", 11, "bold"), fg=t["text_primary"],
                 bg=t["bg_secondary"], anchor="w").pack(fill=tk.X)

        tk.Label(info_col, text=description,
                 font=("Segoe UI", 9), fg=t["text_secondary"],
                 bg=t["bg_secondary"], anchor="w", justify="left").pack(fill=tk.X, pady=(2, 0))

        # Right: button + format
        btn_col = tk.Frame(inner, bg=t["bg_secondary"])
        btn_col.pack(side=tk.RIGHT, padx=(16, 0))

        tk.Label(btn_col, text=format_label,
                 font=("Segoe UI", 8), fg=t["text_muted"],
                 bg=t["bg_secondary"]).pack(anchor="e")

        ttk.Button(
            btn_col, text="导出",
            command=callback,
        ).pack(pady=(4, 0))

    def _set_status(self, msg: str, is_error: bool = False):
        """Update status label."""
        color = self.theme["accent_red"] if is_error else self.theme["accent_green"]
        self._status_label.config(text=msg, fg=color)

    # ── Export handlers ─────────────────────────────

    def _export_rules(self):
        """Export rule base as JSON."""
        orch = self._get_orch()
        if orch is None:
            messagebox.showwarning("无数据", "请先启动协调器。")
            return

        path = filedialog.asksaveasfilename(
            title="导出规则库",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
            initialfile=f"rules_{time.strftime('%Y%m%d_%H%M%S')}.json",
        )
        if not path:
            return

        try:
            rules = orch.get_model_rules()
            comp_stats = orch.stats().get("compression", {})

            export_data = {
                "export_time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "rule_count": len(rules),
                "model_version": comp_stats.get("model_version", 0),
                "l_model": comp_stats.get("l_model", 0),
                "l_total": comp_stats.get("l_total", 0),
                "rules": rules,
            }

            with open(path, "w", encoding="utf-8") as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2, default=str)

            self._set_status(f"Exported {len(rules)} rules to {os.path.basename(path)}")
        except Exception as e:
            self._set_status(f"Export failed: {e}", True)

    def _export_stats(self):
        """Export system statistics."""
        orch = self._get_orch()
        if orch is None:
            messagebox.showwarning("无数据", "请先启动协调器。")
            return

        def save_json(path):
            stats = orch.stats()
            export = {
                "export_time": time.strftime("%Y-%m-%d %H:%M:%S"),
                **{k: v for k, v in stats.items()
                   if k not in ("event_bus", "compression", "description_length",
                                "free_energy", "batch_compressor", "complexity",
                                "memory", "kl_gate")},
            }
            with open(path, "w", encoding="utf-8") as f:
                json.dump(export, f, ensure_ascii=False, indent=2, default=str)
            self._set_status(f"Exported stats to {os.path.basename(path)}")

        def save_csv(path):
            stats = orch.stats()
            ce = stats.get("compression", {})
            dl = stats.get("description_length", {})
            fe = stats.get("free_energy", {})
            eff = dl.get("efficiency", {})

            rows = [
                ["Metric", "Value"],
                ["uptime_seconds", stats.get("uptime_seconds", 0)],
                ["items_processed", stats.get("items_processed", 0)],
                ["items_accepted", stats.get("items_accepted", 0)],
                ["items_rejected", stats.get("items_rejected", 0)],
                ["accept_rate", stats.get("accept_rate", 0)],
                ["is_converged", stats.get("is_converged", False)],
                ["l_model", ce.get("l_model", 0)],
                ["l_data", ce.get("l_data", 0)],
                ["l_total", ce.get("l_total", 0)],
                ["rule_count", ce.get("rule_count", 0)],
                ["model_version", ce.get("model_version", 0)],
                ["dF/dt", fe.get("current_gradient", 0)],
                ["compression_efficiency", eff.get("efficiency", 0)],
                ["bits_saved", eff.get("bits_saved", 0)],
            ]
            with open(path, "w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerows(rows)
            self._set_status(f"Exported stats to {os.path.basename(path)}")

        path = filedialog.asksaveasfilename(
            title="导出统计信息",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("CSV files", "*.csv")],
            initialfile=f"stats_{time.strftime('%Y%m%d_%H%M%S')}",
        )
        if not path:
            return

        try:
            if path.endswith(".json"):
                save_json(path)
            else:
                save_csv(path)
        except Exception as e:
            self._set_status(f"Export failed: {e}", True)

    def _export_full_report(self):
        """Generate and export a full experiment report."""
        orch = self._get_orch()
        if orch is None:
            messagebox.showwarning("无数据", "请先启动协调器。")
            return

        def build_report_data():
            stats = orch.stats()
            rules = orch.get_model_rules()
            logs = orch.get_audit_log(n=100)

            ce = stats.get("compression", {})
            dl = stats.get("description_length", {})
            fe = stats.get("free_energy", {})
            comp = stats.get("complexity", {})
            trend = dl.get("trend", {})
            eff = dl.get("efficiency", {})

            return {
                "report_metadata": {
                    "title": "Rule_Endogeny 实验报告",
                    "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "version": "1.0.0",
                },
                "system_state": {
                    "uptime_seconds": stats.get("uptime_seconds", 0),
                    "is_converged": stats.get("is_converged", False),
                },
                "throughput": {
                    "items_processed": stats.get("items_processed", 0),
                    "items_accepted": stats.get("items_accepted", 0),
                    "items_rejected": stats.get("items_rejected", 0),
                    "accept_rate": stats.get("accept_rate", 0),
                },
                "description_length": {
                    "l_model": ce.get("l_model", 0),
                    "l_data": ce.get("l_data", 0),
                    "l_total": ce.get("l_total", 0),
                    "trend": trend.get("direction"),
                    "slope": trend.get("slope", 0),
                    "variance": trend.get("recent_variance", 0),
                },
                "compression": {
                    "efficiency": eff.get("efficiency", 0),
                    "bits_saved": eff.get("bits_saved", 0),
                    "compression_ratio": eff.get("compression_ratio", 0),
                    "rule_count": ce.get("rule_count", 0),
                    "model_version": ce.get("model_version", 0),
                },
                "free_energy": {
                    "dF/dt": fe.get("current_gradient", 0),
                    "status": fe.get("status", ""),
                },
                "rules": rules[:50],
                "audit_log_summary": {
                    "total_entries": len(logs),
                    "last_10": logs[-10:] if logs else [],
                },
            }

        def save_txt(path, data):
            lines = [
                "=" * 60,
                "  Rule_Endogeny · 实验报告",
                f"  生成时间: {data['report_metadata']['generated']}",
                "=" * 60,
                "",
                f"  Converged: {data['system_state']['is_converged']}",
                f"  Uptime: {data['system_state']['uptime_seconds']}s",
                "",
                f"--- 吞吐量 ---",
                f"  Processed: {data['throughput']['items_processed']}",
                f"  Accepted:  {data['throughput']['items_accepted']}",
                f"  Rejected:  {data['throughput']['items_rejected']}",
                f"  Rate:      {data['throughput']['accept_rate']*100:.1f}%",
                "",
                f"--- 描述长度 ---",
                f"  L_total:   {data['description_length']['l_total']:.4f}",
                f"  L_model:   {data['description_length']['l_model']:.4f}",
                f"  L_data:    {data['description_length']['l_data']:.4f}",
                f"  Trend:     {data['description_length']['trend']}",
                f"  Slope:     {data['description_length']['slope']:.6f}",
                "",
                f"--- 压缩 ---",
                f"  Efficiency: {data['compression']['efficiency']*100:.1f}%",
                f"  Bits Saved: {data['compression']['bits_saved']:.1f}",
                f"  Rules:      {data['compression']['rule_count']}",
                "",
                f"--- 自由能 ---",
                f"  dF/dt: {data['free_energy']['dF/dt']:.4f}",
                f"  Status: {data['free_energy']['status']}",
            ]
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            self._set_status(f"Report saved to {os.path.basename(path)}")

        def save_json(path, data):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2, default=str)
            self._set_status(f"Report saved to {os.path.basename(path)}")

        def save_html(path, data):
            html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Rule_Endogeny · 实验报告</title>
    <style>
        body {{ font-family: 'Segoe UI', sans-serif; background: #1e1e2e; color: #cdd6f4; max-width: 800px; margin: 40px auto; padding: 20px; }}
        h1 {{ color: #89b4fa; border-bottom: 2px solid #45475a; padding-bottom: 8px; }}
        h2 {{ color: #a6e3a1; margin-top: 24px; }}
        table {{ width: 100%; border-collapse: collapse; margin: 12px 0; }}
        th, td {{ text-align: left; padding: 8px 12px; border-bottom: 1px solid #45475a; }}
        th {{ color: #89b4fa; }}
        .metric {{ font-family: Consolas, monospace; }}
        .converged {{ color: #a6e3a1; font-weight: bold; }}
        .not-converged {{ color: #f9e2af; }}
    </style>
</head>
<body>
    <h1>Rule_Endogeny · 实验报告</h1>
    <p>生成时间: {data['report_metadata']['generated']}</p>

    <h2>系统状态</h2>
    <table>
        <tr><th>指标</th><th>数值</th></tr>
        <tr><td>Uptime</td><td class="metric">{data['system_state']['uptime_seconds']}s</td></tr>
        <tr><td>Converged</td><td class="{'converged' if data['system_state']['is_converged'] else 'not-converged'}">{data['system_state']['is_converged']}</td></tr>
    </table>

    <h2>吞吐量</h2>
    <table>
        <tr><td>Items Processed</td><td class="metric">{data['throughput']['items_processed']}</td></tr>
        <tr><td>Items Accepted</td><td class="metric">{data['throughput']['items_accepted']}</td></tr>
        <tr><td>Items Rejected</td><td class="metric">{data['throughput']['items_rejected']}</td></tr>
        <tr><td>Accept Rate</td><td class="metric">{data['throughput']['accept_rate']*100:.1f}%</td></tr>
    </table>

    <h2>描述长度</h2>
    <table>
        <tr><td>L_total</td><td class="metric">{data['description_length']['l_total']:.4f}</td></tr>
        <tr><td>L_model</td><td class="metric">{data['description_length']['l_model']:.4f}</td></tr>
        <tr><td>L_data</td><td class="metric">{data['description_length']['l_data']:.4f}</td></tr>
        <tr><td>Trend</td><td>{data['description_length']['trend']}</td></tr>
    </table>

    <h2>压缩</h2>
    <table>
        <tr><td>Efficiency</td><td class="metric">{data['compression']['efficiency']*100:.1f}%</td></tr>
        <tr><td>Bits Saved</td><td class="metric">{data['compression']['bits_saved']:.1f}</td></tr>
        <tr><td>Rules</td><td class="metric">{data['compression']['rule_count']}</td></tr>
    </table>
</body>
</html>"""
            with open(path, "w", encoding="utf-8") as f:
                f.write(html)
            self._set_status(f"Report saved to {os.path.basename(path)}")

        path = filedialog.asksaveasfilename(
            title="导出完整报告",
            defaultextension=".html",
            filetypes=[
                ("HTML Report", "*.html"),
                ("JSON Report", "*.json"),
                ("Text Report", "*.txt"),
            ],
            initialfile=f"report_{time.strftime('%Y%m%d_%H%M%S')}",
        )
        if not path:
            return

        try:
            data = build_report_data()
            if path.endswith(".html"):
                save_html(path, data)
            elif path.endswith(".json"):
                save_json(path, data)
            else:
                save_txt(path, data)
        except Exception as e:
            self._set_status(f"Export failed: {e}", True)

    def _export_audit_log(self):
        """Export audit log as JSON."""
        orch = self._get_orch()
        if orch is None:
            messagebox.showwarning("无数据", "请先启动协调器。")
            return

        path = filedialog.asksaveasfilename(
            title="导出审计日志",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
            initialfile=f"audit_log_{time.strftime('%Y%m%d_%H%M%S')}.json",
        )
        if not path:
            return

        try:
            logs = orch.get_audit_log(n=1000)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(logs, f, ensure_ascii=False, indent=2, default=str)
            self._set_status(f"Exported {len(logs)} log entries to {os.path.basename(path)}")
        except Exception as e:
            self._set_status(f"Export failed: {e}", True)
