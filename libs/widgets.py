# -*- coding: utf-8 -*-
"""通用控件：后台任务队列、表单对话框、可排序表格、日志面板。

美化要点：
  * Table 支持斑马纹 + 悬停高亮 + 自绘选中色（不依赖 ttk 默认的刺眼蓝）；
  * LogPanel 按内容着色（✓ 成功 / ✗ 失败 / ▶ 任务 / ! 警告）；
  * FormDialog 统一深色外观、主操作按钮走强调色、打开时轻微淡入。
"""
import queue
import threading
import time
import traceback
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from . import color, motion, theme


class TaskQueue:
    """串行后台任务：run(fn, on_done, on_progress)；UI 只通过 after() 回主线程"""

    def __init__(self, root, on_log=None):
        self.root, self.q, self.busy = root, queue.Queue(), False
        self._events = queue.Queue()
        self.on_log = on_log
        self._worker = threading.Thread(target=self._loop, daemon=True)
        self._worker.start()
        self.root.after(60, self._poll)

    def run(self, fn, on_done=None, on_progress=None, name="任务"):
        self.q.put((fn, on_done, on_progress, name))

    def _loop(self):
        while True:
            fn, on_done, on_progress, name = self.q.get()
            self.busy = True
            self._events.put(("log", f"▶ {name}"))
            prog = (lambda *a, op=on_progress: self._events.put(("prog", op, a)))
            try:
                res = fn(prog)
                self._events.put(("done", on_done, res))
                self._events.put(("log", f"✓ {name}"))
            except Exception as e:
                self._events.put(("log", f"✗ {str(e).splitlines()[-1] if str(e) else '失败'}"))
                self._events.put(("error", e))
            finally:
                self.busy = False

    def _poll(self):
        """主线程消费工作线程的事件，避免跨线程调用 Tk。"""
        try:
            while True:
                ev = self._events.get_nowait()
                kind = ev[0]
                if kind == "log":
                    self.log(ev[1])
                elif kind == "done":
                    callback, value = ev[1], ev[2]
                    if callback:
                        try:
                            callback(value)
                        except Exception:
                            pass
                elif kind == "error":
                    try:
                        messagebox.showerror("任务失败", str(ev[1]))
                    except Exception:
                        pass
                elif kind == "prog":
                    callback, args = ev[1], ev[2]
                    if callback:
                        try:
                            callback(*args)
                        except Exception:
                            pass
        except queue.Empty:
            pass
        try:
            self.root.after(60, self._poll)
        except tk.TclError:
            pass

    def log(self, s):
        if self.on_log:
            self.on_log(s)


