"""
Rule_Endogeny · Lab Rule Browser
Interactive rule base browser showing current rules,
their confidence, complexity, and usage statistics.
"""

import tkinter as tk
from tkinter import ttk
from typing import Optional

from .utils import DARK_THEME, AutoRefreshMixin


class RuleBrowser(ttk.Frame, AutoRefreshMixin):
    """Browse and inspect the compressed rule base."""

    def __init__(self, parent, orchestrator_getter):
        ttk.Frame.__init__(self, parent, style="Dark.TFrame")
        AutoRefreshMixin.__init__(self)
        self._get_orch = orchestrator_getter
        self.theme = DARK_THEME

        self._build_ui()

    def _build_ui(self):
        t = self.theme

        # ── Header ──────────────────────────────────
        header_frame = tk.Frame(self, bg=t["bg_primary"])
        header_frame.pack(fill=tk.X, padx=0, pady=(0, 4))

        tk.Label(
            header_frame, text="规则库浏览器",
            font=("Segoe UI", 14, "bold"), fg=t["accent_blue"], bg=t["bg_primary"],
        ).pack(side=tk.LEFT)

        self._rule_count_lbl = tk.Label(
            header_frame, text="0 条规则",
            font=("Segoe UI", 10), fg=t["text_secondary"], bg=t["bg_primary"],
        )
        self._rule_count_lbl.pack(side=tk.RIGHT)

        # ── Toolbar ─────────────────────────────────
        toolbar = tk.Frame(self, bg=t["bg_primary"])
        toolbar.pack(fill=tk.X, padx=0, pady=(0, 4))

        self._search_var = tk.StringVar()
        self._search_var.trace("w", lambda *a: self._apply_filter())

        search_entry = tk.Entry(
            toolbar, textvariable=self._search_var,
            bg=t["bg_input"], fg=t["text_primary"],
            insertbackground=t["text_primary"],
            relief="solid", borderwidth=1,
            font=("Segoe UI", 10),
        )
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=2)

        # Placeholder
        self._search_placeholder = True
        search_entry.insert(0, "搜索规则...")
        search_entry.config(fg=t["text_muted"])
        search_entry.bind("<FocusIn>", self._on_search_focus_in)
        search_entry.bind("<FocusOut>", self._on_search_focus_out)

        sort_var = tk.StringVar(value="confidence")
        sort_cb = ttk.Combobox(
            toolbar, textvariable=sort_var, width=14,
            values=["置信度", "压缩收益", "元层", "符号数"],
            state="readonly",
        )
        sort_cb.pack(side=tk.RIGHT, padx=(4, 0))
        sort_cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())

        tk.Label(toolbar, text="排序:",
                 font=("Segoe UI", 9), fg=t["text_secondary"],
                 bg=t["bg_primary"]).pack(side=tk.RIGHT, padx=(8, 2))

        # ── Treeview ────────────────────────────────
        list_frame = tk.Frame(self, bg=t["bg_input"])
        list_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("#", "type", "confidence", "meta", "desc")
        self._tree = ttk.Treeview(
            list_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )

        self._tree.heading("#", text="#", anchor="w")
        self._tree.heading("type", text="类型", anchor="w")
        self._tree.heading("confidence", text="置信度", anchor="e")
        self._tree.heading("meta", text="元层", anchor="e")
        self._tree.heading("desc", text="描述", anchor="w")

        self._tree.column("#", width=40, minwidth=40, stretch=False)
        self._tree.column("type", width=100, minwidth=80)
        self._tree.column("confidence", width=90, minwidth=70, anchor="e")
        self._tree.column("meta", width=50, minwidth=50, anchor="e")
        self._tree.column("desc", width=300, minwidth=150)

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scrollbar.set)

        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._tree.bind("<<TreeviewSelect>>", self._on_rule_select)

        # ── Detail panel ────────────────────────────
        self._detail_frame = tk.Frame(self, bg=t["bg_secondary"],
                                      highlightbackground=t["border"],
                                      highlightthickness=1)
        self._detail_frame.pack(fill=tk.X, padx=0, pady=(4, 0))

        self._detail_text = tk.Text(
            self._detail_frame,
            height=6,
            bg=t["bg_secondary"],
            fg=t["text_primary"],
            font=("Consolas", 9),
            relief="flat",
            borderwidth=0,
            wrap=tk.WORD,
        )
        self._detail_text.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self._detail_text.insert("1.0", "选择一条规则查看详情...")
        self._detail_text.configure(state="disabled")

        # ── Bottom bar ──────────────────────────────
        bottom = tk.Frame(self, bg=t["bg_primary"])
        bottom.pack(fill=tk.X, padx=0, pady=(4, 0))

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

    def _on_search_focus_in(self, event):
        if self._search_placeholder:
            event.widget.delete(0, tk.END)
            event.widget.config(fg=self.theme["text_primary"])
            self._search_placeholder = False

    def _on_search_focus_out(self, event):
        if not event.widget.get().strip():
            event.widget.insert(0, "搜索规则...")
            event.widget.config(fg=self.theme["text_muted"])
            self._search_placeholder = True

    def _apply_filter(self):
        """Filter treeview based on search text."""
        if not hasattr(self, '_tree'):
            return
        search = self._search_var.get().lower()
        if self._search_placeholder or not search:
            for item in self._tree.get_children():
                self._tree.reattach(item, "", "end")
            return

        for item in self._tree.get_children():
            values = self._tree.item(item, "values")
            text = " ".join(str(v).lower() for v in values)
            if search in text:
                self._tree.reattach(item, "", "end")
            else:
                self._tree.detach(item)

    def _on_rule_select(self, event):
        """Show rule details when a rule is selected."""
        selection = self._tree.selection()
        if not selection:
            return

        values = self._tree.item(selection[0], "values")
        if not values:
            return

        detail = (
            f"Rule #{values[0]}\n"
            f"{'=' * 50}\n"
            f"Type       : {values[1]}\n"
            f"Confidence : {values[2]}\n"
            f"Applied    : {values[3]} times\n"
            f"Description: {values[4]}\n"
        )

        self._detail_text.configure(state="normal")
        self._detail_text.delete("1.0", tk.END)
        self._detail_text.insert("1.0", detail)
        self._detail_text.configure(state="disabled")

    def refresh(self):
        """Reload rules from orchestrator."""
        orch = self._get_orch()
        if orch is None:
            self._rule_count_lbl.config(text="无协调器")
            return

        try:
            rules = orch.get_model_rules()
            stats = orch.stats()
            comp_stats = stats.get("compression", {})
            complexity_stats = stats.get("complexity", {})
        except Exception:
            rules = []
            comp_stats = {}
            complexity_stats = {}

        self._rule_count_lbl.config(text=f"{len(rules)} rules")

        # Clear tree
        for item in self._tree.get_children():
            self._tree.delete(item)

        if not rules:
            self._detail_text.configure(state="normal")
            self._detail_text.delete("1.0", tk.END)
            self._detail_text.insert("1.0", "No rules in the rule base yet.\n\n"
                                      "规则在数据摄入过程中，当压缩引擎识别出能降低 L_total 的模式时自然浮现。"
                                      )
            self._detail_text.configure(state="disabled")
            return

        # Populate tree
        for i, rule in enumerate(rules):
            rtype = rule.get("type", "unknown")
            confidence = rule.get("confidence", 0)
            meta_level = rule.get("meta_level", 0)
            symbols = rule.get("symbols_involved", [])
            desc = str(rule.get("description", rule))[:100]
            if symbols:
                desc = f"[{len(symbols)}] {desc}"

            conf_pct = f"{confidence * 100:.0f}%"

            self._tree.insert(
                "", "end",
                values=(i + 1, rtype, conf_pct, f"L{meta_level}", desc),
                tags=(f"conf_{min(int(confidence * 10), 9)}",),
            )

        # Color-code confidence
        self._tree.tag_configure("conf_9", foreground=self.theme["accent_green"])
        self._tree.tag_configure("conf_8", foreground=self.theme["accent_green"])
        self._tree.tag_configure("conf_7", foreground=self.theme["accent_blue"])
        self._tree.tag_configure("conf_6", foreground=self.theme["accent_blue"])
        self._tree.tag_configure("conf_5", foreground=self.theme["accent_yellow"])
        for i in range(5):
            self._tree.tag_configure(f"conf_{i}", foreground=self.theme["text_muted"])

    def get_selected_rule(self) -> Optional[dict]:
        """Return the currently selected rule dict."""
        selection = self._tree.selection()
        if not selection:
            return None
        values = self._tree.item(selection[0], "values")
        if not values:
            return None

        orch = self._get_orch()
        if orch is None:
            return None

        try:
            index = int(values[0]) - 1
            rules = orch.get_model_rules()
            if 0 <= index < len(rules):
                return rules[index]
        except Exception:
            pass
        return None
