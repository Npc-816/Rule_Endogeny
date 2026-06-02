"""
Rule_Endogeny · Lab Convergence Analyzer
Automatic convergence detection and reporting system.

Analyzes L_total trajectory, free energy gradient, compression
efficiency, and rule growth to determine if the system has
reached non-equilibrium steady state.
"""

import tkinter as tk
from tkinter import ttk
import time

from .utils import DARK_THEME, safe_float, format_duration, AutoRefreshMixin


class ConvergenceAnalyzer(ttk.Frame, AutoRefreshMixin):
    """Analyze and report on system convergence status."""

    def __init__(self, parent, orchestrator_getter):
        ttk.Frame.__init__(self, parent, style="Dark.TFrame")
        AutoRefreshMixin.__init__(self)
        self._get_orch = orchestrator_getter
        self.theme = DARK_THEME

        self._convergence_history = []
        self._max_history = 100

        self._build_ui()

    def _build_ui(self):
        t = self.theme

        # ── Header ──────────────────────────────────
        header_frame = tk.Frame(self, bg=t["bg_primary"])
        header_frame.pack(fill=tk.X, padx=0, pady=(0, 4))

        tk.Label(
            header_frame, text="收敛分析器",
            font=("Segoe UI", 14, "bold"), fg=t["accent_blue"], bg=t["bg_primary"],
        ).pack(side=tk.LEFT)

        # ── Convergence status card ──────────────────
        card = tk.Frame(self, bg=t["bg_secondary"],
                        highlightbackground=t["border"],
                        highlightthickness=1)
        card.pack(fill=tk.X, padx=0, pady=(0, 8))

        card_inner = tk.Frame(card, bg=t["bg_secondary"])
        card_inner.pack(fill=tk.X, padx=16, pady=12)

        self._status_icon = tk.Label(
            card_inner, text="--",
            font=("Segoe UI", 36), fg=t["text_muted"], bg=t["bg_secondary"],
        )
        self._status_icon.pack(side=tk.LEFT, padx=(0, 16))

        status_col = tk.Frame(card_inner, bg=t["bg_secondary"])
        status_col.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self._status_title = tk.Label(
            status_col, text="未知",
            font=("Segoe UI", 16, "bold"), fg=t["text_muted"],
            bg=t["bg_secondary"], anchor="w",
        )
        self._status_title.pack(fill=tk.X)

        self._status_detail = tk.Label(
            status_col, text="启动协调器以开始分析...",
            font=("Segoe UI", 9), fg=t["text_secondary"],
            bg=t["bg_secondary"], anchor="w",
        )
        self._status_detail.pack(fill=tk.X, pady=(4, 0))

        # ── Metrics grid ────────────────────────────
        metrics_frame = tk.Frame(self, bg=t["bg_primary"])
        metrics_frame.pack(fill=tk.X, padx=0, pady=(0, 8))

        self._metric_labels = {}
        metrics = [
            ("L_total 趋势", "slope", ""),
            ("L_total 方差", "variance", ""),
            ("当前 dF/dt", "dfdt", ""),
            ("压缩效率", "efficiency", ""),
            ("已节省比特", "bits_saved", " 比特"),
            ("规则数量", "rule_count", ""),
            ("规则增长率", "rule_growth", ""),
            ("收敛时间", "time_to_converge", ""),
            ("收敛周期", "cycles", ""),
        ]

        for i, (label, key, suffix) in enumerate(metrics):
            row = i // 3
            col = i % 3

            mf = tk.Frame(metrics_frame, bg=t["bg_secondary"],
                          highlightbackground=t["border"],
                          highlightthickness=1)
            mf.grid(row=row, column=col, padx=(0 if col == 2 else 0, 4),
                    pady=(0, 4), sticky="nsew")

            tk.Label(mf, text=label,
                     font=("Segoe UI", 9), fg=t["text_secondary"],
                     bg=t["bg_secondary"]).pack(pady=(6, 0))

            val_lbl = tk.Label(
                mf, text="--",
                font=("Segoe UI", 14, "bold"), fg=t["text_primary"],
                bg=t["bg_secondary"],
            )
            val_lbl.pack(pady=(0, 6))
            self._metric_labels[key] = val_lbl

        for i in range(3):
            metrics_frame.columnconfigure(i, weight=1)

        # ── Convergence trace ───────────────────────
        trace_frame = tk.Frame(self, bg=t["bg_secondary"],
                               highlightbackground=t["border"],
                               highlightthickness=1)
        trace_frame.pack(fill=tk.BOTH, expand=True, padx=0, pady=(0, 8))

        tk.Label(trace_frame, text="收敛轨迹",
                 font=("Segoe UI", 10, "bold"), fg=t["accent_blue"],
                 bg=t["bg_secondary"]).pack(anchor="w", padx=8, pady=(4, 0))

        self._trace_canvas = tk.Canvas(
            trace_frame, bg=t["bg_secondary"],
            highlightthickness=0, height=180,
        )
        self._trace_canvas.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4, 8))
        self._trace_canvas.bind("<Configure>", self._on_trace_resize)

        # ── Bottom ──────────────────────────────────
        bottom = tk.Frame(self, bg=t["bg_primary"])
        bottom.pack(fill=tk.X, padx=0, pady=0)

        ttk.Button(
            bottom, text="生成报告",
            command=self._generate_report,
            style="Primary.TButton",
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            bottom, text="刷新", command=lambda: self.refresh(),
        ).pack(side=tk.RIGHT, padx=(4, 0))

        auto_var = tk.BooleanVar(value=True)
        self._auto_cb = ttk.Checkbutton(
            bottom, text="自动 (1秒)", variable=auto_var,
            command=lambda: self.set_auto_refresh(auto_var.get(), self),
        )
        self._auto_cb.pack(side=tk.RIGHT)

    def refresh(self):
        """Analyze current convergence state."""
        orch = self._get_orch()
        if orch is None:
            self._status_title.config(text="已断开", fg=self.theme["text_muted"])
            self._status_icon.config(text="--", fg=self.theme["text_muted"])
            return

        try:
            stats = orch.stats()
        except Exception:
            return

        t = self.theme
        dl = stats.get("description_length", {})
        fe = stats.get("free_energy", {})
        ce = stats.get("compression", {})
        comp = stats.get("complexity", {})
        is_converged = stats.get("is_converged", False)

        # ── Determine state ──────────────────────────
        trend = dl.get("trend", {})
        direction = trend.get("direction", "?")
        slope = trend.get("slope", 0)
        variance = trend.get("recent_variance", 0)

        efficiency = dl.get("efficiency", {})
        eff = efficiency.get("efficiency", 0)
        bits_saved = efficiency.get("bits_saved", 0)

        dfdt = fe.get("current_gradient", 0)
        rule_count = ce.get("rule_count", 0)

        # State classification
        if is_converged:
            state = "稳态"
            icon = "="
            color = t["accent_green"]
            detail = "系统已达到非平衡稳态，L_total 已稳定。"
        elif direction == "decreasing" and abs(slope) > 0.01:
            state = "压缩中"
            icon = "v"
            color = t["accent_blue"]
            detail = f"L_total 正在下降 (斜率={slope:.4f})。压缩处于活跃状态。"
        elif direction == "increasing" and abs(slope) > 0.01:
            state = "扩展中"
            icon = "^"
            color = t["accent_orange"]
            detail = f"L_total 正在上升。系统可能正在遇到新数据。"
        elif abs(slope) < 0.001 and variance < 0.01:
            state = "接近稳态"
            icon = "~"
            color = t["accent_yellow"]
            detail = "L_total 接近稳定。正在逼近稳态。"
        else:
            state = "动态"
            icon = "*"
            color = t["text_secondary"]
            detail = "系统处于动态非平衡状态。"

        self._status_title.config(text=state, fg=color)
        self._status_icon.config(text=icon, fg=color)
        self._status_detail.config(text=detail)

        # ── Update metrics ──────────────────────────
        self._metric_labels["slope"].config(
            text=f"{slope:.6f}", fg=t["accent_blue"] if slope < 0 else t["accent_red"])
        self._metric_labels["variance"].config(
            text=f"{variance:.6f}")
        self._metric_labels["dfdt"].config(
            text=f"{dfdt:.6f}")
        self._metric_labels["efficiency"].config(
            text=f"{eff * 100:.1f}%", fg=t["accent_green"] if eff > 0.1 else t["text_primary"])
        self._metric_labels["bits_saved"].config(
            text=f"{bits_saved:.1f}")
        self._metric_labels["rule_count"].config(
            text=str(rule_count))
        self._metric_labels["rule_growth"].config(
            text="--")
        self._metric_labels["time_to_converge"].config(
            text="--" if not is_converged else format_duration(stats.get("uptime_seconds", 0)))
        self._metric_labels["cycles"].config(
            text=str(dl.get("n_measurements", 0)))

        # ── Update convergence trace ────────────────
        latest_l = dl.get("latest_l_total")
        if latest_l is not None:
            self._convergence_history.append(latest_l)
            if len(self._convergence_history) > self._max_history:
                self._convergence_history = self._convergence_history[-self._max_history:]

        self._draw_trace()

    def _draw_trace(self):
        """Draw the convergence trace chart."""
        canvas = self._trace_canvas
        canvas.delete("all")

        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w < 10 or h < 10 or len(self._convergence_history) < 2:
            return

        t = self.theme
        m = {"top": 8, "right": 12, "bottom": 16, "left": 42}
        cw, ch = w - m["left"] - m["right"], h - m["top"] - m["bottom"]
        if cw <= 0 or ch <= 0:
            return

        vals = self._convergence_history
        vmin, vmax = min(vals), max(vals)
        if vmax - vmin < 0.001:
            vmax = vmin + 1.0

        def to_x(i):
            return m["left"] + (i / max(1, len(vals) - 1)) * cw

        def to_y(v):
            return m["top"] + ch - ((v - vmin) / (vmax - vmin)) * ch

        # Grid
        for gi in range(4):
            gy_val = vmin + (vmax - vmin) * gi / 3
            gy = to_y(gy_val)
            canvas.create_line(
                m["left"], gy, m["left"] + cw, gy,
                fill=t["divider"], dash=(2, 4))
            canvas.create_text(
                m["left"] - 4, gy,
                text=f"{gy_val:.1f}", anchor="e",
                fill=t["text_muted"], font=("Consolas", 7))

        # Convergence threshold line (horizontal line at last value)
        if len(vals) >= 10:
            threshold_y = to_y(vals[-1])
            canvas.create_line(
                m["left"], threshold_y, m["left"] + cw, threshold_y,
                fill=t["accent_yellow"], dash=(4, 2), width=1)
            canvas.create_text(
                m["left"] + cw, threshold_y - 8,
                text="参考", anchor="e",
                fill=t["accent_yellow"], font=("Segoe UI", 7))

        # L_total line
        points = []
        for i, v in enumerate(vals):
            points.extend([to_x(i), to_y(v)])
        if len(points) >= 4:
            canvas.create_line(
                *points, fill=t["accent_blue"], width=2,
                capstyle="round", joinstyle="round")

        if is_converged := len(vals) >= 5:
            recent = vals[-5:]
            if max(recent) - min(recent) < 0.05:
                # Shade convergence zone
                last_x = to_x(len(vals) - 1)
                conv_start_x = to_x(len(vals) - 6)
                canvas.create_rectangle(
                    conv_start_x, m["top"],
                    last_x, m["top"] + ch,
                    fill=t["accent_green"], stipple="gray25", outline="")

    def _on_trace_resize(self, event):
        self._draw_trace()

    def _generate_report(self):
        """Generate a text report of convergence analysis."""
        orch = self._get_orch()
        if orch is None:
            return

        try:
            stats = orch.stats()
        except Exception:
            return

        dl = stats.get("description_length", {})
        trend = dl.get("trend", {})
        efficiency = dl.get("efficiency", {})
        fe = stats.get("free_energy", {})
        ce = stats.get("compression", {})

        report = (
            "收敛分析报告\n"
            "===========================\n\n"
            f"Generated   : {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Uptime      : {format_duration(stats.get('uptime_seconds', 0))}\n"
            f"Converged   : {stats.get('is_converged', False)}\n\n"
            "--- L_total 指标 ---\n"
            f"Latest      : {dl.get('latest_l_total', 'N/A')}\n"
            f"L_model     : {dl.get('latest_l_model', 'N/A')}\n"
            f"L_data      : {dl.get('latest_l_data', 'N/A')}\n"
            f"Trend       : {trend.get('direction', 'N/A')}\n"
            f"Slope       : {trend.get('slope', 'N/A')}\n"
            f"Variance    : {trend.get('recent_variance', 'N/A')}\n\n"
            "--- 压缩 ---\n"
            f"Efficiency  : {efficiency.get('efficiency', 0) * 100:.1f}%\n"
            f"Bits Saved  : {efficiency.get('bits_saved', 0)}\n"
            f"Ratio       : {efficiency.get('compression_ratio', 0)}\n\n"
            "--- 自由能 ---\n"
            f"dF/dt       : {fe.get('current_gradient', 'N/A')}\n"
            f"Status      : {fe.get('status', 'N/A')}\n\n"
            "--- 规则库 ---\n"
            f"Rules       : {ce.get('rule_count', 'N/A')}\n"
            f"Model Ver   : {ce.get('model_version', 'N/A')}\n\n"
            "--- 结论 ---\n"
        )

        if stats.get('is_converged', False):
            report += "系统已收敛于非平衡稳态。\n"
        elif trend.get('direction') == 'decreasing':
            report += "系统仍处于压缩阶段。继续数据摄入。\n"
        else:
            report += "系统处于动态状态。需要进一步分析。\n"

        from tkinter import filedialog
        import os
        path = filedialog.asksaveasfilename(
            title="保存收敛报告",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile=f"convergence_report_{time.strftime('%Y%m%d_%H%M%S')}.txt",
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(report)
