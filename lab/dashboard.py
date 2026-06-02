"""
Rule_Endogeny · Lab Dashboard
Real-time monitoring dashboard showing L_total, L_model, L_data trends,
system throughput, and convergence status.
"""

import tkinter as tk
from tkinter import ttk
import time
import math

from .utils import (
    DARK_THEME, safe_float, format_duration,
    format_percentage, AutoRefreshMixin,
)


class Dashboard(ttk.Frame, AutoRefreshMixin):
    """Real-time system monitoring dashboard."""

    def __init__(self, parent, orchestrator_getter):
        ttk.Frame.__init__(self, parent, style="Dark.TFrame")
        AutoRefreshMixin.__init__(self)
        self._get_orch = orchestrator_getter
        self.theme = DARK_THEME

        self._history_l_total = []
        self._history_l_model = []
        self._history_l_data = []
        self._max_history = 120  # 2 minutes at 1s refresh

        self._build_ui()

    def _build_ui(self):
        t = self.theme

        # ── Header ──────────────────────────────────
        header_frame = tk.Frame(self, bg=t["bg_primary"])
        header_frame.pack(fill=tk.X, padx=0, pady=(0, 4))

        tk.Label(
            header_frame, text="实时监控仪表盘",
            font=("Segoe UI", 14, "bold"), fg=t["accent_blue"], bg=t["bg_primary"],
        ).pack(side=tk.LEFT)

        self._status_label = tk.Label(
            header_frame, text="● 未连接",
            font=("Segoe UI", 10), fg=t["text_muted"], bg=t["bg_primary"],
        )
        self._status_label.pack(side=tk.RIGHT)

        # ── Top row: KPI cards ──────────────────────
        kpi_frame = tk.Frame(self, bg=t["bg_primary"])
        kpi_frame.pack(fill=tk.X, padx=0, pady=(0, 8))

        self._kpi_frames = {}
        kpis = [
            ("l_total", "L_total", t["accent_blue"]),
            ("compression", "总压缩", t["accent_green"]),
            ("ticks", "Ticks", t["accent_yellow"]),
            ("rules", "规则数", t["text_secondary"]),
            ("uptime", "运行时间", t["accent_orange"]),
            ("top_op", "最优算子", t["text_primary"]),
        ]
        for key, label, color in kpis:
            card = tk.Frame(kpi_frame, bg=t["bg_secondary"],
                            highlightbackground=t["border"],
                            highlightthickness=1)
            card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 4))

            tk.Label(card, text=label,
                     font=("Segoe UI", 9), fg=t["text_secondary"],
                     bg=t["bg_secondary"]).pack(pady=(6, 0))

            value_lbl = tk.Label(
                card, text="--",
                font=("Segoe UI", 18, "bold"), fg=color, bg=t["bg_secondary"],
            )
            value_lbl.pack(pady=(0, 6))

            self._kpi_frames[key] = value_lbl

        # ── Chart canvas ────────────────────────────
        chart_container = tk.Frame(self, bg=t["bg_secondary"],
                                   highlightbackground=t["border"],
                                   highlightthickness=1)
        chart_container.pack(fill=tk.BOTH, expand=True, padx=0, pady=(0, 8))

        self._chart_canvas = tk.Canvas(
            chart_container,
            bg=t["bg_secondary"],
            highlightthickness=0,
            height=240,
        )
        self._chart_canvas.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

        # Legend
        legend_frame = tk.Frame(chart_container, bg=t["bg_secondary"])
        legend_frame.pack(fill=tk.X, padx=8, pady=(0, 4))

        for label, color in [
            ("L_total", t["accent_blue"]),
        ]:
            dot = tk.Canvas(legend_frame, width=10, height=10,
                            bg=t["bg_secondary"], highlightthickness=0)
            dot.pack(side=tk.LEFT, padx=(0, 4))
            dot.create_oval(2, 2, 8, 8, fill=color, outline="")
            tk.Label(legend_frame, text=label,
                     font=("Segoe UI", 9), fg=t["text_secondary"],
                     bg=t["bg_secondary"]).pack(side=tk.LEFT, padx=(0, 12))

        self._chart_canvas.bind("<Configure>", self._on_chart_resize)

        # ── Bottom: convergence status ──────────────
        bottom_frame = tk.Frame(self, bg=t["bg_primary"])
        bottom_frame.pack(fill=tk.X, padx=0, pady=0)

        self._converge_label = tk.Label(
            bottom_frame, text="收敛: --",
            font=("Segoe UI", 9, "bold"),
            fg=t["text_secondary"], bg=t["bg_primary"],
        )
        self._converge_label.pack(side=tk.LEFT)

        self._refresh_btn = ttk.Button(
            bottom_frame, text="刷新",
            command=lambda: self.refresh(),
            style="TButton",
        )
        self._refresh_btn.pack(side=tk.RIGHT, padx=(4, 0))

        auto_var = tk.BooleanVar(value=True)
        self._auto_cb = ttk.Checkbutton(
            bottom_frame, text="自动 (1秒)", variable=auto_var,
            command=lambda: self.set_auto_refresh(auto_var.get(), self),
        )
        self._auto_cb.pack(side=tk.RIGHT, padx=(8, 0))

    def refresh(self):
        """Pull latest stats and update display."""
        orch = self._get_orch()
        if orch is None:
            self._status_label.config(text="● 无协调器", fg=self.theme["text_muted"])
            return

        try:
            stats = orch.stats()
        except Exception:
            self._status_label.config(text="● 错误", fg=self.theme["accent_red"])
            return

        self._status_label.config(text="● 已连接", fg=self.theme["accent_green"])

        ce = stats.get("compression", {})
        dl = stats.get("description_length", {})
        op_weights = stats.get("operator_weights", {})

        # Update KPIs with v3 data
        self._kpi_frames["l_total"].config(
            text=f"{safe_float(stats.get('l_total_current', dl.get('latest_l_total')), 0):.2f}")
        self._kpi_frames["compression"].config(
            text=f"{safe_float(stats.get('total_compression', 0), 0):.2f}")
        self._kpi_frames["ticks"].config(
            text=str(stats.get("tick", stats.get("ticks", 0))))
        self._kpi_frames["rules"].config(
            text=str(stats.get("rules", 0)))
        self._kpi_frames["uptime"].config(
            text=format_duration(stats.get("uptime_seconds", stats.get("uptime", 0))))
        # Top operator by weight
        if op_weights:
            top_op = max(op_weights, key=op_weights.get)
            top_weight = op_weights[top_op]
            self._kpi_frames["top_op"].config(text=f"{top_op} ({top_weight:.2f})")
        else:
            self._kpi_frames["top_op"].config(text="--")

        # Update chart history
        l_total = safe_float(ce.get("l_total", dl.get("latest_l_total")), None)
        l_model = safe_float(ce.get("l_model", dl.get("latest_l_model")), None)
        l_data = safe_float(ce.get("l_data", dl.get("latest_l_data")), None)

        if l_total is not None:
            self._history_l_total.append(l_total)
            self._history_l_model.append(l_model)
            self._history_l_data.append(l_data)

            # Trim
            if len(self._history_l_total) > self._max_history:
                self._history_l_total = self._history_l_total[-self._max_history:]
                self._history_l_model = self._history_l_model[-self._max_history:]
                self._history_l_data = self._history_l_data[-self._max_history:]

        self._draw_chart()

        # Convergence status
        is_conv = stats.get("is_converged", False)
        trend = dl.get("trend", {})
        direction = trend.get("direction", "?")

        if is_conv:
            self._converge_label.config(
                text="收敛: 稳态",
                fg=self.theme["accent_green"])
        elif direction == "decreasing":
            self._converge_label.config(
                text="收敛: 压缩中",
                fg=self.theme["accent_blue"])
        elif direction == "increasing":
            self._converge_label.config(
                text="收敛: 扩展中",
                fg=self.theme["accent_orange"])
        else:
            self._converge_label.config(
                text="收敛: 稳定",
                fg=self.theme["text_secondary"])

    def _draw_chart(self):
        """Draw the trend chart on the canvas."""
        canvas = self._chart_canvas
        canvas.delete("all")

        w = canvas.winfo_width()
        h = canvas.winfo_height()

        if w < 10 or h < 10 or not self._history_l_total:
            return

        t = self.theme
        margin = {"top": 12, "right": 16, "bottom": 20, "left": 48}
        chart_w = w - margin["left"] - margin["right"]
        chart_h = h - margin["top"] - margin["bottom"]

        if chart_w <= 0 or chart_h <= 0:
            return

        # Compute Y range
        all_vals = self._history_l_total + self._history_l_model + self._history_l_data
        vmin, vmax = min(all_vals), max(all_vals)
        if vmax - vmin < 0.001:
            vmax = vmin + 1.0

        def to_x(i):
            return margin["left"] + (i / max(1, len(self._history_l_total) - 1)) * chart_w

        def to_y(v):
            return margin["top"] + chart_h - ((v - vmin) / (vmax - vmin)) * chart_h

        # Grid lines
        n_grid = 4
        for gi in range(n_grid):
            gy_val = vmin + (vmax - vmin) * gi / (n_grid - 1)
            gy = to_y(gy_val)
            canvas.create_line(
                margin["left"], gy, margin["left"] + chart_w, gy,
                fill=t["divider"], dash=(2, 4),
            )
            canvas.create_text(
                margin["left"] - 4, gy,
                text=f"{gy_val:.1f}",
                anchor="e", fill=t["text_muted"],
                font=("Consolas", 8),
            )

        # Draw lines
        def draw_line(data, color):
            if len(data) < 2:
                return
            points = []
            for i, v in enumerate(data):
                points.extend([to_x(i), to_y(v)])
            if len(points) >= 4:
                canvas.create_line(
                    *points,
                    fill=color,
                    width=2,
                    capstyle="round",
                    joinstyle="round",
                )

        draw_line(self._history_l_total, t["accent_blue"])
        draw_line(self._history_l_model, t["accent_green"])
        draw_line(self._history_l_data, t["accent_yellow"])

        # Axis labels
        canvas.create_text(
            margin["left"] + chart_w / 2,
            h - 2,
            text="时间",
            anchor="s", fill=t["text_muted"],
            font=("Segoe UI", 8),
        )

    def _on_chart_resize(self, event):
        """Redraw chart on resize."""
        self._draw_chart()

    def reset(self):
        """Clear all history."""
        self._history_l_total.clear()
        self._history_l_model.clear()
        self._history_l_data.clear()
        self._chart_canvas.delete("all")