class FormDialog(ttk.Frame):
    """表单式对话框基类：FIELDS=[(key,label,kind,opts)]，自动布局 + 参数收集 + 执行"""

    FIELDS = []

    def __init__(self, parent, title, width=520, height=380, tokens=None):
        super().__init__(parent)
        self.tokens, self.vars, self._widgets = tokens or {}, {}, {}
        win = self._win = tk.Toplevel(parent)
        win.title(title)
        win.geometry(f"{theme.px(width)}x{theme.px(height)}")
        win.transient(parent)
        try:
            win.configure(bg=self.tokens.get("bg", "#1e1f22"))
        except tk.TclError:
            pass
        body = ttk.Frame(win)
        body.pack(fill="both", expand=True, padx=14, pady=14)
        self.body = body
        self._build_fields(body)
        foot = ttk.Frame(win)
        foot.pack(fill="x", padx=14, pady=(0, 12))
        self.progress = ttk.Progressbar(foot, mode="determinate", length=200)
        self.progress.pack(side="left")
        ttk.Button(foot, text="执行", style="Accent.TButton",
                   command=self.submit).pack(side="right", padx=4)
        ttk.Button(foot, text="取消", style="Ghost.TButton",
                   command=win.destroy).pack(side="right")
        self._log = tk.Text(win, height=8, font=("Consolas", 9), relief="flat", bd=0,
                            bg=self.tokens.get("panel", "#1e1f22"),
                            fg=self.tokens.get("sub", "#e6e6e6"),
                            insertbackground=self.tokens.get("fg", "#e6e6e6"))
        self._log.pack(fill="x", padx=14, pady=(0, 12))
        win.bind("<Escape>", lambda e: win.destroy())
        win.bind("<Return>", lambda e: self.submit())
        try:
            win.animations = bool(self.tokens.get("animations", True))
            from . import fluent
            fluent.window_open(win, fluent.NORMAL, fluent.SLIDE_DIALOG)
        except Exception:
            pass
        self.bind("<Destroy>", lambda e: motion.stop_all(win))

    def _build_fields(self, parent):
        for i, (key, label, kind, opts) in enumerate(self.FIELDS):
            ttk.Label(parent, text=label, anchor="w").grid(row=i, column=0, sticky="w", pady=4)
            v = self._field(parent, i, key, kind, opts or {})
            self.vars[key] = v
        parent.columnconfigure(1, weight=1)

    def _field(self, parent, row, key, kind, opts):
        if kind == "entry":
            v = tk.StringVar(value=opts.get("value", ""))
            e = ttk.Entry(parent, textvariable=v)
            e.grid(row=row, column=1, sticky="ew", pady=4)
            if opts.get("show"):
                e.config(show=opts["show"])
            return v
        if kind == "combo":
            v = tk.StringVar(value=opts.get("value", ""))
            c = ttk.Combobox(parent, textvariable=v, values=opts.get("values", []), state="readonly")
            c.grid(row=row, column=1, sticky="ew", pady=4)
            return v
        if kind == "check":
            v = tk.BooleanVar(value=opts.get("value", False))
            ttk.Checkbutton(parent, text=opts.get("text", ""), variable=v).grid(
                row=row, column=1, sticky="w", pady=4)
            return v
        if kind == "spin":
            v = tk.IntVar(value=opts.get("value", 0))
            s = ttk.Spinbox(parent, from_=opts.get("min", 0), to=opts.get("max", 100), textvariable=v)
            s.grid(row=row, column=1, sticky="ew", pady=4)
            return v
        if kind == "path":
            v = tk.StringVar(value=opts.get("value", ""))
            f = ttk.Frame(parent)
            f.grid(row=row, column=1, sticky="ew", pady=4)
            ttk.Entry(f, textvariable=v).pack(side="left", fill="x", expand=True)
            ttk.Button(f, text="…", width=3, style="Tool.TButton",
                       command=lambda: self._browse(v, opts)).pack(side="left", padx=4)
            return v
        if kind == "list":
            v = tk.StringVar()
            lb = tk.Listbox(parent, height=opts.get("height", 6), selectmode="extended",
                            relief="flat", bd=0,
                            bg=self.tokens.get("field", "#ffffff"),
                            fg=self.tokens.get("fg", "#000000"),
                            selectbackground=self.tokens.get("sel", "#cfe4ff"),
                            selectforeground=self.tokens.get("sel_fg", "#000000"),
                            highlightthickness=1,
                            highlightbackground=self.tokens.get("border", "#cccccc"),
                            highlightcolor=self.tokens.get("accent", "#4f8cff"))
            lb.grid(row=row, column=1, sticky="nsew", pady=4)
            f = ttk.Frame(parent)
            f.grid(row=row + 1, column=1, sticky="ew")
            ttk.Button(f, text="添加", style="Tool.TButton",
                       command=lambda: self._add(lb, opts)).pack(side="left")
            ttk.Button(f, text="移除", style="Tool.TButton",
                       command=lambda: self._rm(lb)).pack(side="left", padx=4)
            self._widgets[key + "_lb"] = lb
            return v
        if kind == "text":
            t = tk.Text(parent, height=opts.get("height", 6), font=("Consolas", 9), relief="flat",
                        bd=0, bg=self.tokens.get("field", "#ffffff"),
                        fg=self.tokens.get("fg", "#000000"),
                        insertbackground=self.tokens.get("fg", "#000000"))
            t.grid(row=row, column=1, sticky="nsew", pady=4)
            t.insert("1.0", opts.get("value", ""))
            self._widgets[key + "_t"] = t
            return None
        v = tk.StringVar()
        ttk.Label(parent, textvariable=v, style="Muted.TLabel").grid(row=row, column=1, sticky="w", pady=4)
        return v

    def _browse(self, var, opts):
        if opts.get("dir"):
            p = filedialog.askdirectory(parent=self._win, title=opts.get("title", "选择目录"))
        else:
            p = filedialog.askopenfilename(parent=self._win, title=opts.get("title", "选择文件"),
                                           filetypes=opts.get("filetypes", [("所有", "*.*")]))
        if p:
            var.set(p)

    def _add(self, lb, opts):
        if opts.get("kind") == "files":
            for p in filedialog.askopenfilenames(parent=self._win):
                lb.insert("end", p)
        else:
            lb.insert("end", opts.get("value", ""))

    def _rm(self, lb):
        for i in reversed(lb.curselection()):
            lb.delete(i)

    def params(self):
        out = {}
        for k, v in self.vars.items():
            out[k] = v.get() if hasattr(v, "get") else None
        for k, w in self._widgets.items():
            if k.endswith("_lb"):
                out[k[:-3]] = list(w.get(0, "end"))
            elif k.endswith("_t"):
                out[k[:-3]] = w.get("1.0", "end").strip()
        return out

    def log(self, s):
        try:
            self._log.insert("end", s + "\n")
            self._log.see("end")
        except tk.TclError:
            pass

    def submit(self):
        raise NotImplementedError


