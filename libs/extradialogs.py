# -*- coding: utf-8 -*-
"""资源库、加密保险箱、ZIP 密码恢复对话框。"""
from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import extras, fluent, winopen


class ResourceDialog(tk.Toplevel):
    def __init__(self, app, query="", category="游戏"):
        super().__init__(app)
        self.app = app
        self.category = category if category in extras.CATEGORY_KEYS else "游戏"
        self.title("资源库 · 游戏 / 小说 / 漫画 / 动画 / 电影 / 音乐")
        self.geometry("860x480")
        self.transient(app)
        try:
            fluent.window_open(self, fluent.NORMAL, fluent.SLIDE_DIALOG)
        except Exception:
            pass
        self._build()
        if query:
            self.query_var.set(query)
        self.after(150, self.search)

    def _build(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)
        row = ttk.Frame(outer)
        row.pack(fill="x")
        ttk.Label(row, text="分类").pack(side="left")
        self.cat_var = tk.StringVar(value=self.category)
        ttk.Combobox(row, textvariable=self.cat_var, values=extras.CATEGORY_KEYS,
                     state="readonly", width=10).pack(side="left", padx=(4, 10))
        ttk.Label(row, text="关键词").pack(side="left")
        self.query_var = tk.StringVar()
        e = ttk.Entry(row, textvariable=self.query_var, width=36)
        e.pack(side="left", padx=6)
        e.bind("<Return>", lambda _e: self.search())
        ttk.Button(row, text="搜索资源", style="Accent.TButton",
                   command=self.search).pack(side="left")

        wrap = ttk.Frame(outer)
        wrap.pack(fill="both", expand=True, pady=(8, 0))
        self.tv = ttk.Treeview(wrap, columns=("name", "kind", "url"), show="headings",
                               height=12)
        for col, text, width in (("name", "名称", 300), ("kind", "来源", 80),
                                 ("url", "链接", 400)):
            self.tv.heading(col, text=text)
            self.tv.column(col, width=width, anchor="w")
        sb = ttk.Scrollbar(wrap, command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tv.pack(side="left", fill="both", expand=True)
        self.tv.bind("<Double-1>", lambda _e: self.open_selected())

        foot = ttk.Frame(outer)
        foot.pack(fill="x", pady=(8, 0))
        ttk.Button(foot, text="打开", style="Accent.TButton",
                   command=self.open_selected).pack(side="left")
        ttk.Button(foot, text="复制链接", command=self.copy_selected).pack(side="left", padx=6)
        ttk.Button(foot, text="关闭", command=self.destroy).pack(side="right")
        self.status = ttk.Label(foot, text="", style="Muted.TLabel")
        self.status.pack(side="right", padx=8)

    def search(self):
        q = self.query_var.get().strip()
        if not q:
            self.status.configure(text="请输入关键词")
            return
        self.status.configure(text="搜索中…")
        cat = self.cat_var.get()

        def job(_prog):
            return extras.search_resources(q, cat)

        def done(data):
            self.tv.delete(*self.tv.get_children())
            for item in data.get("links", []):
                kind = {"platform": "平台", "video": "视频", "web": "网页"}.get(
                    item.get("kind"), "网页")
                self.tv.insert("", "end", values=(item.get("name", ""), kind,
                                                  item.get("url", "")))
            self.status.configure(text="共 %d 条" % len(data.get("links", [])))

        self.app.queue.run(job, on_done=done, name="资源搜索")

    def _selected(self):
        sel = self.tv.selection()
        if not sel:
            return None
        return self.tv.item(sel[0], "values")

    def open_selected(self):
        vals = self._selected()
        if not vals:
            return
        ok, err = winopen.open_url(vals[2])
        if not ok:
            messagebox.showerror("打开失败", err, parent=self)

    def copy_selected(self):
        vals = self._selected()
        if not vals:
            return
        self.clipboard_clear()
        self.clipboard_append(vals[2])
        self.status.configure(text="链接已复制")


class VaultDialog(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("加密保险箱 · 文件夹 → 未知文件")
        self.geometry("620x330")
        self.transient(app)
        try:
            fluent.window_open(self, fluent.NORMAL, fluent.SLIDE_DIALOG)
        except Exception:
            pass
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="一键把文件夹压缩并加密成 .neox（系统不认识的文件类型）",
                  style="H2.TLabel" if "H2.TLabel" in ttk.Style().map("TLabel") or True else "TLabel").pack(anchor="w")
        ttk.Label(outer, text="加密算法：PBKDF2 + Fernet(AES-128-CBC+HMAC)，需密码才能还原",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 12))
        ttk.Button(outer, text="选择文件夹并加密", style="Accent.TButton",
                   command=self.pack_folder).pack(anchor="w", pady=4)
        ttk.Button(outer, text="恢复 .neox 文件", style="Tool.TButton",
                   command=self.unpack).pack(anchor="w", pady=4)
        self.status = ttk.Label(outer, text="", style="Muted.TLabel")
        self.status.pack(anchor="w", pady=(12, 0))
        ttk.Button(outer, text="关闭", command=self.destroy).pack(side="bottom", anchor="e")

    def _password(self, title):
        p1 = simpledialog.askstring(title, "设置密码：", show="*", parent=self)
        if not p1:
            return ""
        p2 = simpledialog.askstring(title, "再次输入密码：", show="*", parent=self)
        if p1 != p2:
            messagebox.showerror("密码不一致", "两次输入的密码不同", parent=self)
            return ""
        return p1

    def pack_folder(self):
        folder = filedialog.askdirectory(parent=self, title="选择要加密的文件夹")
        if not folder:
            return
        pwd = self._password("加密文件夹")
        if not pwd:
            return
        self.status.configure(text="正在压缩并加密…")

        def job(prog):
            return extras.vault_pack(Path(folder), pwd)

        def done(out):
            self.status.configure(text="已生成：" + str(out))
            self.app.notify("加密完成：" + Path(out).name, kind="ok", ms=3000)

        self.app.queue.run(job, on_done=done, name="加密保险箱")

    def unpack(self):
        path = filedialog.askopenfilename(parent=self, title="选择 .neox 文件",
                                          filetypes=[("NeoTry 保险箱", "*.neox"),
                                                     ("所有文件", "*.*")])
        if not path:
            return
        pwd = simpledialog.askstring("恢复保险箱", "输入密码：", show="*", parent=self)
        if not pwd:
            return
        dest = filedialog.askdirectory(parent=self, title="解压到")
        if not dest:
            return

        def job(prog):
            return extras.vault_unpack(Path(path), pwd, Path(dest))

        def done(out):
            self.status.configure(text="已恢复到：" + str(out))
            self.app.notify("恢复完成：" + str(out), kind="ok", ms=3000)

        self.app.queue.run(job, on_done=done, name="恢复保险箱")


