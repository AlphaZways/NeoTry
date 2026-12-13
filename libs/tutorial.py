# -*- coding: utf-8 -*-
"""帮助教程窗口：左侧目录 + 右侧图文内容 + 一键实例 + 动画演示。

内容来自 libs/tutorial_content.py（与 helps/help.md 同源）。
交互：F1 打开、Ctrl+F 搜索、← → 切换章节、Esc 关闭、滚轮平滑滚动。
"""
from __future__ import annotations

import re
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, messagebox
from pathlib import Path

from . import (config as C, color, fluent, gradient, motion, opener, theme,
               tutorial_content as TC)

_ATOM = re.compile(r"[A-Za-z0-9_@%$~+\-./\\:{}#*?!]+|.", re.S)
_FONTS = {}


def _font(family, size, bold=False):
    key = (family, int(size), bool(bold))
    f = _FONTS.get(key)
    if f is None:
        f = tkfont.Font(family=family, size=int(size), weight="bold" if bold else "normal")
        _FONTS[key] = f
    return f


def wrap_cjk(text, font, width):
    """按像素宽度断行：中文可在任意字间断，英文单词整体换行（超长才硬拆）。

    Tk 的 label 只按空格断行，中英混排会出现"第一行特别短"的观感问题，
    教程正文因此改为自己排版。
    """
    width = max(80, int(width))
    out = []
    for para in str(text).split("\n"):
        cur = ""
        for atom in _ATOM.findall(para):
            if atom.isspace():
                if cur and font.measure(cur + atom) <= width:
                    cur += atom
                elif cur:
                    out.append(cur.rstrip())
                    cur = ""
                continue
            if cur and font.measure(cur + atom) > width:
                out.append(cur.rstrip())
                cur = ""
            if not cur and font.measure(atom) > width:
                for ch in atom:
                    if cur and font.measure(cur + ch) > width:
                        out.append(cur)
                        cur = ch
                    else:
                        cur += ch
            else:
                cur += atom
        if cur:
            out.append(cur.rstrip())
    return "\n".join(out) or " "


