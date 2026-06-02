"""
Rule_Endogeny · Lab Utilities
Theme definitions, helper functions, and constants.
"""

import tkinter as tk
from tkinter import ttk
from typing import Optional


# ═══════════════════════════════════════════════════
# Color Palette (Dark Theme)
# ═══════════════════════════════════════════════════

DARK_THEME = {
    "bg_primary": "#1e1e2e",
    "bg_secondary": "#2d2d3f",
    "bg_tertiary": "#3b3b52",
    "bg_input": "#252536",
    "bg_surface": "#363650",
    "text_primary": "#cdd6f4",
    "text_secondary": "#a6adc8",
    "text_muted": "#6c7086",
    "accent_blue": "#89b4fa",
    "accent_green": "#a6e3a1",
    "accent_red": "#f38ba8",
    "accent_yellow": "#f9e2af",
    "accent_orange": "#fab387",
    "border": "#45475a",
    "divider": "#585b70",
}


def apply_dark_theme(root: tk.Tk):
    """Apply dark theme to tkinter root and ttk widgets."""
    theme = DARK_THEME

    root.configure(bg=theme["bg_primary"])

    style = ttk.Style()
    style.theme_use("clam")

    # ── Frame ──────────────────────────────────────
    style.configure("TFrame", background=theme["bg_primary"])
    style.configure("Card.TFrame", background=theme["bg_secondary"],
                    relief="flat", borderwidth=1)
    style.configure("Dark.TFrame", background=theme["bg_primary"])

    # ── Label ──────────────────────────────────────
    style.configure("TLabel",
                    background=theme["bg_primary"],
                    foreground=theme["text_primary"],
                    font=("Segoe UI", 10))
    style.configure("Header.TLabel",
                    foreground=theme["accent_blue"],
                    font=("Segoe UI", 12, "bold"))
    style.configure("Subtitle.TLabel",
                    foreground=theme["text_secondary"],
                    font=("Segoe UI", 9))
    style.configure("Metric.TLabel",
                    foreground=theme["accent_green"],
                    font=("Segoe UI", 14, "bold"))
    style.configure("Warning.TLabel",
                    foreground=theme["accent_yellow"],
                    font=("Segoe UI", 10))
    style.configure("Error.TLabel",
                    foreground=theme["accent_red"],
                    font=("Segoe UI", 10))

    # ── Button ─────────────────────────────────────
    style.configure("TButton",
                    background=theme["bg_tertiary"],
                    foreground=theme["text_primary"],
                    borderwidth=1,
                    relief="flat",
                    padding=(12, 6),
                    font=("Segoe UI", 9))
    style.map("TButton",
              background=[("active", theme["accent_blue"]),
                          ("disabled", theme["bg_input"])],
              foreground=[("active", theme["bg_primary"]),
                          ("disabled", theme["text_muted"])])

    style.configure("Primary.TButton",
                    background=theme["accent_blue"],
                    foreground=theme["bg_primary"],
                    font=("Segoe UI", 9, "bold"))
    style.map("Primary.TButton",
              background=[("active", "#96c0fc"), ("disabled", theme["bg_input"])])

    style.configure("Danger.TButton",
                    background=theme["accent_red"],
                    foreground=theme["bg_primary"],
                    font=("Segoe UI", 9, "bold"))
    style.map("Danger.TButton",
              background=[("active", "#f59dbb"), ("disabled", theme["bg_input"])])

    style.configure("Success.TButton",
                    background=theme["accent_green"],
                    foreground=theme["bg_primary"],
                    font=("Segoe UI", 9, "bold"))

    # ── Entry ──────────────────────────────────────
    style.configure("TEntry",
                    fieldbackground=theme["bg_input"],
                    foreground=theme["text_primary"],
                    borderwidth=1,
                    relief="solid",
                    padding=6)

    # ── Combobox ───────────────────────────────────
    style.configure("TCombobox",
                    fieldbackground=theme["bg_input"],
                    foreground=theme["text_primary"],
                    background=theme["bg_input"],
                    arrowcolor=theme["text_primary"])

    root.option_add("*TCombobox*Listbox.background", theme["bg_input"])
    root.option_add("*TCombobox*Listbox.foreground", theme["text_primary"])
    root.option_add("*TCombobox*Listbox.selectBackground", theme["accent_blue"])
    root.option_add("*TCombobox*Listbox.selectForeground", theme["bg_primary"])

    # ── Notebook (tabs) ────────────────────────────
    style.configure("TNotebook",
                    background=theme["bg_primary"],
                    borderwidth=0)
    style.configure("TNotebook.Tab",
                    background=theme["bg_secondary"],
                    foreground=theme["text_secondary"],
                    padding=(16, 8),
                    font=("Segoe UI", 10))
    style.map("TNotebook.Tab",
              background=[("selected", theme["bg_tertiary"])],
              foreground=[("selected", theme["accent_blue"])])

    # ── Treeview ───────────────────────────────────
    style.configure("Treeview",
                    background=theme["bg_input"],
                    foreground=theme["text_primary"],
                    fieldbackground=theme["bg_input"],
                    borderwidth=0,
                    font=("Consolas", 9))
    style.configure("Treeview.Heading",
                    background=theme["bg_tertiary"],
                    foreground=theme["accent_blue"],
                    font=("Segoe UI", 9, "bold"),
                    relief="flat")
    style.map("Treeview",
              background=[("selected", theme["accent_blue"])],
              foreground=[("selected", theme["bg_primary"])])

    # ── Scrollbar ──────────────────────────────────
    style.configure("TScrollbar",
                    background=theme["bg_secondary"],
                    troughcolor=theme["bg_input"],
                    arrowcolor=theme["text_muted"],
                    borderwidth=0)

    # ── Scale ──────────────────────────────────────
    style.configure("TScale",
                    background=theme["bg_primary"],
                    troughcolor=theme["bg_tertiary"])

    # ── Progressbar ────────────────────────────────
    style.configure("TProgressbar",
                    background=theme["accent_blue"],
                    troughcolor=theme["bg_input"])

    # ── LabelFrame ─────────────────────────────────
    style.configure("TLabelframe",
                    background=theme["bg_primary"],
                    foreground=theme["text_secondary"],
                    borderwidth=1,
                    relief="solid")
    style.configure("TLabelframe.Label",
                    background=theme["bg_primary"],
                    foreground=theme["accent_blue"],
                    font=("Segoe UI", 9, "bold"))

    # ── Canvas (for charts) ────────────────────────
    style.configure("Chart.TFrame", background=theme["bg_secondary"])

    return style