class ZipCrackDialog(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.stop_event = threading.Event()
        self.title("压缩包密码恢复（仅限自己的文件）")
        self.geometry("680x460")
        self.transient(app)
        try:
            fluent.window_open(self, fluent.NORMAL, fluent.SLIDE_DIALOG)
        except Exception:
            pass
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)

        row = ttk.Frame(outer)
        row.pack(fill="x")
        ttk.Label(row, text="ZIP 文件").pack(side="left")
        self.path_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.path_var, width=56).pack(side="left", padx=6)
        ttk.Button(row, text="浏览", command=self.browse).pack(side="left")

        mode = ttk.Frame(outer)
        mode.pack(fill="x", pady=6)
        self.mode = tk.StringVar(value="dict")
        ttk.Radiobutton(mode, text="字典", variable=self.mode, value="dict",
                        command=self._mode).pack(side="left")
        ttk.Radiobutton(mode, text="暴力枚举", variable=self.mode, value="brute",
                        command=self._mode).pack(side="left", padx=8)
        self.word_var = tk.StringVar()
        ttk.Label(mode, text="字典").pack(side="left", padx=(16, 2))
        ttk.Entry(mode, textvariable=self.word_var, width=30).pack(side="left")
        ttk.Button(mode, text="…", width=3, command=self.browse_word).pack(side="left")

        brute = ttk.Frame(outer)
        brute.pack(fill="x", pady=4)
        self.charset_var = tk.StringVar(value="0123456789abcdefghijklmnopqrstuvwxyz")
        ttk.Label(brute, text="字符集").pack(side="left")
        ttk.Entry(brute, textvariable=self.charset_var, width=40).pack(side="left", padx=4)
        self.min_var = tk.IntVar(value=1)
        self.max_var = tk.IntVar(value=4)
        ttk.Label(brute, text="长度").pack(side="left", padx=(8, 2))
        ttk.Spinbox(brute, from_=1, to=12, textvariable=self.min_var, width=4).pack(side="left")
        ttk.Label(brute, text="~").pack(side="left")
        ttk.Spinbox(brute, from_=1, to=12, textvariable=self.max_var, width=4).pack(side="left")

        self.log = tk.Text(outer, height=12, font=("Consolas", 9), bd=0)
        self.log.pack(fill="both", expand=True, pady=8)
        self.log.insert("end", "提示：仅用于恢复自己遗忘的密码；AES 加密 ZIP 暂不支持。\n")

        foot = ttk.Frame(outer)
        foot.pack(fill="x")
        self.start_btn = ttk.Button(foot, text="开始恢复", style="Accent.TButton",
                                    command=self.start)
        self.start_btn.pack(side="left")
        ttk.Button(foot, text="停止", command=self.stop).pack(side="left", padx=6)
        ttk.Button(foot, text="关闭", command=self.destroy).pack(side="right")

    def _mode(self):
        pass

    def browse(self):
        p = filedialog.askopenfilename(parent=self, filetypes=[("ZIP", "*.zip"),
                                                               ("所有文件", "*.*")])
        if p:
            self.path_var.set(p)

    def browse_word(self):
        p = filedialog.askopenfilename(parent=self, title="选择字典文件",
                                       filetypes=[("文本", "*.txt"), ("所有文件", "*.*")])
        if p:
            self.word_var.set(p)

    def start(self):
        path = self.path_var.get().strip()
        if not path:
            return
        self.stop_event.clear()
        mode = self.mode.get()
        word = self.word_var.get().strip() or None
        charset = self.charset_var.get()
        lo, hi = self.min_var.get(), self.max_var.get()

        def job(prog):
            return extras.crack_zip(
                Path(path), wordlist=word if mode == "dict" else None,
                charset=charset, minlen=lo, maxlen=hi,
                stop=self.stop_event,
                progress=lambda n, pwd: prog(n, pwd))

        def done(pwd):
            if pwd:
                self.log.insert("end", "找到密码：%s\n" % pwd)
                self.app.notify("密码已找到：" + pwd, kind="ok", ms=5000)
            else:
                self.log.insert("end", "未找到（或已停止）\n")
            self.log.see("end")
            self.start_btn.configure(state="normal")

        def prog(n, pwd):
            if n % 2000 == 0:
                self.log.insert("end", "已尝试 %d 次，当前 %s\n" % (n, pwd))
                self.log.see("end")

        self.start_btn.configure(state="disabled")
        self.app.queue.run(job, on_done=done, on_progress=prog, name="ZIP 密码恢复")

    def stop(self):
        self.stop_event.set()
        self.log.insert("end", "已请求停止…\n")