class TutorialWindow(tk.Toplevel):
    WIDTH, HEIGHT = 1120, 760

    def __init__(self, app, section=None):
        super().__init__(app)
        self.app = app
        self.tokens = app.tokens
        self.animations = getattr(app, "animations", True)
        self.title("NeoTry 帮助 · 教程")
        self.geometry(f"{theme.px(self.WIDTH)}x{theme.px(self.HEIGHT)}")
        self.minsize(theme.px(880), theme.px(560))
        self.transient(app)
        try:
            self.configure(bg=self.tokens["bg"])
        except tk.TclError:
            pass

        self._sections = list(TC.SECTIONS)
        self._visible = list(TC.SECTIONS)
        self._index = 0
        self._syncing = False
        self._labels = []
        self._code_images = []
        self._laid_out = False
        self._render_width = 0
        self._resize_job = None

        self._build()
        self.show(TC.section_by_id(section) if section else 0, animate=False)

        self.bind("<Escape>", lambda e: self.close())
        self.bind("<Control-f>", lambda e: self._focus_search())
        self.bind("<Left>", lambda e: None if self._typing() else self.prev())
        self.bind("<Right>", lambda e: None if self._typing() else self.next())
        self.bind("<Prior>", lambda e: fluent.smooth_scroll(self.canvas, -5))
        self.bind("<Next>", lambda e: fluent.smooth_scroll(self.canvas, 5))
        self.bind("<Configure>", self._on_resize)
        try:
            fluent.window_open(self, fluent.NORMAL, fluent.SLIDE)
        except Exception:
            pass
        self.bind("<Destroy>", lambda e: motion.stop_all(self))

    # ------------------------------------------------------------ 布局
    def _build(self):
        t = self.tokens
        self.header = gradient.GradientCanvas(self, colors=(t["hero_a"], t["hero_b"]), height=74)
        self.header.pack(fill="x")
        self.header.bind("<Configure>", lambda e: self._draw_header())

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=14, pady=(10, 0))

        # 左：搜索 + 目录
        left = ttk.Frame(body, width=theme.px(286))
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        ttk.Label(left, text="目录", style="H3.TLabel").pack(anchor="w", pady=(0, 6))
        self.search_var = tk.StringVar()
        entry = ttk.Entry(left, textvariable=self.search_var)
        entry.pack(fill="x")
        entry.bind("<KeyRelease>", lambda e: self._filter())
        self.search_entry = entry
        ttk.Label(left, text="Ctrl+F 搜索关键词", style="Muted.TLabel").pack(anchor="w", pady=(4, 8))

        box = ttk.Frame(left)
        box.pack(fill="both", expand=True)
        self.toc = tk.Listbox(box, relief="flat", bd=0, highlightthickness=0,
                              activestyle="none", exportselection=False,
                              bg=t["panel"], fg=t["sub"],
                              selectbackground=t["sel"], selectforeground=t["sel_fg"],
                              font=(t["font_family"], max(9, int(t["font_size"]))),
                              justify="left")
        vsb = ttk.Scrollbar(box, orient="vertical", command=self.toc.yview)
        self.toc.configure(yscrollcommand=vsb.set)
        self.toc.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.toc.bind("<<ListboxSelect>>", self._on_toc)
        fluent.bind_smooth_wheel(self.toc, units=2)

        # 右：章节标题 + 内容
        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True, padx=(14, 0))
        head = ttk.Frame(right)
        head.pack(fill="x")
        self.title_lbl = ttk.Label(head, text="", style="H2.TLabel")
        self.title_lbl.pack(anchor="w")
        self.sub_lbl = ttk.Label(head, text="", style="Sub.TLabel")
        self.sub_lbl.pack(anchor="w", pady=(2, 6))
        gradient.Divider(right, t).pack(fill="x", pady=(0, 6))

        holder = ttk.Frame(right)
        holder.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(holder, bg=t["bg"], highlightthickness=0, bd=0,
                                yscrollincrement=1)
        vsb2 = ttk.Scrollbar(holder, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb2.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vsb2.pack(side="right", fill="y")
        self.inner = ttk.Frame(self.canvas)
        self.win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        fluent.bind_smooth_wheel(self.canvas, units=48)

        # 底：导航
        foot = ttk.Frame(self)
        foot.pack(fill="x", padx=14, pady=(6, 12))
        self.progress_lbl = ttk.Label(foot, text="", style="Muted.TLabel")
        self.progress_lbl.pack(side="left")
        gradient.PillButton(foot, "关闭", command=self.close, tokens=self.tokens,
                            kind="ghost", height=30).pack(side="right", padx=(6, 0))
        self.btn_next = gradient.PillButton(foot, "下一节 →", command=self.next,
                                            tokens=self.tokens, kind="accent", height=30)
        self.btn_next.pack(side="right", padx=(6, 0))
        self.btn_prev = gradient.PillButton(foot, "← 上一节", command=self.prev,
                                            tokens=self.tokens, kind="ghost", height=30)
        self.btn_prev.pack(side="right", padx=(6, 0))
        gradient.PillButton(foot, "复制本节 Markdown", command=self._copy_section,
                            tokens=self.tokens, kind="soft", height=30, padx=12).pack(side="right")

    # ------------------------------------------------------------ 头部
    def _draw_header(self):
        c, t = self.header, self.tokens
        try:
            w, h = c.winfo_width(), c.winfo_height()
        except tk.TclError:
            return
        if w <= 1:
            w, h = self.WIDTH, 74
        c.delete("ui")
        fam, size = t["font_family"], int(t["font_size"])
        dim = color.fit_contrast(t["muted"], t["hero_a"], 3.2)
        c.create_text(22, h / 2 - 12, text="帮助 · 教程", anchor="w",
                      font=(fam, size + 9, "bold"), fill=t["hero_fg"], tags="ui")
        c.create_text(24, h / 2 + 15, text="基础操作 → 外观动画 → mod 编程 → .don 脚本 · F1 随时打开",
                      anchor="w", font=(fam, max(7, size - 1)), fill=dim, tags="ui")
        gradient.paint_rounded_gradient(c, (0, h - 3, w, h), 0, (t["stripe_a"], t["stripe_b"]),
                                        tags=("ui",), orient="horizontal")
        c.tag_lower("grad")

    def _on_resize(self, event=None):
        if event is not None and event.widget is not self:
            return
        self._draw_header()

    # ------------------------------------------------------------ 目录
    def _fill_toc(self):
        self.toc.delete(0, "end")
        for s in self._visible:
            self.toc.insert("end", "  " + s["title"])
        self._sync_toc_selection()

    def _sync_toc_selection(self):
        self._syncing = True
        try:
            self.toc.selection_clear(0, "end")
            if self._index < len(self._visible):
                self.toc.selection_set(self._index)
                self.toc.activate(self._index)
                self.toc.see(self._index)
        except tk.TclError:
            pass
        self._syncing = False

    def _on_toc(self, _=None):
        if self._syncing:
            return
        sel = self.toc.curselection()
        if not sel:
            return
        idx = sel[0]
        if 0 <= idx < len(self._visible):
            self.show(self._sections.index(self._visible[idx]))

    def _focus_search(self):
        try:
            self.search_entry.focus_set()
        except tk.TclError:
            pass
        return "break"

    def _filter(self):
        q = self.search_var.get()
        self._visible = TC.search_sections(q)
        if not self._visible:
            self._visible = list(self._sections)
        self._fill_toc()
        cur = self._sections[self._index]
        if cur in self._visible:
            self._index = self._visible.index(cur)
            self._sync_toc_selection()

    # ------------------------------------------------------------ 翻页
    def show(self, index, animate=True):
        if not self._sections:
            return
        self._index = max(0, min(index, len(self._sections) - 1))
        if self._visible:
            cur = self._sections[self._index]
            if cur in self._visible:
                self._index_visible = self._visible.index(cur)
            else:
                self._index_visible = 0
        section = self._sections[self._index]
        self.title_lbl.config(text=section["title"])
        self.sub_lbl.config(text=section.get("subtitle", ""))
        self.progress_lbl.config(text=f"{self._index + 1} / {len(self._sections)}")
        self._render(section)
        self._fill_toc()
        try:
            self.canvas.yview_moveto(0.0)
        except tk.TclError:
            pass
        if animate and self.animations:
            try:
                fluent.slide_item(self.canvas, self.win_id, dy=fluent.SLIDE)
            except Exception:
                pass

    def _typing(self):
        """焦点在输入框时不响应左右方向键。"""
        try:
            w = self.focus_get()
        except Exception:
            return False
        if w is None:
            return False
        try:
            return w.winfo_class() in ("Entry", "TEntry", "Text", "TCombobox",
                                       "TSpinbox", "Spinbox", "Listbox")
        except tk.TclError:
            return False

    def prev(self):
        self.show(self._index - 1)

    def next(self):
        self.show(self._index + 1)

    # ------------------------------------------------------------ 渲染
    def _on_inner_configure(self, event=None):
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        except tk.TclError:
            pass

    def _on_canvas_configure(self, event):
        try:
            self.canvas.itemconfigure(self.win_id, width=event.width)
        except tk.TclError:
            return
        # 首次布局时按真实宽度重排一次
        if not self._laid_out and event.width > 320:
            self._laid_out = True
            self.after(16, lambda: self.show(self._index, animate=False))
            return
        # 窗口宽度明显变化时重排正文（自定义断行需要重算）
        if abs(event.width - self._render_width) > 40:
            if self._resize_job is not None:
                try:
                    self.after_cancel(self._resize_job)
                except Exception:
                    pass
            self._resize_job = self.after(160, self._reflow)

    def _reflow(self):
        self._resize_job = None
        try:
            self._render(self._sections[self._index])
        except (tk.TclError, IndexError):
            pass

    def _render(self, section):
        for w in self.inner.winfo_children():
            w.destroy()
        self._labels = []
        width = self.canvas.winfo_width()
        self._render_width = width if width > 1 else 900
        wrap = max(360, self._render_width - 40)
        for block in section["blocks"]:
            try:
                self._block(block, wrap)
            except Exception as e:
                ttk.Label(self.inner, text=f"[渲染失败] {e}", style="Muted.TLabel").pack(anchor="w")
        self.inner.update_idletasks()
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        except tk.TclError:
            pass

    def _label(self, text, style="TLabel", wrap=None, font=None, **kw):
        fam, size = self.tokens["font_family"], int(self.tokens["font_size"])
        f = font or _font(fam, size)
        body = wrap_cjk(text, f, wrap or 800)
        return ttk.Label(self.inner, text=body, style=style, justify="left", wraplength=0, **kw)

    def _block(self, b, wrap):
        kind = b[0]
        fam, size = self.tokens["font_family"], int(self.tokens["font_size"])
        if kind == "h2":
            ttk.Label(self.inner, text=b[1], style="H3.TLabel").pack(anchor="w", pady=(16, 6))
        elif kind == "h3":
            ttk.Label(self.inner, text=b[1],
                      font=(fam, size + 1, "bold")).pack(anchor="w", pady=(10, 4))
        elif kind == "p":
            self._label(b[1], wrap=wrap).pack(anchor="w", fill="x", pady=(0, 6))
        elif kind in ("ul", "ol"):
            for i, item in enumerate(b[1], 1):
                row = ttk.Frame(self.inner)
                row.pack(anchor="w", fill="x", pady=1)
                ttk.Label(row, text=("• " if kind == "ul" else f"{i}. "), style="Accent.TLabel",
                          width=3, anchor="nw").pack(side="left", anchor="n")
                body = wrap_cjk(item, _font(fam, size), wrap - 40)
                ttk.Label(row, text=body, justify="left", wraplength=0).pack(
                    side="left", fill="x", expand=True)
        elif kind in ("note", "tip", "warn"):
            self._callout(kind, b[1], wrap)
        elif kind == "code":
            self._code(b[1], b[2], wrap)
        elif kind == "table":
            self._table(b[1], b[2], wrap)
        elif kind == "keys":
            self._table(["快捷键", "功能"], b[1], wrap)
        elif kind == "demo":
            self._demo_row(b[1], b[2])
        elif kind == "action":
            self._action_row(b[1], b[2], b[3] if len(b) > 3 else "")
        elif kind == "hr":
            gradient.Divider(self.inner, self.tokens).pack(fill="x", pady=12)

    def _callout(self, kind, text, wrap):
        t = self.tokens
        fam, size = t["font_family"], int(t["font_size"])
        color_map = {"note": t["accent"], "tip": t["ok"], "warn": t["warn"]}
        frame = ttk.Frame(self.inner)
        frame.pack(fill="x", pady=6)
        tk.Frame(frame, width=3, bg=color_map[kind]).pack(side="left", fill="y")
        lbl = ttk.Label(frame, text=wrap_cjk(text, _font(fam, size), wrap - 30),
                        justify="left", wraplength=0,
                        background=t["panel"], foreground=t["fg"],
                        padding=(10, 8))
        lbl.pack(side="left", fill="x", expand=True)

    def _code(self, lang, text, wrap):
        t = self.tokens
        card = tk.Frame(self.inner, bg=t["panel"], highlightthickness=1,
                        highlightbackground=t["border"])
        card.pack(fill="x", pady=6)
        head = tk.Frame(card, bg=t["panel"])
        head.pack(fill="x", padx=8, pady=(6, 0))
        tk.Label(head, text=lang or "text", bg=t["panel"], fg=t["muted"],
                 font=("Consolas", 8)).pack(side="left")
        copy_tokens = dict(t, bg=t["panel"])
        gradient.PillButton(head, "复制", command=lambda s=text: self._copy(s),
                            tokens=copy_tokens, kind="ghost", height=22, padx=10,
                            font=(t["font_family"], 8)).pack(side="right")
        lines = text.count("\n") + 1
        txt = tk.Text(card, height=min(max(3, lines), 22), wrap="none",
                      font=("Consolas", 9), relief="flat", bd=0,
                      bg=t["field"], fg=t["fg"], insertbackground=t["fg"],
                      padx=10, pady=8, highlightthickness=0)
        txt.insert("1.0", text)
        txt.configure(state="disabled")
        hsb = ttk.Scrollbar(card, orient="horizontal", command=txt.xview)
        txt.configure(xscrollcommand=hsb.set)
        txt.pack(fill="x", padx=8, pady=(4, 2))
        if lines > 22:
            hsb.pack(fill="x", padx=8, pady=(0, 6))
        else:
            hsb.pack_forget()
        fluent.bind_smooth_wheel(txt, units=2)

    def _table(self, head, rows, wrap):
        t = self.tokens
        frame = tk.Frame(self.inner, bg=t["panel"], highlightthickness=1,
                         highlightbackground=t["border"])
        frame.pack(fill="x", pady=6)
        ncol = max(1, len(head))
        col_w = max(90, int((wrap - 20) / ncol))
        for c, title in enumerate(head):
            tk.Label(frame, text=title, bg=t["panel"], fg=t["sub"], anchor="w",
                     font=(t["font_family"], max(8, int(t["font_size"]) - 1), "bold"),
                     padx=8, pady=5).grid(row=0, column=c, sticky="we")
        tk.Frame(frame, height=1, bg=t["border"]).grid(row=1, column=0, columnspan=ncol, sticky="we")
        for r, row in enumerate(rows, 2):
            for c, cell in enumerate(row):
                tk.Label(frame, text=str(cell), bg=t["panel"], fg=t["fg"], anchor="w",
                         justify="left", wraplength=col_w - 16, padx=8, pady=4,
                         font=(t["font_family"], max(8, int(t["font_size"]) - 1))
                         ).grid(row=r, column=c, sticky="we")
        for c in range(ncol):
            frame.grid_columnconfigure(c, weight=1, minsize=col_w)

    def _demo_row(self, demo_id, desc):
        t = self.tokens
        row = ttk.Frame(self.inner)
        row.pack(fill="x", pady=(8, 4))
        gradient.PillButton(row, "▶ 播放", command=lambda d=demo_id: self._run_demo(d),
                            tokens=self.tokens, kind="soft", height=28, padx=12
                            ).pack(side="left")
        lbl = ttk.Label(row, text=desc, style="Sub.TLabel", wraplength=560)
        self._labels.append((lbl, 0))
        lbl.pack(side="left", padx=(10, 0))

    def _action_row(self, label, action_id, hint):
        row = ttk.Frame(self.inner)
        row.pack(fill="x", pady=(6, 4))
        gradient.PillButton(row, label, command=lambda a=action_id: self._run_action(a),
                            tokens=self.tokens, kind="accent", height=30
                            ).pack(side="left")
        if hint:
            lbl = ttk.Label(row, text=hint, style="Muted.TLabel", wraplength=520)
            self._labels.append((lbl, 0))
            lbl.pack(side="left", padx=(10, 0))

    # ------------------------------------------------------------ 动作
    def _copy(self, text):
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.app.notify("已复制到剪贴板", kind="ok", ms=1400)
        except tk.TclError:
            pass

    def _copy_section(self):
        section = self._sections[self._index]
        self._copy(TC.render_section_markdown(section))

    def _run_action(self, action_id):
        try:
            if action_id == "write_mod":
                self._write_file(C.Paths.mods / "sample_backup.py", TC.SAMPLE_MOD,
                                 "mods/sample_backup.py（重启程序后生效）")
            elif action_id == "write_don":
                self._write_file(C.Paths.helps / "example.don", TC.SAMPLE_DON,
                                 "helps/example.don")
            elif action_id == "open_mods":
                opener.open_file(C.Paths.mods)
            elif action_id == "open_don":
                self.app.don_with(TC.SAMPLE_DON)
                self.app.notify("已打开 .don 面板并预填示例", kind="info")
            elif action_id == "runtime":
                self.app.runtime()
            elif action_id == "info":
                if self.app.sel():
                    self.app.show_info()
                else:
                    self.app.notify("先选中一个文件", kind="info", ms=1500)
            elif action_id == "open_help_md":
                self.app.help()
            else:
                self.app.notify(f"未知操作 {action_id}", kind="warn")
        except Exception as e:
            self.app.notify(f"操作失败：{e}", kind="error")

    def _write_file(self, path: Path, text, label):
        try:
            if path.exists() and not messagebox.askyesno(
                    "覆盖确认", f"{path.name} 已存在，覆盖？", parent=self):
                return
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, "utf-8")
            self.app.notify(f"已写入 {label}", kind="ok", ms=2400)
        except Exception as e:
            self.app.notify(f"写入失败：{e}", kind="error")

    def _run_demo(self, demo_id):
        try:
            if demo_id == "theme":
                self.app.cycle_scheme()
                self.after(420, self._sync_theme)
            elif demo_id == "enter":
                self._demo_window_enter()
            elif demo_id == "toast":
                self.app.notify("Win11 通知：导出完成 · 点击关闭", kind="ok", ms=3000)
            elif demo_id == "spinner":
                self._demo_spinner()
            elif demo_id == "list":
                self._demo_list()
            elif demo_id == "expand":
                self.app.toggle_log()
            elif demo_id == "noop":
                pass
            else:
                self.app.notify(f"未知演示 {demo_id}", kind="warn")
        except Exception as e:
            self.app.notify(f"演示失败：{e}", kind="error")

    def _sync_theme(self):
        """主窗口换肤后同步教程窗口。"""
        try:
            self.tokens = self.app.tokens
            self.configure(bg=self.tokens["bg"])
            self.canvas.configure(bg=self.tokens["bg"])
            self.toc.configure(bg=self.tokens["panel"], fg=self.tokens["sub"],
                               selectbackground=self.tokens["sel"],
                               selectforeground=self.tokens["sel_fg"])
            for btn in (self.btn_prev, self.btn_next):
                btn.set_tokens(self.tokens)
            self.header.set_colors(self.tokens["hero_a"], self.tokens["hero_b"])
            self._draw_header()
            self.show(self._index, animate=False)
        except Exception:
            pass

    # ------------------------------------------------------------ 演示
    def _demo_window_enter(self):
        t = self.tokens
        win = tk.Toplevel(self)
        win.overrideredirect(False)
        win.title("Win11 进入动画")
        win.geometry("420x220+%d+%d" % (self.winfo_rootx() + 120, self.winfo_rooty() + 120))
        win.transient(self)
        win.animations = self.animations
        win.configure(bg=t["bg"])
        gradient.GradientCanvas(win, colors=(t["accent"], t["accent2"]),
                                orient="horizontal", height=4).pack(fill="x")
        tk.Label(win, text="淡入 + 上滑 24px", bg=t["bg"], fg=t["fg"],
                 font=(t["font_family"], 13, "bold")).pack(pady=(28, 6))
        tk.Label(win, text="250ms · fluent_enter", bg=t["bg"], fg=t["muted"],
                 font=(t["font_family"], 9)).pack()
        fluent.window_open(win, fluent.NORMAL, fluent.SLIDE)
        self.after(1600, lambda: fluent.window_close(win, fluent.QUICK, destroy=True))

    def _demo_spinner(self):
        t = self.tokens
        win = tk.Toplevel(self)
        win.title("忙碌环")
        win.geometry("320x160+%d+%d" % (self.winfo_rootx() + 160, self.winfo_rooty() + 160))
        win.transient(self)
        win.animations = self.animations
        win.configure(bg=t["bg"])
        ring = fluent.BusyRing(win, size=42, tokens=t, width=4)
        ring.pack(pady=(34, 10))
        tk.Label(win, text="后台任务进行中…", bg=t["bg"], fg=t["sub"],
                 font=(t["font_family"], 10)).pack()
        ring.start()
        fluent.window_open(win, fluent.QUICK, 10)
        def end():
            ring.stop()
            fluent.window_close(win, fluent.FAST, destroy=True)
        self.after(2400, end)

    def _demo_list(self):
        t = self.tokens
        win = tk.Toplevel(self)
        win.title("列表错落出现")
        win.geometry("460x320+%d+%d" % (self.winfo_rootx() + 140, self.winfo_rooty() + 140))
        win.transient(self)
        win.animations = self.animations
        win.configure(bg=t["bg"])
        from .widgets import Table
        table = Table(win, tokens=t, animations=True)
        table.pack(fill="both", expand=True, padx=10, pady=10)
        rows = [{"path": f"demo://{i}.txt", "name": f"文件 {i:02d}.txt", "size": f"{i * 128}",
                 "type": ".txt", "mtime": "2026-12-12 14:00"} for i in range(1, 26)]
        table.set_rows(rows, animate=True)
        fluent.window_open(win, fluent.QUICK, 12)
        self.after(2600, lambda: fluent.window_close(win, fluent.QUICK, destroy=True))

    # ------------------------------------------------------------ 关闭
    def close(self):
        try:
            if self.animations:
                fluent.window_close(self, fluent.QUICK, destroy=True)
                return
        except Exception:
            pass
        self.destroy()
