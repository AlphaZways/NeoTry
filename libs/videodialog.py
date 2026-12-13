# -*- coding: utf-8 -*-
"""视频教程选择框：列出 B 站/抖音等视频，询问在线观看或下载。"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import fluent, winopen


def _ytdlp():
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    try:
        import yt_dlp  # noqa: F401
        return [sys.executable, "-m", "yt_dlp"]
    except Exception:
        return None


class VideoPickDialog(tk.Toplevel):
    """视频教程列表 + 在线观看 / 下载。"""

    def __init__(self, app, videos, query="", parent=None):
        super().__init__(parent or app)
        self.app = app
        self.videos = list(videos or [])
        self.query = query
        self.title("视频教程 · 在线观看或下载")
        self.geometry("760x420")
        self.minsize(640, 320)
        self.transient(parent or app)
        try:
            self.attributes("-topmost", True)
            self.after(320, lambda: self.attributes("-topmost", False))
        except tk.TclError:
            pass
        self._build()
        try:
            fluent.window_open(self, fluent.NORMAL, fluent.SLIDE_DIALOG)
        except Exception:
            pass

    def _build(self):
        t = self.app.tokens
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)
        real = sum(1 for v in self.videos if v.get("kind") == "video")
        ttk.Label(
            outer,
            text=f"找到 {len(self.videos)} 个视频/平台入口"
                 + (f"（{real} 个可直接播放）" if real else "")
                 + "，是否在线观看或下载？",
            style="Bold.TLabel" if "Bold.TLabel" in ttk.Style().map("TLabel") or True else "TLabel",
        ).pack(anchor="w")
        ttk.Label(outer, text=f"检索：{self.query}",
                  style="Muted.TLabel").pack(anchor="w", pady=(0, 8))

        wrap = ttk.Frame(outer)
        wrap.pack(fill="both", expand=True)
        cols = ("platform", "title", "author", "duration", "play")
        self.tv = ttk.Treeview(wrap, columns=cols, show="headings", height=9)
        for key, label, width in (("platform", "平台", 80), ("title", "标题", 330),
                                  ("author", "UP 主", 110), ("duration", "时长", 80),
                                  ("play", "播放", 80)):
            self.tv.heading(key, text=label)
            self.tv.column(key, width=width, anchor="w")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tv.pack(side="left", fill="both", expand=True)
        for v in self.videos:
            self.tv.insert("", "end", values=(
                v.get("platform_name") or v.get("platform", ""),
                v.get("title", ""), v.get("author", ""),
                v.get("duration", ""), v.get("play", "")))
        if self.videos:
            first = self.tv.get_children()[0]
            self.tv.selection_set(first)
            self.tv.focus(first)
        self.tv.bind("<Double-1>", lambda e: self.online())

        foot = ttk.Frame(outer)
        foot.pack(fill="x", pady=(10, 0))
        ttk.Button(foot, text="▶ 在线观看", style="Accent.TButton",
                   command=self.online).pack(side="left")
        ttk.Button(foot, text="⬇ 下载视频", style="Tool.TButton",
                   command=self.download).pack(side="left", padx=6)
        ttk.Button(foot, text="复制链接", style="Tool.TButton",
                   command=self.copy).pack(side="left")
        ttk.Button(foot, text="关闭", style="Ghost.TButton",
                   command=self.destroy).pack(side="right")
        self.status = ttk.Label(foot, text="", style="Muted.TLabel")
        self.status.pack(side="right", padx=8)

    # ---------------------------------------------------------------- 操作
    def _selected(self):
        sel = self.tv.selection()
        if not sel:
            return None
        idx = self.tv.index(sel[0])
        return self.videos[idx] if 0 <= idx < len(self.videos) else None

    def online(self):
        v = self._selected()
        if not v:
            return
        ok, err = winopen.open_url(v["url"])
        if not ok:
            messagebox.showerror(
                "无法打开浏览器",
                (err or "系统没有找到可用的默认浏览器")
                + "\n\n可点「复制链接」粘贴到浏览器中打开。", parent=self)
            return
        self.status.configure(text="已在浏览器打开")
        try:
            self.app.notify(f"正在播放：{v.get('title', '')[:24]}", kind="ok", ms=2000)
        except Exception:
            pass

    def download(self):
        v = self._selected()
        if not v:
            return
        folder = filedialog.askdirectory(parent=self, title="选择下载目录",
                                         initialdir=str(Path.home() / "Downloads"))
        if not folder:
            return
        cmd = _ytdlp()
        if cmd:
            out = str(Path(folder) / "%(title)s.%(ext)s")
            try:
                subprocess.Popen(
                    cmd + [v["url"], "-o", out, "--no-playlist", "--newline"],
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.status.configure(text="已开始后台下载…")
                try:
                    self.app.notify("视频开始下载，保存在：" + folder, kind="ok", ms=3000)
                except Exception:
                    pass
                return
            except Exception as exc:
                messagebox.showerror("下载失败", str(exc), parent=self)
                return
        # 没有 yt-dlp：保存链接文件并打开浏览器
        if not messagebox.askyesno(
                "未安装 yt-dlp",
                "未检测到 yt-dlp，无法直接下载视频。\n\n是否保存 .url 链接文件并在线观看？",
                parent=self):
            return
        name = "".join(ch if ch not in '<>:"/\\|?*' else "_" for ch in v.get("title", "video"))[:60]
        target = Path(folder) / (name + ".url")
        try:
            target.write_text("[InternetShortcut]\nURL=" + v["url"] + "\n", encoding="utf-8")
            self.status.configure(text="已保存链接：" + target.name)
            winopen.open_url(v["url"])
        except Exception as exc:
            messagebox.showerror("保存失败", str(exc), parent=self)

    def copy(self):
        v = self._selected()
        if not v:
            return
        self.clipboard_clear()
        self.clipboard_append(v["url"])
        self.status.configure(text="链接已复制")