class ModManagerDialog(tk.Toplevel):
    """查看 / 启用 / 禁用 / 卸载（打包回 zip）已安装模组。"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("模组管理")
        self.geometry("820x480")
        self.transient(app)
        try:
            fluent.window_open(self, fluent.NORMAL, fluent.SLIDE_DIALOG)
        except Exception:
            pass
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="已安装模组", style="H1.TLabel").pack(anchor="w")
        ttk.Label(outer, text="启用/禁用后重启 NeoTry 生效；卸载会把模组重新打包为 .neo.mod.zip",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 6))
        self.tv = ttk.Treeview(outer, columns=("name", "id", "ver", "author", "state", "path"),
                               show="headings", height=12)
        for col, text, width in (("name", "名称", 170), ("id", "ID", 110),
                                 ("ver", "版本", 80), ("author", "作者", 100),
                                 ("state", "状态", 60), ("path", "目录", 260)):
            self.tv.heading(col, text=text)
            self.tv.column(col, width=width, anchor="w")
        self.tv.pack(fill="both", expand=True)
        foot = ttk.Frame(outer)
        foot.pack(fill="x", pady=(8, 0))
        ttk.Button(foot, text="刷新", command=self.refresh).pack(side="left")
        ttk.Button(foot, text="查看介绍", command=self.show_intro).pack(side="left", padx=4)
        ttk.Button(foot, text="启用 / 禁用", command=self.toggle).pack(side="left", padx=4)
        ttk.Button(foot, text="卸载（打包为 zip）", command=self.uninstall).pack(side="left")
        ttk.Button(foot, text="打开 mods 目录", command=self.open_dir).pack(side="left", padx=6)
        ttk.Button(foot, text="关闭", command=self.destroy).pack(side="right")
        self.status = ttk.Label(outer, text="", style="Muted.TLabel")
        self.status.pack(anchor="w", pady=(4, 0))
        self.refresh()

    def _mods(self):
        from . import mods as modlib
        return modlib.discover(include_disabled=True)

    def refresh(self):
        self.tv.delete(*self.tv.get_children())
        self.rows = []
        for path, meta in self._mods():
            self.rows.append((path, meta))
            self.tv.insert("", "end", values=(
                meta.get("name", path.name), meta.get("id", path.name),
                meta.get("version", ""), meta.get("author", ""),
                "启用" if meta.get("enabled", True) else "禁用", str(path)))
        self.status.configure(text="共 %d 个模组" % len(self.rows))

    def _selected(self):
        sel = self.tv.selection()
        if not sel:
            return None
        idx = self.tv.index(sel[0])
        return self.rows[idx] if 0 <= idx < len(self.rows) else None

    def toggle(self):
        item = self._selected()
        if not item:
            return
        path, meta = item
        meta["enabled"] = not meta.get("enabled", True)
        try:
            (path / "mod.json").write_text(
                __import__("json").dumps(meta, ensure_ascii=False, indent=2),
                encoding="utf-8")
            self.refresh()
            self.status.configure(text="已切换，重启 NeoTry 生效")
        except Exception as exc:
            self.status.configure(text="写入失败：" + str(exc))

    def show_intro(self):
        item = self._selected()
        if not item:
            return
        path, meta = item
        win = tk.Toplevel(self)
        win.title("模组介绍 · " + str(meta.get("name", path.name)))
        win.geometry("680x520")
        outer = ttk.Frame(win, padding=12)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=str(meta.get("name", path.name)),
                  style="H1.TLabel").pack(anchor="w")
        info = "ID：%s\n版本：%s\n作者：%s\n目录：%s\n\n%s" % (
            meta.get("id", path.name), meta.get("version", ""),
            meta.get("author", ""), path,
            meta.get("description", ""))
        ttk.Label(outer, text=info, style="Muted.TLabel",
                  wraplength=640, justify="left").pack(anchor="w", pady=(2, 8))
        txt = tk.Text(outer, wrap="word", bd=0)
        txt.pack(fill="both", expand=True)
        for name in ("README.md", "介绍.md", "readme.md"):
            doc = path / name
            if doc.exists():
                txt.insert("end", doc.read_text(encoding="utf-8", errors="replace"))
                break
        else:
            txt.insert("end", "（该模组未附带 README，以上为 mod.json 信息）")
        txt.configure(state="disabled")

    def uninstall(self):
        item = self._selected()
        if not item:
            messagebox.showinfo("卸载模组", "请先在列表中选中一个模组", parent=self)
            return
        path, meta = item
        if not messagebox.askyesno("卸载模组", "把「%s」打包为 zip 并移除？" %
                                   meta.get("name", path.name), parent=self):
            return
        import shutil
        import time
        import zipfile
        from . import config as C
        from . import mods as modlib
        removed = C.Paths.mods / "_removed"
        removed.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        target = removed / ("%s-%s.neo.mod.zip" % (path.name, stamp))
        tmp = path.with_name(path.name + ".removing-" + stamp)
        # 1) 先打包（只读文件也能读，成功率高）
        try:
            with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
                for f in sorted(path.rglob("*")):
                    if f.is_file():
                        z.write(f, (Path(path.name) / f.relative_to(path)).as_posix())
        except Exception as exc:
            self.status.configure(text="卸载失败：" + str(exc))
            try:
                self.app.log.write("! 模组打包失败 %s: %s" % (path.name, exc))
            except Exception:
                pass
            return
        # 2) 优先改名移出扫描范围，再删除；失败则登记到下次启动
        moved = None
        for attempt in range(2):
            try:
                if path.exists():
                    path.rename(tmp)
                    moved = tmp
                break
            except OSError:
                time.sleep(0.4)
        leftover = None
        try:
            if moved is not None:
                shutil.rmtree(moved)
            elif path.exists():
                shutil.rmtree(path)
        except Exception:
            leftover = moved if (moved is not None and moved.exists()) else path
        if leftover is not None and leftover.exists():
            modlib.schedule_delete([leftover])
            self.status.configure(
                text="已打包为 %s；文件被占用，将在下次启动自动清理（重启后生效）" % target.name)
        else:
            self.status.configure(text="已卸载并打包：" + str(target) + "（重启后生效）")
        try:
            self.app.log.write("模组卸载：%s -> %s" % (path.name, target.name))
        except Exception:
            pass
        self.refresh()

    def open_dir(self):
        from . import config as C
        try:
            import os
            os.startfile(str(C.Paths.mods))
        except Exception as exc:
            self.status.configure(text="打开失败：" + str(exc))
