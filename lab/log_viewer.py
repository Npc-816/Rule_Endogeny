"""
Rule_Endogeny · Lab Log Viewer
Real-time operator trace viewer showing compression decisions,
delta-L, and operator success/failure trails.
"""

import tkinter as tk
from tkinter import ttk
import time

from .utils import DARK_THEME, AutoRefreshMixin


class LogViewer(ttk.Frame, AutoRefreshMixin):
    """Real-time decision log viewer with filtering and search."""

    def __init__(self, parent, orchestrator_getter):
        ttk.Frame.__init__(self, parent, style="Dark.TFrame")
        AutoRefreshMixin.__init__(self)
        self._get_orch = orchestrator_getter
        self.theme = DARK_THEME
        self._last_log_id = 0

        self._build_ui()

    def _build_ui(self):
        t = self.theme

        # ── Header ──────────────────────────────────
        header_frame = tk.Frame(self, bg=t["bg_primary"])
        header_frame.pack(fill=tk.X, padx=0, pady=(0, 4))

        tk.Label(
            header_frame, text="决策日志查看器",
            font=("Segoe UI", 14, "bold"), fg=t["accent_blue"], bg=t["bg_primary"],
        ).pack(side=tk.LEFT)

        self._log_count_lbl = tk.Label(
            header_frame, text="0 条记录",
            font=("Segoe UI", 10), fg=t["text_secondary"], bg=t["bg_primary"],
        )
        self._log_count_lbl.pack(side=tk.RIGHT)

        # ── Filter toolbar ──────────────────────────
        toolbar = tk.Frame(self, bg=t["bg_primary"])
        toolbar.pack(fill=tk.X, padx=0, pady=(0, 4))

        tk.Label(toolbar, text="操作:",
                 font=("Segoe UI", 9), fg=t["text_secondary"],
                 bg=t["bg_primary"]).pack(side=tk.LEFT)

        self._action_filter = tk.StringVar(value="all")
        action_cb = ttk.Combobox(
            toolbar, textvariable=self._action_filter, width=14,
            values=["全部", "induce", "compose", "dissolve", "resolve"],
            state="readonly",
        )
        action_cb.pack(side=tk.LEFT, padx=(4, 12))
        action_cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())

        tk.Label(toolbar, text="搜索:",
                 font=("Segoe UI", 9), fg=t["text_secondary"],
                 bg=t["bg_primary"]).pack(side=tk.LEFT)

        self._search_var = tk.StringVar()
        search_entry = tk.Entry(
            toolbar, textvariable=self._search_var,
            bg=t["bg_input"], fg=t["text_primary"],
            relief="solid", borderwidth=1,
            font=("Segoe UI", 9), width=20,
        )
        search_entry.pack(side=tk.LEFT, padx=(4, 0), fill=tk.X, expand=True)

        self._search_var.trace("w", lambda *a: self._apply_search())

        # ── Treeview ────────────────────────────────
        list_frame = tk.Frame(self, bg=t["bg_input"])
        list_frame.pack(fill=tk.BOTH, expand=True, padx=0, pady=0)

        columns = ("id", "time", "operator", "delta", "surprise", "preview")
        self._tree = ttk.Treeview(
            list_frame, columns=columns, show="headings",
            selectmode="browse",
        )

        self._tree.heading("id", text="编号", anchor="e")
        self._tree.heading("time", text="时间", anchor="w")
        self._tree.heading("operator", text="算子", anchor="w")
        self._tree.heading("delta", text="ΔL", anchor="e")
        self._tree.heading("surprise", text="惊奇", anchor="e")
        self._tree.heading("preview", text="摘要", anchor="w")

        self._tree.column("id", width=40, minwidth=35, anchor="e")
        self._tree.column("time", width=70, minwidth=60)
        self._tree.column("operator", width=90, minwidth=80)
        self._tree.column("delta", width=80, minwidth=60, anchor="e")
        self._tree.column("surprise", width=60, minwidth=50, anchor="e")
        self._tree.column("preview", width=250, minwidth=120)

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scrollbar.set)

        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._tree.bind("<<TreeviewSelect>>", self._on_log_select)

        # ── Detail panel ────────────────────────────
        self._detail_frame = tk.Frame(self, bg=t["bg_secondary"],
                                      highlightbackground=t["border"],
                                      highlightthickness=1)
        self._detail_frame.pack(fill=tk.X, padx=0, pady=(4, 0))

        self._detail_text = tk.Text(
            self._detail_frame, height=6,
            bg=t["bg_secondary"], fg=t["text_primary"],
            font=("Consolas", 9), relief="flat", borderwidth=0,
            wrap=tk.WORD,
        )
        self._detail_text.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self._detail_text.insert("1.0", "选择一条日志记录查看详情...")
        self._detail_text.configure(state="disabled")

        # ── Bottom bar ──────────────────────────────
        bottom = tk.Frame(self, bg=t["bg_primary"])
        bottom.pack(fill=tk.X, padx=0, pady=(4, 0))

        ttk.Button(
            bottom, text="导出日志",
            command=self._export_log,
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            bottom, text="清除显示",
            command=self._clear_display,
        ).pack(side=tk.LEFT)

        self._refresh_btn = ttk.Button(
            bottom, text="刷新", command=lambda: self.refresh(),
        )
        self._refresh_btn.pack(side=tk.RIGHT, padx=(4, 0))

        auto_var = tk.BooleanVar(value=True)
        self._auto_cb = ttk.Checkbutton(
            bottom, text="自动 (1秒)", variable=auto_var,
            command=lambda: self.set_auto_refresh(auto_var.get(), self),
        )
        self._auto_cb.pack(side=tk.RIGHT)

    def _on_log_select(self, event):
        """Show full log entry details on selection."""
        selection = self._tree.selection()
        if not selection:
            return

        values = self._tree.item(selection[0], "values")
        if not values or len(values) < 6:
            return

        detail = (
            f"# 算子追踪 #{values[0]}\n"
            f"{'=' * 50}\n"
            f"时间  : {values[1]}\n"
            f"算子  : {values[2]}\n"
            f"ΔL    : {values[3]}\n"
            f"惊奇  : {values[4]}\n"
            f"摘要  : {values[5]}\n"
        )

        # Try to get full audit entry
        orch = self._get_orch()
        if orch:
            try:
                logs = orch.get_audit_log(n=100)
                log_id = int(values[0])
                for entry in reversed(logs):
                    if entry.get("id") == log_id:
                        detail += f"\n--- Full Entry ---\n"
                        for k, v in entry.items():
                            if k not in ("id", "timestamp"):
                                detail += f"{k}: {v}\n"
                        break
            except Exception:
                pass

        self._detail_text.configure(state="normal")
        self._detail_text.delete("1.0", tk.END)
        self._detail_text.insert("1.0", detail)
        self._detail_text.configure(state="disabled")

    def _apply_search(self):
        """Filter treeview based on search text."""
        if not hasattr(self, '_tree'):
            return
        search = self._search_var.get().lower()
        for item in self._tree.get_children():
            if not search:
                self._tree.reattach(item, "", "end")
                continue
            values = self._tree.item(item, "values")
            text = " ".join(str(v).lower() for v in values)
            if search in text:
                self._tree.reattach(item, "", "end")
            else:
                self._tree.detach(item)

    def refresh(self):
        """Reload audit log from orchestrator."""
        orch = self._get_orch()
        if orch is None:
            self._log_count_lbl.config(text="无协调器")
            return

        try:
            logs = orch.get_audit_log(n=200)
        except Exception:
            logs = []

        self._log_count_lbl.config(text=f"{len(logs)} entries")

        action_filter = self._action_filter.get()

        # Check if there are new entries
        if logs and logs[-1].get("id", 0) == self._last_log_id and len(logs) <= len(self._tree.get_children()):
            return  # No new entries

        # Clear and repopulate
        for item in self._tree.get_children():
            self._tree.delete(item)

        if not logs:
            return

        t = self.theme
        for entry in logs:
            action = entry.get("action", "?")
            if action_filter != "all" and action != action_filter:
                continue

            log_id = entry.get("id", 0)
            ts = time.strftime("%H:%M:%S",
                               time.localtime(entry.get("timestamp", 0)))
            delta_l = entry.get("delta", 0)
            delta_str = f"{delta_l:+.4f}" if delta_l else "0.0000"
            surprise = f"{entry.get('surprise', 0):.2f}" if entry.get('surprise') else "0.00"
            preview = entry.get("preview", str(entry.get("symbols", ""))[:80])

            # Color tag by acceptance
            tag = "reject"
            if entry.get("accepted"):
                tag = "compress"
            elif action is None:
                tag = "keep"

            self._tree.insert(
                "", "end",
                values=(log_id, ts, action, delta_str, surprise, preview),
                tags=(tag,),
            )

        # Color coding
        self._tree.tag_configure("compress", foreground=t["accent_green"])
        self._tree.tag_configure("reject", foreground=t["accent_red"])
        self._tree.tag_configure("keep", foreground=t["text_secondary"])

        # Auto-scroll to newest
        children = self._tree.get_children()
        if children:
            self._tree.see(children[-1])

        if logs:
            self._last_log_id = logs[-1].get("id", 0)

    def _export_log(self):
        """Export log entries to a text file."""
        from tkinter import filedialog
        import json

        orch = self._get_orch()
        if orch is None:
            return

        path = filedialog.asksaveasfilename(
            title="导出日志",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("Text files", "*.txt")],
        )
        if not path:
            return

        try:
            logs = orch.get_audit_log(n=1000)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(logs, f, ensure_ascii=False, indent=2, default=str)
        except Exception as e:
            self._detail_text.configure(state="normal")
            self._detail_text.insert("end", f"\n导出失败: {e}\n")
            self._detail_text.configure(state="disabled")

    def _clear_display(self):
        """Clear the treeview display."""
        for item in self._tree.get_children():
            self._tree.delete(item)
        self._last_log_id = 0
