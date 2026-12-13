# -*- coding: utf-8 -*-
"""右侧「情报」面板：选中文件后自动聚合本地信息、内置知识库与联网结果。

显示顺序：识别结果 → 基本信息 → 校验 → 版本资源 → 运行库 → 官网 → 用法 → 在线结果。
联网在后台线程进行，不阻塞界面；断网时只显示本地信息并给出明确提示。
"""
from __future__ import annotations

import queue
import threading
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox

from . import fluent, gradient, motion, webinfo, winopen


class InfoPanel(ttk.Frame):
    def __init__(self, parent, tokens=None, app=None):
        super().__init__(parent)
        self.tokens = tokens or {}
        self.app = app
        self.path = None
        self.data = None
        self._job = None
        self._gen = 0
        self._cache = {}
        self._key = None
        self._build()

    # ------------------------------------------------------------ 结构
    def _build(self):
        t = self.tokens
        head = ttk.Frame(self)
        head.pack(fill="x", padx=10, pady=(10, 4))
        self.title_lbl = ttk.Label(head, text="文件情报", style="H3.TLabel")
        self.title_lbl.pack(anchor="w")
        self.status_lbl = ttk.Label(head, text="选中文件后自动获取官网 / 运行库 / 用法",
                                    style="Muted.TLabel", wraplength=320, justify="left")
        self.status_lbl.pack(anchor="w", pady=(2, 0))
        self.ring = fluent.BusyRing(head, size=14, tokens=t)
        self.ring_visible = False

        holder = ttk.Frame(self)
        holder.pack(fill="both", expand=True, padx=4, pady=4)
        self.canvas = tk.Canvas(holder, bg=t["bg"], highlightthickness=0, bd=0,
                                yscrollincrement=1)
        vsb = ttk.Scrollbar(holder, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.inner = ttk.Frame(self.canvas)
        self.win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)
        fluent.bind_smooth_wheel(self.canvas, units=40)

        foot = ttk.Frame(self)
        foot.pack(fill="x", padx=10, pady=(0, 10))
        gradient.PillButton(foot, "重新获取", command=self.refresh, tokens=t,
                            kind="soft", height=26, padx=10,
                            font=(t.get("font_family"), 8)).pack(side="left")
        gradient.PillButton(foot, "打开官网", command=self.open_official, tokens=t,
                            kind="accent", height=26, padx=10,
                            font=(t.get("font_family"), 8)).pack(side="left", padx=6)
        gradient.PillButton(foot, "复制摘要", command=self.copy_summary, tokens=t,
                            kind="ghost", height=26, padx=10,
                            font=(t.get("font_family"), 8)).pack(side="left")
        gradient.PillButton(foot, "生成教程", command=self.open_guide, tokens=t,
                            kind="ghost", height=26, padx=10,
                            font=(t.get("font_family"), 8)).pack(side="left", padx=6)

    def _on_inner(self, _=None):
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        except tk.TclError:
            pass

    def _on_canvas(self, event):
        try:
            self.canvas.itemconfigure(self.win_id, width=event.width)
        except tk.TclError:
            return
        for lbl, pad in getattr(self, "_labels", []):
            try:
                lbl.configure(wraplength=max(120, event.width - 24 - pad))
            except tk.TclError:
                pass

    # ------------------------------------------------------------ 对外
    def show(self, path, auto=True):
        p = Path(path)
        self.path = p
        self.title_lbl.config(text=p.name or str(p))
        self.data = None
        self._clear_body()
        self._gen += 1
        gen = self._gen
        self._cancel_job()
        try:
            st = p.stat()
            self._key = (str(p), st.st_size, st.st_mtime_ns)
        except OSError:
            self._key = (str(p), 0, 0)
        cached = self._cache.get(self._key)
        if cached is not None:
            self.data = cached
            self._set_status("缓存结果（同一文件不重复计算）")
            self._render(cached)
            return
        self._set_status("准备获取情报…")
        if auto:
            self._job = self.after(280, lambda: self._start(gen))

    def refresh(self):
        if self.path is not None:
            self.show(self.path, auto=True)

    def set_tokens(self, tokens):
        self.tokens = tokens or {}
        try:
            self.configure(bg=self.tokens.get("bg"))
            self.canvas.configure(bg=self.tokens.get("bg"))
        except tk.TclError:
            pass
        self.ring.set_tokens(self.tokens)
        if self.data:
            self._render(self.data)
        else:
            self._clear_body()
            self._placeholder()

    def open_guide(self):
        app = getattr(self, "app", None)
        if app is not None and hasattr(app, "open_guide"):
            app.open_guide()

    def open_official(self):
        url = ((self.data or {}).get("official") or {}).get("url")
        if not url:
            kb = (self.data or {}).get("kb") or {}
            url = kb.get("official")
        if not url:
            self._notify("还没有拿到官网地址，稍等一下或点「重新获取」", kind="warn")
            return
        ok, err = winopen.open_url(url)
        if ok:
            self._notify("已在浏览器打开官网", kind="ok", ms=1500)
        else:
            self._notify(f"打开失败：{err}", kind="error")

    def copy_summary(self):
        if not self.data:
            self._notify("暂无内容可复制", kind="warn")
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(webinfo.summary(self.data))
            self._notify("摘要已复制", kind="ok", ms=1500)
        except tk.TclError:
            pass

    # ------------------------------------------------------------ 异步获取
    def _start(self, gen):
        self._job = None
        if gen != self._gen or self.path is None:
            return
        self._set_status("正在读取本地信息…")
        self._show_ring(True)
        path = self.path
        is_dir = False
        try:
            is_dir = path.is_dir()
        except OSError:
            pass

        events = queue.Queue()

        def work():
            try:
                local_data = webinfo.lookup(path, online=False)
            except Exception:
                local_data = None
            if local_data is not None:
                events.put(("partial", local_data))
            if is_dir:
                data = local_data or {"status": "local", "local": {}, "kb": None}
            else:
                try:
                    data = webinfo.lookup(path, online=True,
                                          local=(local_data or {}).get("local"))
                except Exception as e:
                    data = {"status": "error", "error": str(e), "local": {}, "kb": None}
            events.put(("done", data))

        threading.Thread(target=work, daemon=True).start()

        def poll():
            if gen != self._gen:
                return
            finished = False
            try:
                while True:
                    kind, payload = events.get_nowait()
                    if kind == "partial":
                        self._partial(gen, payload)
                    else:
                        finished = True
                        self._done(gen, payload)
            except queue.Empty:
                pass
            if not finished:
                try:
                    self.after(70, poll)
                except tk.TclError:
                    pass

        try:
            self.after(70, poll)
        except tk.TclError:
            pass

    def _partial(self, gen, data):
        """本地信息先出，联网结果稍后补上（避免看空白等网络）。"""
        if gen != self._gen:
            return
        self.data = data
        self._render(data)
        if data.get("status") != "offline":
            self._set_status("已显示本地信息，正在联网检索…")

    def _done(self, gen, data):
        if gen != self._gen:
            return
        self._show_ring(False)
        self.data = data
        if self._key is not None:
            self._cache[self._key] = data
            while len(self._cache) > 48:
                self._cache.pop(next(iter(self._cache)))
        status = data.get("status")
        text = {"ok": "已联网更新", "cached": "使用缓存（7 天内）",
                "offline": "离线：仅本地信息与内置知识库",
                "offline-cache": "离线：显示上一次缓存",
                "local": "仅本地信息", "error": "获取失败"}.get(status, status or "")
        if data.get("stale"):
            text += " · 可能过期"
        query = (data.get("query") or "").strip()
        if query and data.get("status") in ("ok", "cached"):
            text += f" · 检索：{query[:28]}"
        self._set_status(text)
        self._render(data)

    def _cancel_job(self):
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None

    def _show_ring(self, on):
        try:
            if on and not self.ring_visible:
                self.ring.pack(side="right", padx=(6, 0))
                self.ring.start()
                self.ring_visible = True
            elif not on and self.ring_visible:
                self.ring.stop()
                self.ring.pack_forget()
                self.ring_visible = False
        except tk.TclError:
            pass

    # ------------------------------------------------------------ 渲染
    def _clear_body(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self._labels = []

    def _set_status(self, text):
        try:
            self.status_lbl.config(text=text)
        except tk.TclError:
            pass

    def _notify(self, text, kind="info", ms=2000):
        if self.app is not None:
            try:
                self.app.notify(text, kind=kind, ms=ms)
            except Exception:
                pass

    def _placeholder(self):
        t = self.tokens
        ttk.Label(self.inner, text="选中一个文件，右侧会自动汇总：\n\n"
                                   "· 本地信息与 sha256\n"
                                   "· 官网 / 下载入口\n"
                                   "· 需要的运行库\n"
                                   "· 用法与在线结果",
                  style="Muted.TLabel", justify="left").pack(anchor="w", padx=6, pady=10)

    def _section(self, title):
        ttk.Label(self.inner, text=title, style="H3.TLabel").pack(
            anchor="w", padx=6, pady=(10, 3))
        gradient.Divider(self.inner, self.tokens).pack(fill="x", padx=6, pady=(0, 4))
        body = ttk.Frame(self.inner)
        body.pack(fill="x", padx=6)
        return body

    def _kv(self, parent, key, value, width=300):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=1)
        ttk.Label(row, text=key, style="Muted.TLabel", width=8, anchor="nw").pack(side="left", anchor="n")
        lbl = ttk.Label(row, text=str(value), justify="left", wraplength=width)
        lbl.pack(side="left", fill="x", expand=True)
        self._labels.append((lbl, 0))
        return lbl

    def _render(self, data):
        self._clear_body()
        local = data.get("local") or {}
        kb = data.get("kb") or {}
        t = self.tokens

        # 识别
        box = self._section("识别结果")
        if kb:
            ttk.Label(box, text=kb.get("name", ""), font=(t["font_family"],
                      int(t["font_size"]), "bold")).pack(anchor="w")
            ttk.Label(box, text=f"{kb.get('vendor', '')} · 内置知识库", style="Muted.TLabel").pack(anchor="w")
        else:
            ttk.Label(box, text="未匹配到内置条目", style="Muted.TLabel").pack(anchor="w")
            ttk.Label(box, text="已尝试联网检索，结果见下方「在线结果」",
                      style="Muted.TLabel", wraplength=300, justify="left").pack(anchor="w")

        # 基本信息
        box = self._section("基本信息")
        self._kv(box, "类型", local.get("ext") or ("文件夹" if local.get("is_dir") else "无扩展名"))
        self._kv(box, "大小", f"{local.get('size', 0):,} 字节")
        self._kv(box, "修改", local.get("mtime", "-"))
        self._kv(box, "路径", local.get("path", "-"))
        if local.get("error"):
            self._kv(box, "错误", local["error"])

        # 校验
        if local.get("sha256"):
            box = self._section("校验")
            val = ttk.Label(box, text=local["sha256"], font=("Consolas", 8),
                            wraplength=280, justify="left")
            val.pack(anchor="w")
            gradient.PillButton(box, "复制 sha256", kind="ghost", height=22, padx=8,
                                tokens=dict(t, bg=t["panel"]),
                                font=(t["font_family"], 8),
                                command=lambda s=local["sha256"]: self._copy(s)).pack(anchor="w", pady=2)

        # 版本资源
        ver = local.get("version") or {}
        if ver:
            box = self._section("版本信息")
            for key in ("ProductName", "FileDescription", "CompanyName", "FileVersion"):
                if ver.get(key):
                    self._kv(box, key, ver[key])

        # 运行库
        runtimes = data.get("runtime") or []
        if runtimes:
            box = self._section("运行库")
            for item in runtimes:
                ttk.Label(box, text="· " + str(item), wraplength=300, justify="left").pack(anchor="w")
            if callable(getattr(self.app, "runtime", None)):
                gradient.PillButton(box, "运行库体检", kind="soft", height=24, padx=10,
                                    tokens=dict(t, bg=t["bg"]),
                                    font=(t["font_family"], 8),
                                    command=self.app.runtime).pack(anchor="w", pady=4)

        # 官网
        official = data.get("official") or {}
        conf = {"kb": "内置知识库", "vendor": "厂商域名", "known": "已知官方域名",
                "search": "搜索结果未核实"}.get(official.get("confidence"), "")
        box = self._section("官网" + (f" · {conf}" if conf else ""))
        if official.get("url"):
            ttk.Label(box, text=official.get("title") or official["url"],
                      wraplength=300, justify="left").pack(anchor="w")
            link = ttk.Label(box, text=official["url"], style="Accent.TLabel",
                             wraplength=300, justify="left", cursor="hand2")
            link.pack(anchor="w")
            link.bind("<Button-1>", lambda e, u=official["url"]: self._open(u))
            note = data.get("official_note")
            if note:
                ttk.Label(box, text=note, style="Muted.TLabel",
                          wraplength=300, justify="left").pack(anchor="w", pady=(2, 0))
        else:
            ttk.Label(box, text=data.get("official_note") or "未确认官网",
                      style="Muted.TLabel", wraplength=300,
                      justify="left").pack(anchor="w")
            ttk.Label(box, text="可查看下方搜索结果，或手动搜索软件名 + 官网。",
                      style="Muted.TLabel", wraplength=300,
                      justify="left").pack(anchor="w")

        # 用法
        if data.get("usage"):
            src = {"kb": "内置知识库", "local": "本地识别",
                   "web": "网络摘要（未核实）"}.get(data.get("usage_source"), "")
            box = self._section("用法" + (f" · {src}" if src else ""))
            lbl = ttk.Label(box, text=data["usage"], wraplength=300, justify="left")
            lbl.pack(anchor="w")
            self._labels.append((lbl, 0))

        # 在线结果
        web = data.get("web") or []
        if web:
            box = self._section("在线结果")
            for hit in web[:6]:
                title = (hit.get("title") or "")[:70]
                url = hit.get("url", "")
                lbl = ttk.Label(box, text=title, style="Accent.TLabel", wraplength=300,
                                justify="left", cursor="hand2")
                lbl.pack(anchor="w", pady=(3, 0))
                lbl.bind("<Button-1>", lambda e, u=url: self._open(u))
                if hit.get("snippet"):
                    sn = ttk.Label(box, text=hit["snippet"][:160], style="Muted.TLabel",
                                   wraplength=300, justify="left")
                    sn.pack(anchor="w")
                    self._labels.append((sn, 0))

        if not local and not kb and not web:
            self._placeholder()

    def _copy(self, text):
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._notify("已复制", kind="ok", ms=1200)
        except tk.TclError:
            pass

    def _open(self, url):
        ok, err = winopen.open_url(url)
        if not ok:
            self._notify(f"打开失败：{err}", kind="error")