class Table(ttk.Frame):
    """文件表格：列排序、多选、键盘导航、斑马纹 + 悬停高亮 + 柔和选中色。"""

    COLS = (("size", "大小", 84, "e"), ("type", "类型", 80, "w"),
            ("mtime", "修改时间", 148, "w"))

    def __init__(self, parent, on_open=None, on_select=None, on_menu=None, tokens=None,
                 animations=True, icons=None):
        super().__init__(parent)
        self.on_open, self.on_select, self.on_menu = on_open, on_select, on_menu
        self.tokens = tokens or {}
        self.animations = animations
        self.icons = icons
        self._rows, self._sort, self._rev = [], "name", False
        self._order, self._hover = [], None
        self._stagger_job = None
        self._index, self._tags, self._sel = {}, {}, set()
        wrap = ttk.Frame(self)
        wrap.pack(fill="both", expand=True)
        self.tv = ttk.Treeview(wrap, columns=[c[0] for c in self.COLS], show="tree headings",
                               selectmode="extended")
        self.tv.heading("#0", text="名称", command=lambda: self.sort("name"))
        self.tv.column("#0", width=theme.px(260), anchor="w")
        for cid, text, w, anchor in self.COLS:
            self.tv.heading(cid, text=text, command=lambda c=cid: self.sort(c))
            self.tv.column(cid, width=theme.px(w), anchor=anchor)
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.tv.yview)
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=self.tv.xview)
        self.tv.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tv.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        self.tv.bind("<Double-1>", lambda e: self.on_open and self.on_open(self.selected()))
        self.tv.bind("<<TreeviewSelect>>", self._on_select)
        self.tv.bind("<Button-3>", self._menu)
        self.tv.bind("<Return>", lambda e: self.on_open and self.on_open(self.selected()))
        self.tv.bind("<Motion>", self._on_motion)
        self.tv.bind("<Leave>", lambda e: self._set_hover(None))
        self.tv.bind("<Destroy>", lambda e: self._cancel_stagger())
        self._tag_style()
        from . import fluent
        fluent.bind_smooth_wheel(self.tv, units=3)

    # ---------- 外观 ----------
    def _tag_style(self):
        t = self.tokens
        odd = color.mix(t.get("elevated", "#eaeef2"), t.get("bg", "#ffffff"), 0.62)
        try:
            self.tv.tag_configure("even", background=t.get("bg", "#ffffff"),
                                  foreground=t.get("fg", "#000000"))
            self.tv.tag_configure("odd", background=odd,
                                  foreground=t.get("fg", "#000000"))
            self.tv.tag_configure("hover", background=t.get("elevated", "#eaeef2"),
                                  foreground=t.get("fg", "#000000"))
            self.tv.tag_configure("sel", background=t.get("sel", "#cfe4ff"),
                                  foreground=t.get("sel_fg", "#000000"))
        except tk.TclError:
            pass

    def set_tokens(self, tokens):
        # 只更新 tag 颜色；行上的 tag 名字不变，无需逐行重打（大目录下这曾是换肤卡顿的主因）
        self.tokens = tokens or {}
        self._tag_style()

    # ---------- 数据 ----------
    def _menu(self, event):
        if self.on_menu:
            self.on_menu(event)

    def set_rows(self, rows, animate=False):
        """刷新数据。animate=True 时按 Win11 习惯分 5 批错落出现（大目录跳过）。"""
        self._rows = list(rows)
        self._cancel_stagger()
        n = len(self._rows)
        if animate and self.animations and 6 < n <= 400:
            self._reveal()
        else:
            self._fill()

    def render(self):
        self._cancel_stagger()
        self._fill()

    # ---------- 内部：填充 / 错落 / 打标签 ----------
    def _sorted(self):
        key = {"name": lambda r: r["name"].lower(), "size": lambda r: r.get("size", 0),
               "type": lambda r: r.get("type", ""), "mtime": lambda r: r.get("mtime", 0)}[self._sort]
        return sorted(self._rows, key=key, reverse=self._rev)

    def _insert(self, r):
        idx = len(self._order)
        tag = "odd" if idx % 2 else "even"
        iid = r["path"]
        kw = {}
        if self.icons is not None:
            try:
                img = self.icons.photo(r.get("name", ""), bool(r.get("is_dir")), r.get("path"))
            except Exception:
                img = None
            if img is not None:
                kw["image"] = img
        # 图标与文字之间留一个空格，视觉更透气
        text = (" " + r["name"]) if kw.get("image") is not None else r["name"]
        self.tv.insert("", "end", iid=iid, text=text, tags=(tag,),
                       values=(r.get("size", ""), r.get("type", ""), r.get("mtime", "")), **kw)
        self._order.append(iid)
        self._index[iid] = idx
        self._tags[iid] = tag

    def _reset_state(self):
        self._order, self._index, self._tags = [], {}, {}
        self._hover, self._sel = None, set()

    def _fill(self):
        self.tv.delete(*self.tv.get_children())
        self._reset_state()
        for r in self._sorted():
            self._insert(r)

    def _reveal(self):
        rows = self._sorted()
        self.tv.delete(*self.tv.get_children())
        self._reset_state()
        n = len(rows)
        chunk = max(1, n // 5)

        def step(i):
            self._stagger_job = None
            try:
                if not self.tv.winfo_exists():
                    return
            except tk.TclError:
                return
            for r in rows[i:i + chunk]:
                self._insert(r)
            if i + chunk < n:
                self._stagger_job = self.after(16, lambda: step(i + chunk))

        step(0)

    def _cancel_stagger(self):
        if self._stagger_job is not None:
            try:
                self.after_cancel(self._stagger_job)
            except Exception:
                pass
            self._stagger_job = None

    def _tag_of(self, iid):
        if iid in self._sel:
            return "sel"
        if iid == self._hover:
            return "hover"
        return "odd" if self._index.get(iid, 0) % 2 else "even"

    def _apply_tag(self, iid):
        if not iid:
            return
        tag = self._tag_of(iid)
        if self._tags.get(iid) == tag:
            return
        try:
            self.tv.item(iid, tags=(tag,))
            self._tags[iid] = tag
        except tk.TclError:
            pass

    def _restyle(self):
        """全量重刷（换主题时用）。日常悬停/选中只更新变化的行。"""
        for iid in list(self._order):
            self._apply_tag(iid)

    def _on_motion(self, event):
        iid = self.tv.identify_row(event.y) or None
        self._set_hover(iid)

    def _set_hover(self, iid):
        if iid == self._hover:
            return
        old = self._hover
        self._hover = iid
        self._apply_tag(old)
        self._apply_tag(iid)

    def _on_select(self, _=None):
        new = set(self.tv.selection())
        old = getattr(self, "_sel", set())
        self._sel = new
        for iid in old ^ new:
            self._apply_tag(iid)
        if self.on_select:
            self.on_select(self.selected())

    # ---------- 交互 ----------
    def sort(self, col):
        if self._sort == col:
            self._rev = not self._rev
        else:
            self._sort, self._rev = col, False
        self.render()

    def selected(self):
        return [Path(i) for i in self.tv.selection()]

    def select_all(self):
        self.tv.selection_set(self.tv.get_children())
        self._restyle()


class LogPanel(ttk.Frame):
    """日志面板：按级别着色，保留最近 2000 行；支持平滑滚动与展开/收起动画。"""

    def __init__(self, parent, tokens=None, height=8):
        super().__init__(parent)
        self.tokens = tokens or {}
        self._h_max = max(2, int(height))
        self.txt = tk.Text(self, height=self._h_max, font=("Consolas", 9), wrap="none",
                           relief="flat", bd=0,
                           bg=self.tokens.get("panel", "#1e1f22"),
                           fg=self.tokens.get("sub", "#9aa0a6"),
                           insertbackground=self.tokens.get("fg", "#e6e6e6"),
                           highlightthickness=0, spacing1=1, spacing3=1)
        sb = ttk.Scrollbar(self, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        self.txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self._buf = []
        self._tag_style()
        from . import fluent
        fluent.bind_smooth_wheel(self.txt, units=2)

    # ---------- 展开 / 收起 ----------
    def toggle(self):
        if self.winfo_ismapped():
            self.collapse()
        else:
            self.expand()

    def expand(self):
        from . import fluent
        try:
            self.pack(fill="x", pady=(6, 0))
        except tk.TclError:
            return
        fluent.animate_height(self.txt, 1, self._h_max, ms=fluent.QUICK)

    def collapse(self):
        from . import fluent

        def done():
            try:
                self.pack_forget()
                self.txt.configure(height=self._h_max)
            except tk.TclError:
                pass

        try:
            cur = int(self.txt.cget("height"))
        except (tk.TclError, ValueError):
            cur = self._h_max
        fluent.animate_height(self.txt, cur, 1, ms=fluent.FAST + 30, done=done)

    def _tag_style(self):
        t = self.tokens
        for name, key in (("ok", "ok"), ("err", "err"), ("warn", "warn"),
                          ("accent", "accent"), ("muted", "muted")):
            try:
                self.txt.tag_configure(name, foreground=t.get(key, "#9aa0a6"))
            except tk.TclError:
                pass
        try:
            self.txt.configure(bg=t.get("panel", "#1e1f22"))
        except tk.TclError:
            pass

    def set_tokens(self, tokens):
        self.tokens = tokens or {}
        self._tag_style()

    def write(self, s):
        line = f"{time.strftime('%H:%M:%S')} {s}"
        self._buf.append(line)
        if len(self._buf) > 2000:
            self._buf = self._buf[-1000:]
        tag = "muted"
        if s.startswith("✓"):
            tag = "ok"
        elif s.startswith("✗"):
            tag = "err"
        elif s.startswith("!"):
            tag = "warn"
        elif s.startswith("▶"):
            tag = "accent"
        try:
            self.txt.insert("end", line + "\n", tag)
            self.txt.see("end")
        except tk.TclError:
            pass

    def dump(self):
        return "\n".join(self._buf)
