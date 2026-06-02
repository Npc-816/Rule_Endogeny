"""
Rule_Endogeny · Lab Control Panel
Experiment control console: start/stop/pause/reset experiment,
adjust parameters (KL threshold, compression threshold, etc.).
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading

from .utils import DARK_THEME, AutoRefreshMixin


class ControlPanel(ttk.Frame, AutoRefreshMixin):
    """Experiment control and parameter tuning panel."""

    def __init__(self, parent, orchestrator_getter, orchestrator_setter=None):
        ttk.Frame.__init__(self, parent, style="Dark.TFrame")
        AutoRefreshMixin.__init__(self)
        self._get_orch = orchestrator_getter
        self._set_orch = orchestrator_setter
        self.theme = DARK_THEME

        self._orch_created = False
        self._config = {}

        self._build_ui()

    def _build_ui(self):
        t = self.theme

        # ── Main container with scroll ──────────────
        canvas = tk.Canvas(self, bg=t["bg_primary"], highlightthickness=0)
        scrollbar = tk.Scrollbar(self, orient="vertical", command=canvas.yview)

        self._scroll_frame = tk.Frame(canvas, bg=t["bg_primary"])
        self._scroll_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=self._scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        sf = self._scroll_frame

        # ── Section: Orchestrator Lifecycle ──────────
        self._section_label(sf, "协调器生命周期", 0)
        lf = tk.LabelFrame(sf, text="", bg=t["bg_primary"],
                           fg=t["text_secondary"], relief="solid", borderwidth=1)
        lf.pack(fill=tk.X, padx=8, pady=(4, 8))

        btn_row = tk.Frame(lf, bg=t["bg_primary"])
        btn_row.pack(fill=tk.X, padx=8, pady=8)

        self._start_btn = ttk.Button(
            btn_row, text="启动协调器",
            command=self._start_orch,
            style="Success.TButton",
        )
        self._start_btn.pack(side=tk.LEFT, padx=(0, 4))

        self._stop_btn = ttk.Button(
            btn_row, text="停止",
            command=self._stop_orch,
            state="disabled",
        )
        self._stop_btn.pack(side=tk.LEFT, padx=(0, 4))

        self._reset_btn = ttk.Button(
            btn_row, text="重置系统",
            command=self._reset_orch,
            style="Danger.TButton",
            state="disabled",
        )
        self._reset_btn.pack(side=tk.LEFT)

        self._orch_status = tk.Label(
            lf, text="状态: 未启动",
            font=("Segoe UI", 9, "bold"), fg=t["text_muted"],
            bg=t["bg_primary"],
        )
        self._orch_status.pack(anchor="w", padx=8, pady=(0, 8))

        # ── Section: Parameter Tuning ───────────────
        self._section_label(sf, "参数调优", 1)
        pf = tk.LabelFrame(sf, text="", bg=t["bg_primary"],
                           fg=t["text_secondary"], relief="solid", borderwidth=1)
        pf.pack(fill=tk.X, padx=8, pady=(4, 8))

        self._param_widgets = {}
        params = [
            ("kl_threshold", "KL 阈值", 0.01, 2.0, 0.01,
             "当 KL(P||Q) < 阈值时拒绝数据"),
            ("compression_threshold", "压缩阈值", 0.001, 1.0, 0.001,
             "接受规则所需的最小 L_total 改进量"),
            ("batch_interval", "批处理间隔 (秒)", 5.0, 600.0, 5.0,
             "计划批量压缩之间的秒数"),
            ("batch_buffer_trigger", "批缓冲触发量", 10, 1000, 10,
             "触发批处理的数据缓冲区大小"),
            ("compression_window", "压缩窗口", 10, 1000, 10,
             "数据缓冲区窗口大小"),
            ("kl_window", "KL 窗口", 10, 200, 5,
             "KL 历史窗口大小"),
            ("fe_convergence_threshold", "FE 收敛阈值", 0.0001, 0.1, 0.0001,
             "|dF/dt| < 阈值 → 已收敛"),
        ]

        for i, (key, label, vmin, vmax, step, tooltip) in enumerate(params):
            row = tk.Frame(pf, bg=t["bg_primary"])
            row.pack(fill=tk.X, padx=8, pady=2)

            tk.Label(row, text=label,
                     font=("Segoe UI", 9), fg=t["text_secondary"],
                     bg=t["bg_primary"], width=26, anchor="w").pack(side=tk.LEFT)

            val_var = tk.StringVar()
            entry = tk.Entry(
                row, textvariable=val_var, width=10,
                bg=t["bg_input"], fg=t["text_primary"],
                relief="solid", borderwidth=1,
                font=("Consolas", 10),
            )
            entry.pack(side=tk.LEFT, padx=(4, 2))

            # Info tooltip
            info_lbl = tk.Label(
                row, text="?",
                font=("Segoe UI", 8, "bold"), fg=t["text_muted"],
                bg=t["bg_primary"],
            )
            info_lbl.pack(side=tk.LEFT, padx=(0, 8))

            self._param_widgets[key] = {"var": val_var, "entry": entry,
                                        "label": label, "tooltip": tooltip,
                                        "info": info_lbl}

        ttk.Button(
            pf, text="应用参数",
            command=self._apply_params,
            style="Primary.TButton",
        ).pack(anchor="e", padx=8, pady=(4, 8))

        # ── Section: Quick Actions ──────────────────
        self._section_label(sf, "快捷操作", 2)
        qf = tk.LabelFrame(sf, text="", bg=t["bg_primary"],
                           fg=t["text_secondary"], relief="solid", borderwidth=1)
        qf.pack(fill=tk.X, padx=8, pady=(4, 8))

        act_row1 = tk.Frame(qf, bg=t["bg_primary"])
        act_row1.pack(fill=tk.X, padx=8, pady=(8, 4))

        ttk.Button(
            act_row1, text="强制批量压缩",
            command=self._force_batch,
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            act_row1, text="保存状态",
            command=self._save_state,
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            act_row1, text="加载状态",
            command=self._load_state,
        ).pack(side=tk.LEFT)

        act_row2 = tk.Frame(qf, bg=t["bg_primary"])
        act_row2.pack(fill=tk.X, padx=8, pady=(2, 8))

        ttk.Button(
            act_row2, text="运行演示数据",
            command=self._run_demo,
            style="Primary.TButton",
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            act_row2, text="挖掘模式",
            command=self._mine_patterns,
        ).pack(side=tk.LEFT)

        self._quick_status = tk.Label(
            qf, text="",
            font=("Segoe UI", 9), fg=t["text_secondary"],
            bg=t["bg_primary"],
        )
        self._quick_status.pack(anchor="w", padx=8, pady=(0, 8))

        # ── System State ────────────────────────────
        self._section_label(sf, "系统状态", 3)
        sf2 = tk.LabelFrame(sf, text="", bg=t["bg_primary"],
                            fg=t["text_secondary"], relief="solid", borderwidth=1)
        sf2.pack(fill=tk.X, padx=8, pady=(4, 8))

        self._state_text = tk.Text(
            sf2, height=8,
            bg=t["bg_input"], fg=t["text_primary"],
            font=("Consolas", 9), relief="flat", borderwidth=0,
            wrap=tk.WORD,
        )
        self._state_text.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self._state_text.insert("1.0", "启动协调器以查看系统状态...")
        self._state_text.configure(state="disabled")

    def _section_label(self, parent, text, idx):
        t = self.theme
        tk.Label(
            parent,
            text=f"  {text}",
            font=("Segoe UI", 10, "bold"), fg=t["accent_blue"],
            bg=t["bg_primary"], anchor="w",
        ).pack(fill=tk.X, padx=0, pady=(12 if idx > 0 else 0, 2))

    # ── Orchestrator lifecycle ─────────────────────

    def _start_orch(self):
        """Start the orchestrator."""
        from core.orchestrator import RuleEndogenyOrchestrator
        from config import DEFAULT_CONFIG

        config = dict(DEFAULT_CONFIG)
        config["data_dir"] = "X:\\Rule_Endogeny\\data"

        orch = RuleEndogenyOrchestrator(
            data_dir=config["data_dir"],
            config=config,
        )
        orch.start()
        self._config = config
        self._orch_created = True

        if self._set_orch:
            self._set_orch(orch)

        # Update button states
        self._start_btn.config(state="disabled")
        self._stop_btn.config(state="normal")
        self._reset_btn.config(state="normal")

        self._orch_status.config(
            text="状态: 运行中",
            fg=self.theme["accent_green"],
        )

        # Load current config into parameter widgets
        self._load_params_from_config(config)

    def _stop_orch(self):
        """Stop the orchestrator."""
        orch = self._get_orch()
        if orch:
            orch.stop()
            orch.save_state()

        if self._set_orch:
            self._set_orch(None)

        self._start_btn.config(state="normal")
        self._stop_btn.config(state="disabled")
        self._reset_btn.config(state="disabled")

        self._orch_status.config(
            text="状态: 已停止",
            fg=self.theme["accent_red"],
        )

    def _reset_orch(self):
        """Reset the entire system."""
        if not messagebox.askyesno(
            "确认重置",
            "这将重置全部系统状态（规则、历史、统计）。\n\n"
            "此操作不可撤销。是否继续？",
        ):
            return

        orch = self._get_orch()
        if orch:
            orch.reset()

        self._quick_status.config(
            text="系统重置完成。",
            fg=self.theme["accent_yellow"],
        )

    def _load_params_from_config(self, config: dict):
        """Load config values into parameter widgets."""
        for key, w in self._param_widgets.items():
            w["var"].set(str(config.get(key, "")))

    def _apply_params(self):
        """Apply parameter changes to the running orchestrator."""
        orch = self._get_orch()
        if orch is None:
            messagebox.showwarning("无协调器",
                                   "请在应用参数前启动协调器。")
            return

        for key, w in self._param_widgets.items():
            val_str = w["var"].get().strip()
            if not val_str:
                continue
            try:
                val = float(val_str)
                orch.config[key] = val
            except ValueError:
                messagebox.showerror("无效值",
                                     f"'{val_str}' is not a valid number for {w['label']}.")
                return

        self._quick_status.config(
            text="参数已记录（需重启生效）。",
            fg=self.theme["accent_green"],
        )

    # ── Quick Actions ───────────────────────────────

    def _force_batch(self):
        """Force a batch compression cycle (removed in v3)."""
        self._quick_status.config(
            text="v3 引擎无批量压缩（已移除）",
            fg=self.theme["text_secondary"],
        )

    def _save_state(self):
        """Save system state."""
        orch = self._get_orch()
        if orch is None:
            return
        orch.save_state()
        self._quick_status.config(
            text="状态已保存至 data/system_state.json",
            fg=self.theme["accent_green"],
        )

    def _load_state(self):
        """Load system state."""
        messagebox.showinfo("加载状态",
                            "状态加载在协调器启动时自动从磁盘完成。")

    def _run_demo(self):
        """Run demo data injection."""
        orch = self._get_orch()
        if orch is None:
            messagebox.showwarning("无协调器",
                                   "请先启动协调器。")
            return

        def _demo_thread():
            sample_data = [
                "system startup completed",
                "module A loaded successfully",
                "module B loaded successfully",
                "system startup completed",
                "module A loaded successfully",
                "connection established to database",
                "query executed in 12ms",
                "system startup completed",
                "module C loaded successfully",
                "connection established to database",
                "batch processing started",
                "query executed in 8ms",
                "batch processing completed",
                "system startup completed",
                "new pattern detected: periodic heartbeat",
            ]
            for item in sample_data:
                if not self._get_orch():
                    break
                orch.ingest({"content": item, "source": "demo"})

            self.after(0, lambda: self._quick_status.config(
                text=f"演示完成: 已注入 {len(sample_data)} 条数据。",
                fg=self.theme["accent_green"],
            ))

        threading.Thread(target=_demo_thread, daemon=True).start()
        self._quick_status.config(
            text="演示运行中...",
            fg=self.theme["accent_blue"],
        )

    def _mine_patterns(self):
        """Trigger pattern mining (removed in v3)."""
        self._quick_status.config(
            text="v3 引擎无模式挖掘（已移除）",
            fg=self.theme["text_secondary"],
        )

    def refresh(self):
        """Update system state display (v3 surprise-driven self-reference)."""
        orch = self._get_orch()
        if orch is None:
            return

        try:
            state = orch.get_state()
        except Exception:
            return

        text = (
            f"System State ({state.get('uptime', 0):.0f}s uptime)\n"
            f"{'=' * 45}\n"
            f"Tick       : {state.get('tick', 0)}\n"
            f"Surprise   : {state.get('top_surprise', 0):.3f} "
            f"({state.get('surprise_regions', 0)} regions)\n"
            f"L_total    : {state.get('l_total', 0):.4f}\n"
            f"Nodes      : {state.get('node_count', 0)}\n"
            f"Relations  : {state.get('relation_count', 0)}\n"
            f"Rules      : {state.get('rule_count', 0)}\n"
            f"Compression: {state.get('total_compression', 0):.4f}\n"
            f"Processed  : {state.get('items_processed', 0)}\n"
            f"Accepted   : {state.get('items_accepted', 0)}\n"
            f"Rejected   : {state.get('items_rejected', 0)}\n"
        )

        self._state_text.configure(state="normal")
        self._state_text.delete("1.0", tk.END)
        self._state_text.insert("1.0", text)
        self._state_text.configure(state="disabled")

        # Sync button states with actual orchestrator state
        is_running = getattr(orch, '_running', False)
        self._start_btn.config(state="disabled" if is_running else "normal")
        self._stop_btn.config(state="normal" if is_running else "disabled")
        self._reset_btn.config(state="normal" if is_running else "disabled")

        # Update orch status
        self._orch_status.config(
            text="状态: 运行中" if is_running else "状态: 已停止",
            fg=self.theme["accent_green"] if is_running else self.theme["accent_red"],
        )

    def stop(self):
        """Clean up on shutdown."""
        pass
