# -*- coding: utf-8 -*-
"""「教程」对话框：联网汇总软件用法/游戏玩法，预览并导出 .md / .pptx。"""
from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import guide, webinfo


class GuideDialog(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("NeoTry · 软件 / 游戏教程")
        self.geometry("820x640")
        self.minsize(680, 520)
        self.transient(app)
        try:
            self.attributes("-topmost", True)
            self.after(300, lambda: self.attributes("-topmost", False))
        except tk.TclError:
            pass
        self.guide = None
        self.markdown = ""
        self._queue = queue.Queue()
        self._busy = False
        self._paths = list(app.sel() or [])
        self._build()
        self._prefill()
        self.after(200, self.generate)
        self.after(120, self._poll)

    # ---------------------------------------------------------------- UI
    def _build(self):
        t = self.app.tokens
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        row = ttk.Frame(outer)
        row.pack(fill="x")
        ttk.Label(row, text="软件 / 游戏名称").pack(side="left")
        self.name_var = tk.StringVar()
        entry = ttk.Entry(row, textvariable=self.name_var, width=34)
        entry.pack(side="left", padx=8)
        entry.bind("<Return>", lambda e: self.generate())
        ttk.Label(row, text="类型").pack(side="left", padx=(8, 2))
        self.kind_var = tk.StringVar(value="自动")
        ttk.Combobox(row, textvariable=self.kind_var, width=7, state="readonly",
                     values=("自动", "软件", "游戏")).pack(side="left")
        ttk.Label(row, text="教程关键词").pack(side="left", padx=(10, 2))
        self.keyword_var = tk.StringVar()
        kw = ttk.Entry(row, textvariable=self.keyword_var, width=16)
        kw.pack(side="left")
        kw.bind("<Return>", lambda e: self.generate())

        btns = ttk.Frame(outer)
        btns.pack(fill="x", pady=(8, 6))
        self.btn_search = ttk.Button(btns, text="✦ 联网搜索并生成", style="Accent.TButton",
                                     command=self.generate)
        self.btn_search.pack(side="left")
        self.btn_md = ttk.Button(btns, text="保存 .md", style="Tool.TButton",
                                 command=self.save_md)
        self.btn_md.pack(side="left", padx=6)
        self.btn_ppt = ttk.Button(btns, text="生成 .pptx", style="Tool.TButton",
                                  command=self.save_pptx)
        self.btn_ppt.pack(side="left")
        self.btn_video = ttk.Button(btns, text="▶ 视频教学", style="Tool.TButton",
                                    command=self.show_videos, state="disabled")
        self.btn_video.pack(side="left", padx=6)
        ttk.Button(btns, text="资源库", style="Tool.TButton",
                   command=self.open_resources).pack(side="left")
        self.btn_copy = ttk.Button(btns, text="复制 Markdown", style="Tool.TButton",
                                   command=self.copy_md)
        self.btn_copy.pack(side="left", padx=6)

        self.status = ttk.Label(outer, text="准备就绪", style="Muted.TLabel")
        self.status.pack(fill="x", pady=(2, 6))

        wrap = ttk.Frame(outer)
        wrap.pack(fill="both", expand=True)
        self.text = tk.Text(wrap, wrap="word", bd=0, highlightthickness=0,
                            bg=t.get("panel", "#141a2e"), fg=t.get("fg", "#e6e9f2"),
                            insertbackground=t.get("fg", "#e6e9f2"),
                            padx=10, pady=8, font=("Microsoft YaHei UI", 10))
        sb = ttk.Scrollbar(wrap, command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        self.text.insert("1.0", "正在准备…")
        self.text.configure(state="disabled")

    def _prefill(self):
        if self._paths:
            p = Path(self._paths[0])
            name = ""
            try:
                from . import webinfo as wi
                local = wi.local_info(p)
                name = (local.get("version") or {}).get("ProductName") or p.stem
            except Exception:
                name = p.stem
            self.name_var.set(name)

    # ---------------------------------------------------------------- 逻辑
    def _kind(self):
        value = self.kind_var.get()
        return {"软件": "software", "游戏": "game"}.get(value, "auto")

    def generate(self):
        if self._busy:
            return
        name = self.name_var.get().strip()
        path = self._paths[0] if self._paths else None
        if not name and not path:
            self._set_status("请输入软件/游戏名称")
            return
        self._busy = True
        self._enable(False)
        self._set_status("正在联网检索官网、用法与技巧…")
        kind = self._kind()          # 必须在主线程读取 Tk 变量
        keywords = self.keyword_var.get().strip()

        def work():
            try:
                data = guide.collect(name=name or Path(path).stem,
                                     path=path if name == "" or path else path,
                                     kind=kind, online=True, timeout=8.0,
                                     keywords=keywords)
                md = guide.to_markdown(data)
                self._queue.put(("ok", data, md))
            except Exception as exc:
                self._queue.put(("err", str(exc), ""))

        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        try:
            while True:
                item = self._queue.get_nowait()
                if item[0] == "ok":
                    self.guide, self.markdown = item[1], item[2]
                    self._show(item[2])
                    vids = (self.guide or {}).get("videos") or []
                    self.btn_video.configure(state="normal" if vids else "disabled")
                    official = (self.guide.get("official") or {})
                    self._set_status(
                        f"完成：{self.guide['title']} · 官网 "
                        f"{'已确认' if official.get('url') else '未确认'} · "
                        f"参考 {len(self.guide.get('refs', []))} 条 · "
                        f"视频 {sum(1 for v in vids if v.get('kind') == 'video')} 个")
                    if vids:
                        self.after(300, self.show_videos)
                else:
                    self._show("生成失败：" + item[1])
                    self._set_status("生成失败")
                self._busy = False
                self._enable(True)
        except queue.Empty:
            pass
        self.after(150, self._poll)

    def _show(self, text):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.text.configure(state="disabled")

    def _set_status(self, text):
        self.status.configure(text=text)

    def _enable(self, on):
        state = "normal" if on else "disabled"
        for btn in (self.btn_search, self.btn_md, self.btn_ppt, self.btn_copy):
            btn.configure(state=state)

    def show_videos(self):
        vids = (self.guide or {}).get("videos") or []
        if not vids:
            return
        try:
            from .videodialog import VideoPickDialog
            VideoPickDialog(self.app, vids,
                            query=(self.guide or {}).get("query", ""), parent=self)
        except Exception as exc:
            self._set_status("视频窗口不可用：" + str(exc))

    def open_resources(self):
        try:
            from .extradialogs import ResourceDialog
            category = "游戏" if self.kind_var.get() == "游戏" else "软件"
            ResourceDialog(self.app, query=self.name_var.get().strip(), category=category)
        except Exception as exc:
            self._set_status("资源库不可用：" + str(exc))

    # ---------------------------------------------------------------- 导出
    def _default_dir(self):
        d = Path.home() / "Documents" / "NeoTry 指南"
        try:
            d.mkdir(parents=True, exist_ok=True)
        except OSError:
            d = Path.home()
        return d

    def _safe_name(self):
        name = (self.guide or {}).get("title") or self.name_var.get() or "NeoTry 指南"
        bad = '<>:"/\\|?*\n\r\t'
        return "".join("_" if ch in bad else ch for ch in name).strip() or "NeoTry 指南"

    def save_md(self):
        if not self.markdown:
            return
        path = filedialog.asksaveasfilename(
            parent=self, title="保存 Markdown", defaultextension=".md",
            initialdir=str(self._default_dir()), initialfile=self._safe_name() + ".md",
            filetypes=[("Markdown", "*.md"), ("所有文件", "*.*")])
        if not path:
            return
        Path(path).write_text(self.markdown, encoding="utf-8")
        self.app.notify("已保存 Markdown：" + Path(path).name, kind="ok", ms=2600)
        self._set_status("已保存：" + path)

    def save_pptx(self):
        if not self.guide:
            return
        path = filedialog.asksaveasfilename(
            parent=self, title="生成 PPTX", defaultextension=".pptx",
            initialdir=str(self._default_dir()), initialfile=self._safe_name() + ".pptx",
            filetypes=[("PowerPoint", "*.pptx"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            guide.to_pptx(self.guide, path)
        except Exception as exc:
            messagebox.showerror("生成 PPTX 失败", str(exc), parent=self)
            return
        self.app.notify("已生成 PPTX：" + Path(path).name, kind="ok", ms=2600)
        self._set_status("已生成：" + path)
        try:
            os.startfile(path)      # 生成后用默认程序打开
        except OSError:
            pass

    def copy_md(self):
        if not self.markdown:
            return
        self.clipboard_clear()
        self.clipboard_append(self.markdown)
        self._set_status("Markdown 已复制到剪贴板")
