"""
Rule_Endogeny · Lab Data Injector
Data injection panel supporting manual input, file batch import,
and real-time stream access via event bus.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import time
import os

from .utils import DARK_THEME, AutoRefreshMixin


class DataInjector(ttk.Frame, AutoRefreshMixin):
    """Data injection panel for feeding data into the orchestrator."""

    def __init__(self, parent, orchestrator_getter):
        ttk.Frame.__init__(self, parent, style="Dark.TFrame")
        AutoRefreshMixin.__init__(self)
        self._get_orch = orchestrator_getter
        self.theme = DARK_THEME

        self._stream_running = False
        self._stream_thread = None
        self._injection_history = []

        self._build_ui()

    def _build_ui(self):
        t = self.theme

        notebook = ttk.Notebook(self)
        notebook.pack(fill=tk.BOTH, expand=True)

        # ── Tab 1: Manual Input ─────────────────────
        tab_manual = ttk.Frame(notebook, style="Dark.TFrame")
        notebook.add(tab_manual, text="手动输入")

        tk.Label(
            tab_manual, text="手动数据注入",
            font=("Segoe UI", 12, "bold"), fg=t["accent_blue"], bg=t["bg_primary"],
        ).pack(anchor="w", padx=8, pady=(8, 4))

        tk.Label(
            tab_manual,
            text="输入待摄取内容，每行作为一个独立数据项。",
            fg=t["text_secondary"], bg=t["bg_primary"],
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=8)

        input_frame = tk.Frame(tab_manual, bg=t["bg_primary"])
        input_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4, 8))

        self._manual_text = tk.Text(
            input_frame,
            height=10,
            bg=t["bg_input"],
            fg=t["text_primary"],
            insertbackground=t["text_primary"],
            font=("Consolas", 10),
            relief="solid",
            borderwidth=1,
            wrap=tk.WORD,
        )
        self._manual_text.pack(fill=tk.BOTH, expand=True)

        btn_frame = tk.Frame(tab_manual, bg=t["bg_primary"])
        btn_frame.pack(fill=tk.X, padx=8, pady=(0, 8))

        self._source_var = tk.StringVar(value="manual")
        tk.Label(btn_frame, text="来源:",
                 fg=t["text_secondary"], bg=t["bg_primary"],
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)

        source_entry = tk.Entry(
            btn_frame, textvariable=self._source_var, width=15,
            bg=t["bg_input"], fg=t["text_primary"],
            insertbackground=t["text_primary"],
            relief="solid", borderwidth=1,
        )
        source_entry.pack(side=tk.LEFT, padx=(4, 12))

        ttk.Button(
            btn_frame, text="注入 (单行)",
            command=self._inject_single,
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            btn_frame, text="注入所有行",
            command=self._inject_batch,
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            btn_frame, text="清空",
            command=lambda: self._manual_text.delete("1.0", tk.END),
        ).pack(side=tk.LEFT)

        # ── Tab 2: File Import ─────────────────────
        tab_file = ttk.Frame(notebook, style="Dark.TFrame")
        notebook.add(tab_file, text="文件导入")

        tk.Label(
            tab_file, text="批量文件导入",
            font=("Segoe UI", 12, "bold"), fg=t["accent_blue"], bg=t["bg_primary"],
        ).pack(anchor="w", padx=8, pady=(8, 4))

        tk.Label(
            tab_file,
            text="从文本、CSV 或 JSON 文件导入数据，每行/每条记录成为一个数据项。",
            fg=t["text_secondary"], bg=t["bg_primary"],
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=8)

        file_list_frame = tk.Frame(tab_file, bg=t["bg_primary"])
        file_list_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4, 8))

        self._file_listbox = tk.Listbox(
            file_list_frame,
            bg=t["bg_input"],
            fg=t["text_primary"],
            selectbackground=t["accent_blue"],
            selectforeground=t["bg_primary"],
            font=("Segoe UI", 9),
            relief="solid",
            borderwidth=1,
        )
        self._file_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = tk.Scrollbar(file_list_frame, orient="vertical",
                                 command=self._file_listbox.yview)
        self._file_listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        file_btn_frame = tk.Frame(tab_file, bg=t["bg_primary"])
        file_btn_frame.pack(fill=tk.X, padx=8, pady=(0, 8))

        ttk.Button(
            file_btn_frame, text="添加文件...",
            command=self._add_files,
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            file_btn_frame, text="移除选中",
            command=self._remove_selected_file,
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            file_btn_frame, text="全部导入",
            command=self._import_files,
            style="Primary.TButton",
        ).pack(side=tk.LEFT)

        # ── Tab 3: Stream ───────────────────────────
        tab_stream = ttk.Frame(notebook, style="Dark.TFrame")
        notebook.add(tab_stream, text="数据流")

        tk.Label(
            tab_stream, text="实时数据流注入",
            font=("Segoe UI", 12, "bold"), fg=t["accent_blue"], bg=t["bg_primary"],
        ).pack(anchor="w", padx=8, pady=(8, 4))

        tk.Label(
            tab_stream,
            text="模拟实时数据流，按指定间隔注入数据项。",
            fg=t["text_secondary"], bg=t["bg_primary"],
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=8)

        stream_cfg = tk.Frame(tab_stream, bg=t["bg_primary"])
        stream_cfg.pack(fill=tk.X, padx=8, pady=(4, 8))

        tk.Label(stream_cfg, text="间隔 (毫秒):",
                 fg=t["text_secondary"], bg=t["bg_primary"],
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)

        self._stream_interval_var = tk.StringVar(value="500")
        tk.Entry(
            stream_cfg, textvariable=self._stream_interval_var, width=8,
            bg=t["bg_input"], fg=t["text_primary"],
            relief="solid", borderwidth=1,
        ).pack(side=tk.LEFT, padx=(4, 16))

        tk.Label(stream_cfg, text="条目:",
                 fg=t["text_secondary"], bg=t["bg_primary"],
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)

        self._stream_count_var = tk.StringVar(value="0")
        tk.Entry(
            stream_cfg, textvariable=self._stream_count_var, width=8,
            bg=t["bg_input"], fg=t["text_primary"],
            relief="solid", borderwidth=1,
            state="readonly",
        ).pack(side=tk.LEFT, padx=4)

        self._stream_btn = ttk.Button(
            stream_cfg, text="开始数据流",
            command=self._toggle_stream,
            style="Primary.TButton",
        )
        self._stream_btn.pack(side=tk.RIGHT, padx=(16, 0))

        scheme_frame = tk.Frame(tab_stream, bg=t["bg_primary"])
        scheme_frame.pack(fill=tk.X, padx=8, pady=(0, 8))

        tk.Label(scheme_frame, text="模式:",
                 fg=t["text_secondary"], bg=t["bg_primary"],
                 font=("Segoe UI", 9)).pack(side=tk.LEFT)

        self._scheme_var = tk.StringVar(value="random_log")
        ttk.Combobox(
            scheme_frame, textvariable=self._scheme_var, width=20,
            values=["random_log", "sensor_feed", "heartbeat", "event_stream"],
            state="readonly",
        ).pack(side=tk.LEFT, padx=(4, 12))

        self._stream_status = tk.Label(
            scheme_frame, text="已停止",
            fg=t["text_muted"], bg=t["bg_primary"],
            font=("Segoe UI", 9),
        )
        self._stream_status.pack(side=tk.RIGHT)

        # ── Injection History ───────────────────────
        hist_frame = tk.Frame(self, bg=t["bg_primary"])
        hist_frame.pack(fill=tk.X, padx=0, pady=(8, 0))

        tk.Label(
            hist_frame, text="最近注入",
            font=("Segoe UI", 9, "bold"), fg=t["text_secondary"], bg=t["bg_primary"],
        ).pack(anchor="w")

        self._hist_text = tk.Text(
            hist_frame,
            height=5,
            bg=t["bg_input"],
            fg=t["text_primary"],
            font=("Consolas", 9),
            relief="solid",
            borderwidth=1,
            wrap=tk.WORD,
        )
        self._hist_text.pack(fill=tk.BOTH, expand=True, pady=(2, 0))
        self._hist_text.configure(state="disabled")

    # ── Manual injection ────────────────────────────

    def _inject_single(self):
        """Inject the first line of the manual text area."""
        text = self._manual_text.get("1.0", "end-1c").strip()
        if not text:
            return

        lines = text.split("\n")
        if not lines:
            return

        self._do_inject([lines[0]])

    def _inject_batch(self):
        """Inject all lines of the manual text area."""
        text = self._manual_text.get("1.0", "end-1c").strip()
        if not text:
            return

        lines = [l.strip() for l in text.split("\n") if l.strip()]
        if not lines:
            return

        self._do_inject(lines)

    def _do_inject(self, items: list):
        """Inject a list of items into the orchestrator."""
        orch = self._get_orch()
        if orch is None:
            self._log_injection("错误: 未连接协调器")
            return

        source = self._source_var.get().strip() or "manual"
        accepted = 0
        rejected = 0

        for item in items:
            try:
                result = orch.ingest({"content": item, "source": source})
                if result.get("status") == "processed":
                    accepted += 1
                else:
                    rejected += 1
            except Exception as e:
                self._log_injection(f"ERROR: {e}")

        self._log_injection(
            f"Injected {len(items)} items: {accepted} accepted, {rejected} rejected "
            f"(source: {source})"
        )

    # ── File import ─────────────────────────────────

    def _add_files(self):
        """Add files to the import list."""
        paths = filedialog.askopenfilenames(
            title="选择数据文件",
            filetypes=[
                ("所有支持格式", "*.txt;*.csv;*.json;*.log"),
                ("文本文件", "*.txt"),
                ("CSV 文件", "*.csv"),
                ("JSON 文件", "*.json"),
                ("日志文件", "*.log"),
                ("所有文件", "*.*"),
            ],
        )
        for p in paths:
            if p and p not in self._file_listbox.get(0, tk.END):
                self._file_listbox.insert(tk.END, p)

    def _remove_selected_file(self):
        """Remove selected file from the list."""
        sel = self._file_listbox.curselection()
        if sel:
            self._file_listbox.delete(sel[0])

    def _import_files(self):
        """Import all files in the list."""
        files = list(self._file_listbox.get(0, tk.END))
        if not files:
            return

        orch = self._get_orch()
        if orch is None:
            self._log_injection("错误: 未连接协调器")
            return

        total_items = 0
        accepted = 0
        rejected = 0

        for filepath in files:
            try:
                content = self._read_file(filepath)
                items = self._parse_content(content, filepath)
                for item in items:
                    total_items += 1
                    result = orch.ingest({"content": item, "source": filepath})
                    if result.get("status") == "processed":
                        accepted += 1
                    else:
                        rejected += 1
            except Exception as e:
                self._log_injection(f"ERROR reading {os.path.basename(filepath)}: {e}")

        self._log_injection(
            f"Imported {total_items} items from {len(files)} files: "
            f"{accepted} accepted, {rejected} rejected"
        )

    def _read_file(self, path: str) -> str:
        """Read file content."""
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

    def _parse_content(self, content: str, source: str) -> list:
        """Parse file content into data items."""
        ext = os.path.splitext(source)[1].lower()

        if ext == ".json":
            import json
            data = json.loads(content)
            if isinstance(data, list):
                return [str(item) for item in data]
            elif isinstance(data, dict):
                return [str(v) for v in data.values()]
            return [str(data)]
        elif ext == ".csv":
            import csv, io
            reader = csv.reader(io.StringIO(content))
            items = []
            for row in reader:
                items.append(", ".join(row))
            return items
        else:
            return [l.strip() for l in content.split("\n") if l.strip()]

    # ── Stream injection ────────────────────────────

    def _toggle_stream(self):
        """Start or stop the stream."""
        if self._stream_running:
            self._stream_running = False
            self._stream_btn.config(text="开始数据流", style="Primary.TButton")
            self._stream_status.config(text="已停止", fg=self.theme["text_muted"])
        else:
            self._stream_running = True
            self._stream_btn.config(text="停止数据流", style="Danger.TButton")
            self._stream_status.config(text="运行中", fg=self.theme["accent_green"])

            interval = max(50, int(self._stream_interval_var.get() or "500"))
            scheme = self._scheme_var.get()

            self._stream_thread = threading.Thread(
                target=self._stream_loop,
                args=(interval, scheme),
                daemon=True,
            )
            self._stream_thread.start()

    def _stream_loop(self, interval_ms: int, scheme: str):
        """Background thread for stream injection."""
        orch = self._get_orch()
        if orch is None:
            return

        counter = 0
        while self._stream_running:
            try:
                item = self._generate_stream_item(scheme, counter)
                orch.ingest({"content": item, "source": f"stream:{scheme}"})
                counter += 1

                # Update count on main thread
                self.after(0, lambda c=counter: self._stream_count_var.set(str(c)))
            except Exception:
                break

            time.sleep(interval_ms / 1000.0)

        self.after(0, lambda: self._stream_status.config(
            text="已停止", fg=self.theme["text_muted"]
        ))

    def _generate_stream_item(self, scheme: str, counter: int) -> str:
        """Generate a stream data item based on the scheme."""
        import random

        if scheme == "random_log":
            levels = ["INFO", "WARN", "ERROR", "DEBUG"]
            actions = [
                "connection established to database",
                "query executed in {}ms".format(random.randint(1, 500)),
                "module {} loaded successfully".format(chr(65 + random.randint(0, 25))),
                "batch processing started",
                "batch processing completed",
                "system health check: OK",
                "new pattern detected: periodic heartbeat",
                "memory usage: {}MB".format(random.randint(100, 800)),
                "request handled: status={}".format(random.choice([200, 301, 404, 500])),
                "cache hit ratio: {:.2f}".format(random.random()),
            ]
            level = random.choice(levels)
            action = random.choice(actions)
            return f"[{level}] {action}"

        elif scheme == "sensor_feed":
            sensors = ["temp", "humidity", "pressure", "voltage", "current"]
            sensor = random.choice(sensors)
            value = round(random.uniform(0, 100), 2)
            return f"sensor.{sensor} = {value}"

        elif scheme == "heartbeat":
            return f"heartbeat #{counter}: system alive, uptime={counter}s"

        elif scheme == "event_stream":
            events = [
                "user_login", "user_logout", "file_upload",
                "file_download", "config_change", "deploy_start",
                "deploy_finish", "alert_triggered",
            ]
            event = random.choice(events)
            return f"event:{event} at t={counter}"

        return f"data_item_{counter}"

    # ── History logging ─────────────────────────────

    def _log_injection(self, message: str):
        """Log an injection message."""
        import time
        ts = time.strftime("%H:%M:%S")
        self._injection_history.append(f"[{ts}] {message}")

        # Keep last 50
        if len(self._injection_history) > 50:
            self._injection_history = self._injection_history[-50:]

        self._hist_text.configure(state="normal")
        self._hist_text.delete("1.0", tk.END)
        self._hist_text.insert("1.0", "\n".join(reversed(self._injection_history)))
        self._hist_text.configure(state="disabled")
        self._hist_text.see("1.0")

    def refresh(self):
        """No-op: injector shows its own history."""
        pass

    def stop(self):
        """Stop stream if running."""
        self._stream_running = False