def safe_float(value, default=0.0) -> float:
    """Safely convert value to float with default fallback."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def format_duration(seconds: float) -> str:
    """Format seconds into readable duration string."""
    seconds = int(seconds)
    h, m, s = seconds // 3600, (seconds % 3600) // 60, seconds % 60
    if h > 0:
        return f"{h}h {m}m {s}s"
    if m > 0:
        return f"{m}m {s}s"
    return f"{s}s"


def format_percentage(value: float, decimals: int = 1) -> str:
    """Format float as percentage string."""
    return f"{value * 100:.{decimals}f}%"


def create_scrollable_text(parent, height: int = 10,
                           font: tuple = ("Consolas", 9)) -> tuple[tk.Text, tk.Text]:
    """Create a scrollable read-only text widget. Returns (text_widget, status_label)."""
    theme = DARK_THEME

    container = tk.Frame(parent, bg=theme["bg_input"])

    text = tk.Text(
        container,
        height=height,
        bg=theme["bg_input"],
        fg=theme["text_primary"],
        insertbackground=theme["text_primary"],
        font=font,
        relief="flat",
        borderwidth=0,
        wrap=tk.WORD,
    )

    scrollbar = tk.Scrollbar(container, orient="vertical", command=text.yview,
                             bg=theme["bg_secondary"],
                             troughcolor=theme["bg_input"])
    text.configure(yscrollcommand=scrollbar.set)

    status = tk.Label(
        container,
        text="",
        bg=theme["bg_input"],
        fg=theme["text_muted"],
        font=("Segoe UI", 8),
        anchor="w",
    )

    text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    status.pack(side=tk.BOTTOM, fill=tk.X, padx=(4, 0))

    text.configure(state="disabled")
    return container, text, status


class AutoRefreshMixin:
    """Mixin for components that support auto-refresh."""

    def __init__(self):
        self._auto_refresh = True
        self._refresh_interval = 1000  # ms
        self._refresh_job = None

    def start_auto_refresh(self, widget: tk.Widget):
        """Start periodic auto-refresh."""
        if self._auto_refresh:
            self._refresh_job = widget.after(self._refresh_interval, self._auto_refresh_cb, widget)

    def stop_auto_refresh(self):
        """Stop periodic auto-refresh."""
        if self._refresh_job:
            self._refresh_job = None

    def _auto_refresh_cb(self, widget: tk.Widget):
        """Internal callback for auto-refresh loop."""
        try:
            self.refresh()
        except Exception:
            pass
        if self._auto_refresh:
            self._refresh_job = widget.after(self._refresh_interval, self._auto_refresh_cb, widget)

    def set_refresh_interval(self, ms: int):
        """Set refresh interval in milliseconds."""
        self._refresh_interval = max(100, ms)

    def set_auto_refresh(self, enabled: bool, widget: tk.Widget = None):
        """Enable or disable auto-refresh."""
        self._auto_refresh = enabled
        if enabled and widget:
            self.start_auto_refresh(widget)
        elif not enabled:
            self.stop_auto_refresh()

    def refresh(self):
        """Override in subclass to implement refresh logic."""
        pass
