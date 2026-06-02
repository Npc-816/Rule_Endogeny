"""
Rule_Endogeny · Lab Main Entry Point
Interactive GUI laboratory for experiment monitoring and control.

Usage:
    python -m Rule_Endogeny.lab
    python -m Rule_Endogeny --lab
    python X:\\Rule_Endogeny\\lab\\main.py
"""

import tkinter as tk
from tkinter import ttk, messagebox
import sys
import os
import threading
import time

# Ensure project root is in path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from lab.dashboard import Dashboard
from lab.rule_browser import RuleBrowser
from lab.data_injector import DataInjector
from lab.control_panel import ControlPanel
from lab.log_viewer import LogViewer
from lab.convergence_analyzer import ConvergenceAnalyzer
from lab.data_exporter import DataExporter
from lab.utils import DARK_THEME, apply_dark_theme


class LabApplication(tk.Tk):
    """Main laboratory application window."""

    def __init__(self):
        super().__init__()

        self.title("规则内生 · 实验室 v1.0.0")
        self.geometry("1400x900")
        self.minsize(1024, 700)

        # Shared orchestrator reference
        self._orchestrator = None
        self._orchestrator_lock = threading.Lock()

        # Configure dark theme
        self.configure(bg=DARK_THEME["bg_primary"])
        self._setup_ttk_styles()
        apply_dark_theme(self)

        self._build_ui()

        # Auto-start orchestrator on launch
        self._auto_start_orchestrator()

        # Start auto-refresh pump
        self._auto_refresh_components()
        self._refresh_cycle()

        # Handle close
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_ttk_styles(self):
        """Configure ttk styles."""
        style = ttk.Style()
        style.theme_use("clam")

        t = DARK_THEME
        style.configure(
            "Dark.TFrame",
            background=t["bg_primary"],
        )
        style.configure(
            "TLabel",
            background=t["bg_primary"],
            foreground=t["text_primary"],
        )
        style.configure(
            "TButton",
            background=t["bg_tertiary"],
            foreground=t["text_primary"],
            borderwidth=1,
            relief="flat",
            padding=(8, 3),
        )
        style.map(
            "TButton",
            background=[
                ("active", t["accent_blue"]),
                ("pressed", t["accent_blue"]),
            ],
        )
        style.configure(
            "Primary.TButton",
            background=t["accent_blue"],
            foreground=t["bg_primary"],
            borderwidth=1,
            padding=(8, 3),
        )
        style.map(
            "Primary.TButton",
            background=[
                ("active", "#7daef0"),
            ],
        )
        style.configure(
            "Success.TButton",
            background=t["accent_green"],
            foreground=t["bg_primary"],
            borderwidth=1,
            padding=(8, 3),
        )
        style.configure(
            "Danger.TButton",
            background=t["accent_red"],
            foreground=t["bg_primary"],
            borderwidth=1,
            padding=(8, 3),
        )
        style.configure(
            "TNotebook",
            background=t["bg_primary"],
            borderwidth=0,
        )
        style.configure(
            "TNotebook.Tab",
            background=t["bg_secondary"],
            foreground=t["text_secondary"],
            padding=(12, 4),
            borderwidth=0,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", t["bg_primary"])],
            foreground=[("selected", t["accent_blue"])],
        )
        style.configure(
            "Treeview",
            background=t["bg_input"],
            foreground=t["text_primary"],
            fieldbackground=t["bg_input"],
            borderwidth=0,
            rowheight=26,
        )
        style.configure(
            "Treeview.Heading",
            background=t["bg_secondary"],
            foreground=t["text_secondary"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
        )
        style.map(
            "Treeview",
            background=[("selected", t["accent_blue"])],
            foreground=[("selected", t["bg_primary"])],
        )
        style.configure(
            "TCheckbutton",
            background=t["bg_primary"],
            foreground=t["text_secondary"],
        )
        style.map(
            "TCheckbutton",
            background=[("active", t["bg_primary"])],
        )

    def _build_ui(self):
        """Build the main UI layout."""
        t = DARK_THEME

        # ── Title bar ───────────────────────────────
        title_frame = tk.Frame(self, bg=t["bg_secondary"], height=44)
        title_frame.pack(fill=tk.X, side=tk.TOP)
        title_frame.pack_propagate(False)

        tk.Label(
            title_frame, text="  规则内生 · 实验室",
            font=("Segoe UI", 16, "bold"), fg=t["accent_blue"],
            bg=t["bg_secondary"],
        ).pack(side=tk.LEFT, pady=6)

        tk.Label(
            title_frame,
            text="非平衡稳态信息压缩系统  ",
            font=("Segoe UI", 9), fg=t["text_muted"],
            bg=t["bg_secondary"],
        ).pack(side=tk.RIGHT, pady=10)

        # ── Left sidebar ────────────────────────────
        sidebar = tk.Frame(self, bg=t["bg_secondary"], width=56)
        sidebar.pack(side=tk.LEFT, fill=tk.Y)
        sidebar.pack_propagate(False)

        nav_items = [
            ("仪表盘", "仪", self._show_dashboard),
            ("规则库", "规", self._show_rule_browser),
            ("注入器", "注", self._show_injector),
            ("控制", "控", self._show_control),
            ("日志", "日", self._show_log),
            ("收敛", "敛", self._show_convergence),
            ("导出", "导", self._show_export),
        ]

        self._nav_buttons = {}
        for label, short, cmd in nav_items:
            btn = tk.Button(
                sidebar, text=f" {short}",
                font=("Segoe UI", 11, "bold"),
                fg=t["text_muted"], bg=t["bg_secondary"],
                activebackground=t["bg_tertiary"],
                activeforeground=t["accent_blue"],
                relief="flat", bd=0,
                command=cmd,
                width=3, height=2,
                cursor="hand2",
            )
            btn.pack(pady=(4, 0), padx=4)
            self._nav_buttons[label] = btn

        # Separator
        tk.Frame(sidebar, bg=t["divider"], height=1, width=36).pack(pady=8)

        # Help button
        tk.Button(
            sidebar, text="?",
            font=("Segoe UI", 12, "bold"),
            fg=t["text_muted"], bg=t["bg_secondary"],
            activebackground=t["bg_tertiary"],
            activeforeground=t["accent_blue"],
            relief="flat", bd=0,
            command=self._show_help,
            width=3, height=2,
            cursor="hand2",
        ).pack(side=tk.BOTTOM, pady=(0, 8))

        # ── Main content area ───────────────────────
        self._content = tk.Frame(self, bg=t["bg_primary"])
        self._content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # ── Create all panels ───────────────────────
        self._panels = {}

        self._panels["dashboard"] = Dashboard(self._content, self._get_orch)
        self._panels["rule_browser"] = RuleBrowser(self._content, self._get_orch)
        self._panels["injector"] = DataInjector(self._content, self._get_orch)
        self._panels["control"] = ControlPanel(self._content, self._get_orch, self._set_orch)
        self._panels["log"] = LogViewer(self._content, self._get_orch)
        self._panels["convergence"] = ConvergenceAnalyzer(self._content, self._get_orch)
        self._panels["export"] = DataExporter(self._content, self._get_orch)

        # Show default panel
        self._show_dashboard()

    def _get_orch(self):
        """Thread-safe orchestrator getter."""
        with self._orchestrator_lock:
            return self._orchestrator

    def _set_orch(self, orch):
        """Thread-safe orchestrator setter."""
        with self._orchestrator_lock:
            self._orchestrator = orch

    def _auto_start_orchestrator(self):
        """Start the orchestrator automatically when the lab opens."""
        try:
            from core.orchestrator import RuleEndogenyOrchestrator
            orch = RuleEndogenyOrchestrator(
                data_dir=os.path.join(PROJECT_ROOT, "data"),
                config={"autonomous": True},
            )
            orch.start()
            self._set_orch(orch)
        except Exception:
            pass  # Silent fail — user can start manually from Control panel

    # ── Navigation ──────────────────────────────────

    def _switch_panel(self, name: str, btn_name: str):
        """Switch to a specific panel."""
        t = DARK_THEME

        # Reset all button styles
        for key, btn in self._nav_buttons.items():
            if key == btn_name:
                btn.config(fg=t["accent_blue"], bg=t["bg_tertiary"])
            else:
                btn.config(fg=t["text_muted"], bg=t["bg_secondary"])

        # Show selected panel
        for key, panel in self._panels.items():
            if key == name:
                panel.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
            else:
                panel.pack_forget()

        self._active_panel = name

    def _show_dashboard(self):
        self._switch_panel("dashboard", "Dashboard")

    def _show_rule_browser(self):
        self._switch_panel("rule_browser", "Rule Base")

    def _show_injector(self):
        self._switch_panel("injector", "Injector")

    def _show_control(self):
        self._switch_panel("control", "Control")

    def _show_log(self):
        self._switch_panel("log", "Log")

    def _show_convergence(self):
        self._switch_panel("convergence", "Converge")

    def _show_export(self):
        self._switch_panel("export", "Export")

    def _show_help(self):
        """Show help dialog."""
        help_text = (
            "Rule_Endogeny · Lab v1.0.0\n"
            "Non-equilibrium Steady-State Information Compression System\n\n"
            "原理\n"
            "  L_total = L(model) + L(data|model)\n"
            "  系统通过压缩最小化 L_total。\n\n"
            "面板\n"
            "  D - 仪表盘   : 实时 L_total/L_model/L_data 趋势\n"
            "  R - 规则库   : 浏览压缩规则及其置信度\n"
            "  I - 注入器   : 手动、文件或流数据注入\n"
            "  C - 控制     : 启停/重置，调整 KL/压缩参数\n"
            "  L - 日志     : 实时决策日志（KL、压缩决策）\n"
            "  V - 收敛     : 自动收敛检测与分析\n"
            "  E - 导出     : 导出规则、统计、报告 (JSON/CSV/HTML)\n\n"
            "快速开始\n"
            "  1. 前往控制面板 → 启动协调器\n"
            "  2. 前往注入器 → 输入数据或运行演示\n"
            "  3. 观察仪表盘上的 L_total 趋势\n"
            "  4. 查看规则库中的新出现规则\n"
            "  5. 检查收敛面板的稳态检测\n\n"
            "键盘快捷键\n"
            "  Alt+1..7 : 切换面板\n"
            "  Ctrl+R   : 手动刷新\n"
            "  Esc      : 停止数据流 / 重置焦点\n"
        )

        dialog = tk.Toplevel(self)
        dialog.title("帮助")
        dialog.geometry("480x520")
        dialog.configure(bg=DARK_THEME["bg_secondary"])
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()

        text = tk.Text(
            dialog,
            bg=DARK_THEME["bg_secondary"],
            fg=DARK_THEME["text_primary"],
            font=("Consolas", 10),
            relief="flat",
            borderwidth=0,
            wrap=tk.WORD,
        )
        text.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)
        text.insert("1.0", help_text)
        text.configure(state="disabled")

        ttk.Button(
            dialog, text="关闭",
            command=dialog.destroy,
        ).pack(pady=(0, 12))

    # ── Auto-refresh pump ──────────────────────────

    def _auto_refresh_components(self):
        """Register components for auto-refresh."""
        # Components that have AutoRefreshMixin
        self._refreshable = [
            self._panels["dashboard"],
            self._panels["rule_browser"],
            self._panels["control"],
            self._panels["log"],
            self._panels["convergence"],
        ]

    def _refresh_cycle(self):
        """Core refresh loop."""
        for comp in self._refreshable:
            try:
                if hasattr(comp, "_auto_refresh") and comp._auto_refresh:
                    comp.refresh()
            except Exception:
                pass
        self.after(1000, self._refresh_cycle)

    # ── Keyboard shortcuts ──────────────────────────

    def _setup_keybindings(self):
        """Setup keyboard shortcuts."""
        self.bind("<Alt-Key-1>", lambda e: self._show_dashboard())
        self.bind("<Alt-Key-2>", lambda e: self._show_rule_browser())
        self.bind("<Alt-Key-3>", lambda e: self._show_injector())
        self.bind("<Alt-Key-4>", lambda e: self._show_control())
        self.bind("<Alt-Key-5>", lambda e: self._show_log())
        self.bind("<Alt-Key-6>", lambda e: self._show_convergence())
        self.bind("<Alt-Key-7>", lambda e: self._show_export())
        self.bind("<Control-r>", lambda e: self._force_refresh())

    def _force_refresh(self):
        """Manually refresh all components."""
        for comp in self._refreshable:
            try:
                comp.refresh()
            except Exception:
                pass

    def _on_close(self):
        """Handle window close."""
        orch = self._get_orch()
        if orch:
            try:
                orch.stop()
                orch.save_state()
            except Exception:
                pass

        self.destroy()


def main():
    """Launch the lab GUI application."""
    app = LabApplication()
    app._setup_keybindings()
    app.mainloop()


if __name__ == "__main__":
    main()
