# -*- coding: utf-8 -*-
"""全部功能对话框：哈希/压缩/解压/加密/下载/爬取/运行库/.don/更新/设置/打开方式/快捷键"""
import json, os, subprocess, sys, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from . import (config as C, fscore, opener, hasher, archiver, crypto, crawler,
               runtime, donscript, updater, theme, hotkey, gradient)
from .widgets import FormDialog, TaskQueue

# ---------------- 哈希 ----------------
class HashDialog(FormDialog):
    FIELDS = [("files", "文件（可多选）", "list", {"kind": "files", "height": 6}),
              ("algos", "算法", "combo", {"values": ["md5", "sha256", "md5+sha256"], "value": "sha256"}),
              ("official", "官方值 JSON / URL（可空）", "entry", {}),
              ("out", "导出报告到", "path", {"dir": False, "title": "保存报告"})]
    def __init__(self, parent, tokens, files=None, queue=None):
        super().__init__(parent, "哈希计算 / 官方值比对", tokens=tokens)
        if files:
            for f in files:
                self._widgets["files_lb"].insert("end", str(f))
        self.queue = queue or TaskQueue(parent)
    def submit(self):
        p = self.params()
        files, algos = p["files"], p["algos"].split("+")
        if not files:
            messagebox.showwarning("提示", "请添加文件", parent=self._win); return
        exp = hasher.official_for(p["official"], None) if p["official"].startswith("http") else \
              (json.loads(p["official"]) if p["official"].strip() else {})
        def job(prog):
            lines = []
            for i, f in enumerate(files):
                prog and prog(i / len(files))
                res = hasher.compare(f, exp or {a: "" for a in algos})
                lines.append(hasher.report(res))
            if p["out"]:
                Path(p["out"]).write_text("\n\n".join(lines), "utf-8")
            return "\n\n".join(lines)
        self.queue.run(job, on_done=lambda r: (self.log(r[:4000]),
                                               messagebox.showinfo("哈希结果", r[:2000], parent=self._win)),
                       name="哈希计算")

# ---------------- 压缩 / 解压 ----------------
class CompressDialog(FormDialog):
    FIELDS = [("src", "源（文件或目录）", "list", {"kind": "files", "height": 5}),
              ("out", "输出包", "path", {"title": "保存压缩包"}),
              ("fmt", "格式", "combo", {"values": ["zip", "tar.gz", "tar.bz2", "tar.xz", "7z"], "value": "zip"}),
              ("level", "压缩级别", "spin", {"min": 0, "max": 9, "value": 6}),
              ("password", "密码（可选）", "entry", {"show": "*"}),
              ("del_src", "完成后删除源", "check", {"value": False})]
    def __init__(self, parent, tokens, files=None, queue=None):
        super().__init__(parent, "压缩", tokens=tokens)
        for f in files or []:
            self._widgets["src_lb"].insert("end", str(f))
        self.queue = queue or TaskQueue(parent)
    def submit(self):
        p = self.params()
        if not p["src"] or not p["out"]:
            messagebox.showwarning("提示", "请选择源与输出路径", parent=self._win); return
        def job(prog):
            out = archiver.compress([Path(s) for s in p["src"]], Path(p["out"]), p["fmt"],
                                     password=p["password"] or None, level=int(p["level"]),
                                     progress=lambda s: prog and prog(0.5))
            if p["del_src"]:
                fscore.delete([Path(s) for s in p["src"]], use_recycle=True)
            prog and prog(1)
            return str(out)
        self.queue.run(job, on_done=lambda r: (self.log(f"已生成 {r}"),
                                               messagebox.showinfo("完成", f"已生成:\n{r}", parent=self._win)),
                       name="压缩")

class ExtractDialog(FormDialog):
    FIELDS = [("arc", "压缩包", "path", {"title": "选择压缩包"}),
              ("out", "解压到", "path", {"dir": True, "title": "选择目录"}),
              ("password", "密码（可选）", "entry", {"show": "*"}),
              ("open_after", "完成后打开目录", "check", {"value": True})]
    def __init__(self, parent, tokens, files=None, queue=None):
        super().__init__(parent, "解压", tokens=tokens)
        if files:
            self.vars["arc"].set(str(files[0]))
        self.queue = queue or TaskQueue(parent)
    def submit(self):
        p = self.params()
        if not p["arc"]:
            return
        out = p["out"] or str(Path(p["arc"]).with_suffix(""))
        def job(prog):
            archiver.extract(Path(p["arc"]), Path(out), password=p["password"] or None,
                             progress=lambda s: prog and prog(0.5))
            prog and prog(1)
            return out
        self.queue.run(job, on_done=lambda r: (self.log(f"解压到 {r}"),
                                               opener.open_file(r) if p["open_after"] else None),
                       name="解压")

# ---------------- 加密 / 解密 ----------------
class CryptoDialog(FormDialog):
    def __init__(self, parent, tokens, files=None, mode="encrypt", queue=None):
        self.mode = mode
        super().__init__(parent, "加密" if mode == "encrypt" else "解密", tokens=tokens)
        for i, (k, l, kind, opts) in enumerate([
                ("files", "文件/文件夹", "list", {"kind": "files", "height": 5}),
                ("password", "密码", "entry", {"show": "*"}),
                ("iterations", "KDF 迭代次数", "spin", {"min": 1000, "max": 1000000, "value": 200000}),
                ("keep", "保留原文件（加密时）", "check", {"value": False})]):
            pass
        self.FIELDS = [("files", "文件/文件夹", "list", {"kind": "files", "height": 5}),
                       ("password", "密码", "entry", {"show": "*"}),
                       ("iterations", "KDF 迭代次数", "spin", {"min": 1000, "max": 1000000, "value": 200000}),
                       ("keep", "保留原文件（加密时）", "check", {"value": False})]
        self._build_fields(self.body)
        for f in files or []:
            self._widgets["files_lb"].insert("end", str(f))
        self.queue = queue or TaskQueue(parent)
    def submit(self):
        p = self.params()
        if not p["files"] or not p["password"]:
            messagebox.showwarning("提示", "请选择文件并输入密码", parent=self._win); return
        fn = crypto.encrypt_path if self.mode == "encrypt" else crypto.decrypt_path
        def job(prog):
            for i, f in enumerate(p["files"]):
                fn(Path(f), p["password"], iterations=int(p["iterations"]),
                   keep_original=bool(p["keep"]))
                prog and prog((i + 1) / len(p["files"]))
            return len(p["files"])
        self.queue.run(job, on_done=lambda r: messagebox.showinfo("完成", f"处理 {r} 项", parent=self._win),
                       name=("加密" if self.mode == "encrypt" else "解密"))

# ---------------- 下载 / 爬取 ----------------
class DownloadDialog(FormDialog):
    def __init__(self, parent, tokens, queue=None):
        super().__init__(parent, "下载 / 搜索爬取", width=640, height=460, tokens=tokens)
        self.FIELDS = [("mode", "模式", "combo", {"values": ["单文件下载", "页面爬取", "搜索引擎"], "value": "单文件下载"}),
                       ("query", "URL / 关键词", "entry", {}),
                       ("engine", "搜索引擎", "combo", {"values": ["bing", "duckduckgo", "google"], "value": "bing"}),
                       ("patterns", "文件通配（逗号分隔）", "entry", {"value": "*.exe,*.zip,*.7z,*.pdf"}),
                       ("out", "保存目录", "path", {"dir": True, "title": "保存目录"}),
                       ("sha256", "期望 sha256（可选）", "entry", {}),
                       ("delay", "请求间隔秒", "spin", {"min": 0, "max": 30, "value": 2})]
        self._build_fields(self.body)
        self.results = tk.Text(self.body, height=10, font=("Consolas", 9))
        self.results.grid(row=len(self.FIELDS), column=0, columnspan=2, sticky="nsew", pady=6)
        self.queue = queue or TaskQueue(parent)
    def submit(self):
        p = self.params()
        out = Path(p["out"] or (Path.home() / "Downloads"))
        pats = [s.strip() for s in p["patterns"].split(",") if s.strip()]
        def job(prog):
            if p["mode"] == "单文件下载":
                f = crawler.download(p["query"], out / Path(p["query"]).name or "file",
                                     expected_sha256=p["sha256"] or None,
                                     progress=lambda d, t: prog and prog(d / max(t, 1)))
                return f"已下载 {f}"
            if p["mode"] == "页面爬取":
                got = crawler.crawl_files(p["query"], tuple(pats), out, delay=int(p["delay"]))
                return "下载 %d 个文件" % len(got)
            hits = crawler.search(p["query"], p["engine"], limit=15, delay=int(p["delay"]))
            return "\n".join(f"{h['title']}\n  {h['url']}" for h in hits)
        self.queue.run(job, on_done=lambda r: (self.results.insert("end", str(r) + "\n"),
                                               self.log(str(r)[:200])), name=p["mode"])

# ---------------- 运行库 ----------------
class RuntimeDialog(FormDialog):
    FIELDS = [("exe", "可执行文件（可选，分析 DLL 依赖）", "path", {"title": "选择 exe"}),
              ("auto", "自动安装缺失 Python 模块（pip）", "check", {"value": False})]
    def __init__(self, parent, tokens, queue=None):
        super().__init__(parent, "运行库体检 / 自动补全", tokens=tokens)
        self.queue = queue or TaskQueue(parent)
    def submit(self):
        p = self.params()
        def job(prog):
            info = runtime.resolve(p["exe"] or None)
            lines = [f"Python {info.get('python', '未知')}",
                     f"缺失模块: {', '.join(info.get('python_missing') or []) or '无'}"]
            if info.get("note"):
                lines.append(info["note"])
            for m in info.get("missing") or []:
                lines.append("缺失 DLL {0} → {1}".format(m.get("dll", "?"), m.get("pkg", "未知运行库")))
            if p["auto"] and info["python_missing"]:
                r = runtime.ensure_python_modules(auto_install=True)
                lines.append(f"pip 安装: {r['installed'] or '失败'}")
            return "\n".join(lines)
        self.queue.run(job, on_done=lambda r: self.log(r), name="运行库体检")

# ---------------- .don 脚本 ----------------
class DonDialog(FormDialog):
    TPL = ("# .don 批量脚本示例\n"
           "SET dst = @appdir/out\n"
           "MKDIR {dst}\n"
           "FOR *.log DO COPY @sel {dst}\n"
           "HASH {dst} sha256\n"
           "LOG 完成 @date @time\n")
    def __init__(self, parent, tokens, files=None, queue=None, script=None):
        super().__init__(parent, ".don 批量脚本", width=700, height=520, tokens=tokens)
        self.FIELDS = [("file", "脚本文件（可空则用下方编辑区）", "path", {"title": "选择 .don"}),
                       ("sel", "选中项（自动注入 @sel）", "entry", {"value": ""}),
                       ("script", "脚本内容", "text", {"height": 14, "value": script or self.TPL}),
                       ("dry", "仅解析不执行（预览）", "check", {"value": False})]
        self._build_fields(self.body)
        if files:
            self.vars["sel"].set("; ".join(str(f) for f in files))
        self.queue = queue or TaskQueue(parent)
    def submit(self):
        p = self.params()
        ctx = {"sel": p["sel"].split("; ")[0] if p["sel"] else ""}
        def job(prog):
            eng = donscript.DonEngine(None, ctx)
            rep = eng.run_file(Path(p["file"])) if p["file"] else eng.run_text(p["script"])
            return f"ok={rep['ok']} fail={rep['fail']}\n" + "\n".join(rep["log"])
        self.queue.run(job, on_done=lambda r: (self.log(r[:3000]),
                                               messagebox.showinfo(".don 报告", r[:2000], parent=self._win)),
                       name=".don 执行")

# ---------------- 更新 ----------------
class UpdaterDialog(ttk.Frame):
    def __init__(self, parent, cfg, tokens, queue=None):
        super().__init__(parent)
        self.cfg, self.tokens = cfg, tokens
        self.queue = queue or TaskQueue(parent)
        ttk.Label(self, text="更新包（同目录 / updates/）", font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w", pady=6)
        self.tv = ttk.Treeview(self, columns=("ver", "rel", "path", "state"), show="headings", height=8)
        for c, t, w in (("ver", "版本", 120), ("rel", "发布日期", 100), ("path", "包", 260), ("state", "状态", 120)):
            self.tv.heading(c, text=t); self.tv.column(c, width=w)
        self.tv.pack(fill="both", expand=True, padx=8)
        f = ttk.Frame(self); f.pack(fill="x", pady=8)
        ttk.Button(f, text="扫描", command=self.scan).pack(side="left", padx=4)
        ttk.Button(f, text="安装选中", command=self.install).pack(side="left", padx=4)
        ttk.Button(f, text="备份列表", command=self.backups).pack(side="left", padx=4)
        ttk.Button(f, text="回滚最近备份", command=self.rollback).pack(side="left", padx=4)
        ttk.Button(f, text="打包当前版本(开发)", command=self.pack).pack(side="right", padx=4)
        self.log = tk.Text(self, height=6, font=("Consolas", 9),
                           bg=tokens.get("bg"), fg=tokens.get("muted")); self.log.pack(fill="x", padx=8, pady=8)
        self.packages = []
    def _log(self, s):
        self.log.insert("end", s + "\n"); self.log.see("end")
    def scan(self):
        self.packages = updater.scan(C.Paths.root / self.cfg.get("update.package_dir", "updates"))
        self.tv.delete(*self.tv.get_children())
        for p in self.packages:
            newer = C.is_newer(f"{p.version};[{p.released}]", f"{self.cfg.version};[{self.cfg.released}]")
            self.tv.insert("", "end", values=(p.version, p.released, p.path.name,
                                              "可更新" if newer else "不高于当前"))
        self._log(f"发现 {len(self.packages)} 个合法更新包")
    def install(self):
        sel = self.tv.selection()
        if not sel:
            return
        pkg = self.packages[self.tv.index(sel[0])]
        if not messagebox.askyesno("确认更新", f"安装 {pkg.version}？\n替换前会自动备份。", parent=self):
            return
        def job(prog):
            staged = updater.stage(pkg)
            (C.Paths.root / ".staging_pending.json").write_text(
                json.dumps({"staged": str(staged), "version": pkg.version}), "utf-8")
            prog and prog(0.8)
            return updater.run_package(staged)
        self.queue.run(job, on_done=lambda r: messagebox.showinfo("更新", "已执行安装器，应用将重启。", parent=self),
                       name="安装更新包")
    def backups(self):
        b = C.Paths.backup
        items = sorted(b.iterdir()) if b.exists() else []
        messagebox.showinfo("备份", "\n".join(x.name for x in items) or "无备份", parent=self)
    def rollback(self):
        b = sorted((C.Paths.backup).iterdir()) if C.Paths.backup.exists() else []
        if not b:
            messagebox.showwarning("回滚", "无备份可回滚", parent=self); return
        if not messagebox.askyesno("回滚", f"用 {b[-1].name} 覆盖当前程序？", parent=self):
            return
        def job(prog):
            updater.rollback(b[-1]); return b[-1].name
        self.queue.run(job, on_done=lambda r: messagebox.showinfo("回滚", f"已回滚 {r}，请重启。", parent=self),
                       name="回滚")
    def pack(self):
        v = simpledialog.askstring("打包", "版本号（如 1.23.0.0）:", parent=self)
        if v:
            p = updater.pack(v, time.strftime("%y/%m/%d"), C.Paths.dist)
            self._log(f"已生成 {p}")

# ---------------- 打开方式管理 ----------------
class OpenWithManager(ttk.Frame):
    def __init__(self, parent, cfg, tokens):
        super().__init__(parent)
        self.cfg, self.tokens = cfg, tokens
        ttk.Label(self, text="扩展名 → 程序（留空=用系统关联）", font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w", pady=6)
        self.tv = ttk.Treeview(self, columns=("ext", "app"), show="headings", height=10)
        self.tv.heading("ext", text="扩展名"); self.tv.column("ext", width=90)
        self.tv.heading("app", text="程序"); self.tv.column("app", width=320)
        self.tv.pack(fill="both", expand=True, padx=8)
        f = ttk.Frame(self); f.pack(fill="x", pady=8)
        ttk.Button(f, text="添加/修改", command=self.edit).pack(side="left", padx=4)
        ttk.Button(f, text="删除", command=self.remove).pack(side="left", padx=4)
        ttk.Button(f, text="扫描系统关联", command=self.scan).pack(side="left", padx=4)
        self.reload()
    def reload(self):
        self.tv.delete(*self.tv.get_children())
        for ext, app in (self.cfg.get("openwith", {}) or {}).items():
            self.tv.insert("", "end", values=(ext, app))
    def edit(self):
        ext = simpledialog.askstring("打开方式", "扩展名（如 .txt）:", parent=self)
        if not ext:
            return
        apps = opener.apps_for(ext)
        win = tk.Toplevel(self); win.title(f"选择程序 - {ext}")
        lb = tk.Listbox(win, height=12)
        for i, (n, e) in enumerate(apps):
            lb.insert(i, f"{n}    {e}")
        lb.pack(padx=10, pady=10)
        def ok(_=None):
            if not lb.curselection():
                return
            exe = lb.get(lb.curselection()[0]).split("    ", 1)[1]
            self.cfg.set(f"openwith.{ext.lower()}", exe); self.cfg.save(); self.reload(); win.destroy()
        ttk.Button(win, text="确定", command=ok).pack(pady=6)
        win.bind("<Return>", ok)
    def remove(self):
        sel = self.tv.selection()
        if sel:
            ext = self.tv.item(sel[0])["values"][0]
            self.cfg.set(f"openwith.{ext}", ""); self.cfg.save(); self.reload()
    def scan(self):
        a = opener.associations()
        for ext, info in list(a.items())[:80]:
            if info.get("cmd"):
                self.tv.insert("", "end", values=(ext, info["cmd"][:80]))

# ---------------- 快捷键编辑 ----------------
class HotkeyEditor(ttk.Frame):
    def __init__(self, parent, cfg, tokens, app=None):
        super().__init__(parent)
        self.cfg, self.tokens = cfg, tokens
        self.app = app
        ttk.Label(self, text="双击条目后按下新组合键（Esc 取消）", font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w", pady=6)
        self.tv = ttk.Treeview(self, columns=("name", "seq"), show="headings", height=12)
        self.tv.heading("name", text="功能"); self.tv.column("name", width=200)
        self.tv.heading("seq", text="快捷键"); self.tv.column("seq", width=160)
        self.tv.pack(fill="both", expand=True, padx=8)
        row = ttk.Frame(self)
        row.pack(pady=8)
        ttk.Button(row, text="编辑选中", style="Accent.TButton",
                   command=lambda: self.begin(None)).pack(side="left", padx=4)
        ttk.Button(row, text="恢复默认", command=self.reset).pack(side="left", padx=4)
        self._rec = None
        self.tv.bind("<Double-1>", self.begin)
        self.tv.bind("<Return>", self.begin)
        self.reload()
    def reload(self):
        self.tv.delete(*self.tv.get_children())
        for k, v in (self.cfg.get("hotkeys", {}) or {}).items():
            self.tv.insert("", "end", values=(k, v))
    def begin(self, _):
        sel = self.tv.selection()
        if not sel:
            return
        self._rec = self.tv.item(sel[0])["values"][0]
        self.tv.set(sel[0], "seq", "按下组合键…")
        self.bind_all("<KeyPress>", self.capture)
    def capture(self, event):
        if event.keysym == "Escape":
            self.unbind_all("<KeyPress>"); self.reload(); return
        if event.keysym in ("Control_L", "Control_R", "Shift_L", "Shift_R",
                            "Alt_L", "Alt_R", "Super_L", "Super_R", "Win_L", "Win_R"):
            return
        mods = []
        if event.state & 0x04: mods.append("Ctrl")
        if event.state & 0x08: mods.append("Alt")
        if event.state & 0x01: mods.append("Shift")
        key = event.keysym.upper() if len(event.keysym) > 1 else event.keysym.upper()
        seq = "+".join(mods + [key])
        if not mods and not key.startswith("F"):
            return
        self.cfg.set(f"hotkeys.{self._rec}", seq); self.cfg.save()
        self.unbind_all("<KeyPress>"); self.reload()
        if self.app is not None:
            try:
                self.app._hotkeys()
                self.app.notify("快捷键已更新：" + seq, kind="ok", ms=1800)
            except Exception:
                pass
    def reset(self):
        self.cfg.set("hotkeys", C.DEFAULTS["hotkeys"]); self.cfg.save(); self.reload()

# ---------------- 设置中心 ----------------
class SettingsDialog(ttk.Frame):
    """设置中心：外观页可直接点色卡换方案，并提供动画开关与过渡时长。"""

    def __init__(self, parent, cfg, tokens, queue=None, on_saved=None, app=None):
        super().__init__(parent)
        self.cfg, self.tokens, self.queue = cfg, tokens, queue or TaskQueue(parent)
        self.app, self.on_saved = app, on_saved
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=8)
        self._appearance(nb)
        self._openwith(nb)
        self._hotkeys(nb)
        self._update(nb)
        self._network(nb)
        self._security(nb)
        self._mods(nb)
        ttk.Button(self, text="保存全部", style="Accent.TButton",
                   command=self.save).pack(pady=8)

    # ---------------------------------------------------------- 外观
    def _appearance(self, nb):
        t = self.tokens
        f = ttk.Frame(nb)
        nb.add(f, text="外观")
        self.scheme = tk.StringVar(value=theme.resolve(self.cfg.get("ui.scheme") or self.cfg.get("ui.theme")))
        self.accent = tk.StringVar(value=self.cfg.get("ui.accent") or "auto")
        self.fontf = tk.StringVar(value=self.cfg.get("ui.font_family"))
        self.fonts = tk.IntVar(value=int(self.cfg.get("ui.font_size")))
        self.anim = tk.BooleanVar(value=bool(self.cfg.get("ui.animations", True)))
        self.anim_ms = tk.IntVar(value=int(self.cfg.get("ui.anim_ms", 260)))
        self.ball = tk.BooleanVar(value=bool(self.cfg.get("ui.minimize_ball", True)))
        self.hidden = tk.BooleanVar(value=bool(self.cfg.get("ui.show_hidden")))
        self.recycle = tk.BooleanVar(value=bool(self.cfg.get("ui.use_recycle_bin")))
        self.confirm = tk.BooleanVar(value=bool(self.cfg.get("ui.confirm_delete")))

        ttk.Label(f, text="配色方案", style="H3.TLabel").grid(row=0, column=0, sticky="w", pady=(4, 8))
        self.chiprow = gradient.ChipRow(f, tokens=t, on_pick=self._pick_scheme,
                                        current=self.scheme.get())
        self.chiprow.grid(row=0, column=1, columnspan=2, sticky="w", pady=(4, 8))
        self.scheme_label = ttk.Label(f, text=self._scheme_text(), style="Muted.TLabel")
        self.scheme_label.grid(row=1, column=1, columnspan=2, sticky="w", pady=(0, 8))

        row = 2
        ttk.Label(f, text="强调色").grid(row=row, column=0, sticky="w", pady=4)
        ttk.Entry(f, textvariable=self.accent, width=16).grid(row=row, column=1, sticky="w", pady=4)
        ttk.Label(f, text="auto = 跟随方案，也可填 #rrggbb", style="Muted.TLabel").grid(
            row=row, column=2, sticky="w", padx=(8, 0))
        row += 1
        ttk.Label(f, text="字体").grid(row=row, column=0, sticky="w", pady=4)
        ttk.Entry(f, textvariable=self.fontf, width=24).grid(row=row, column=1, sticky="w", pady=4)
        row += 1
        ttk.Label(f, text="字号").grid(row=row, column=0, sticky="w", pady=4)
        ttk.Spinbox(f, from_=8, to=20, textvariable=self.fonts, width=6).grid(
            row=row, column=1, sticky="w", pady=4)
        row += 1
        ttk.Checkbutton(f, text="启用窗口动画（淡入淡出 / 主题过渡）",
                        variable=self.anim).grid(row=row, column=0, columnspan=3, sticky="w", pady=(8, 2))
        row += 1
        ttk.Label(f, text="过渡时长(ms)").grid(row=row, column=0, sticky="w", pady=4)
        ttk.Spinbox(f, from_=80, to=800, increment=20, textvariable=self.anim_ms, width=6).grid(
            row=row, column=1, sticky="w", pady=4)
        row += 1
        ttk.Checkbutton(f, text="最小化到圆形悬浮球（点击恢复）",
                        variable=self.ball).grid(row=row, column=0, columnspan=3,
                                                 sticky="w", pady=(2, 2))
        row += 1
        ttk.Separator(f, orient="horizontal").grid(row=row, column=0, columnspan=3,
                                                  sticky="ew", pady=10)
        row += 1
        for text, var in (("显示隐藏文件", self.hidden), ("删除进回收站", self.recycle),
                          ("删除前确认", self.confirm)):
            ttk.Checkbutton(f, text=text, variable=var).grid(row=row, column=0, columnspan=3,
                                                             sticky="w", pady=3)
            row += 1
        ttk.Button(f, text="立即应用样式", style="Soft.TButton",
                   command=self.preview_apply).grid(row=row, column=0, columnspan=2,
                                                    sticky="w", pady=(12, 0))

    def _scheme_text(self):
        key = theme.resolve(self.scheme.get())
        kind = "深色" if theme.kind_of(key) == "dark" else "浅色"
        return f"{theme.label_of(key)} · {kind} · {theme.SCHEMES[key]['hint']}"

    def _pick_scheme(self, key):
        self.scheme.set(key)
        try:
            self.chiprow.set_current(key)
        except Exception:
            pass
        self.scheme_label.config(text=self._scheme_text())

    def preview_apply(self):
        """把当前表单里的外观改动先刷到主界面（不落盘）。"""
        key = theme.resolve(self.scheme.get())
        self.cfg.set("ui.accent", (self.accent.get() or "auto").strip())
        self.cfg.set("ui.animations", bool(self.anim.get()))
        self.cfg.set("ui.anim_ms", int(self.anim_ms.get()))
        self.cfg.set("ui.font_family", self.fontf.get())
        self.cfg.set("ui.font_size", int(self.fonts.get()))
        if self.app is not None:
            try:
                self.app.animations = bool(self.anim.get())
                self.app.anim_ms = int(self.anim_ms.get())
                self.app.apply_scheme(key, force=True, persist=False)
            except Exception as e:
                messagebox.showwarning("预览失败", str(e), parent=self.winfo_toplevel())

    # ---------------------------------------------------------- 其它页
    def _openwith(self, nb):
        self.ow = OpenWithManager(nb, self.cfg, self.tokens)
        nb.add(self.ow, text="打开方式")

    def _hotkeys(self, nb):
        self.hk = HotkeyEditor(nb, self.cfg, self.tokens, app=self.app)
        nb.add(self.hk, text="快捷键")

    def _update(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text="更新")
        self.upd = tk.BooleanVar(value=bool(self.cfg.get("update.enabled")))
        self.chan = tk.StringVar(value=self.cfg.get("update.channel"))
        self.feed = tk.StringVar(value=self.cfg.get("update.feed_url"))
        self.pdir = tk.StringVar(value=self.cfg.get("update.package_dir"))
        ttk.Checkbutton(f, text="启用自动检查更新", variable=self.upd).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=6)
        for i, (label, var) in enumerate((("通道", self.chan), ("更新源 URL", self.feed),
                                          ("包目录", self.pdir)), 1):
            ttk.Label(f, text=label).grid(row=i, column=0, sticky="w", pady=4)
            ttk.Entry(f, textvariable=var, width=30).grid(row=i, column=1, sticky="w", pady=4)
        ttk.Button(f, text="打开更新面板", style="Ghost.TButton",
                   command=lambda: self.queue.run(lambda p: None, name="noop")).grid(
            row=5, column=0, pady=8)

    def _network(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text="网络")
        self.ua = tk.StringVar(value=self.cfg.get("network.user_agent"))
        self.proxy = tk.StringVar(value=self.cfg.get("network.proxy"))
        self.timeout = tk.IntVar(value=int(self.cfg.get("network.timeout")))
        self.verify = tk.BooleanVar(value=bool(self.cfg.get("network.verify_ssl")))
        for i, (label, var) in enumerate((("User-Agent", self.ua), ("代理", self.proxy))):
            ttk.Label(f, text=label).grid(row=i, column=0, sticky="w", pady=4)
            ttk.Entry(f, textvariable=var, width=30).grid(row=i, column=1, sticky="w", pady=4)
        ttk.Label(f, text="超时秒").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Spinbox(f, from_=5, to=120, textvariable=self.timeout, width=6).grid(
            row=2, column=1, sticky="w", pady=4)
        ttk.Checkbutton(f, text="校验 SSL 证书", variable=self.verify).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=4)

    def _security(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text="安全")
        self.iter = tk.IntVar(value=int(self.cfg.get("security.kdf_iterations")))
        self.ghk = tk.BooleanVar(value=bool(self.cfg.get("security.allow_global_hotkey")))
        ttk.Label(f, text="KDF 迭代次数").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Spinbox(f, from_=1000, to=1000000, textvariable=self.iter, width=10).grid(
            row=0, column=1, sticky="w", pady=4)
        ttk.Checkbutton(f, text="允许注册全局热键（需授权）", variable=self.ghk).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=4)

    def _mods(self, nb):
        f = ttk.Frame(nb)
        nb.add(f, text="插件")
        ttk.Label(f, text="mods/ 目录下的 .py 插件将在启动时自动加载（实现 register(app)）").pack(pady=10)
        ttk.Button(f, text="打开 mods 目录", style="Ghost.TButton",
                   command=lambda: opener.open_file(C.Paths.mods)).pack()

    # ---------------------------------------------------------- 保存
    def save(self):
        key = theme.resolve(self.scheme.get())
        self.cfg.set("ui.scheme", key)
        self.cfg.set("ui.theme", theme.kind_of(key))
        self.cfg.set("ui.accent", (self.accent.get() or "auto").strip())
        for k, v in (("ui.font_family", self.fontf), ("ui.font_size", self.fonts),
                     ("ui.animations", self.anim), ("ui.anim_ms", self.anim_ms),
                     ("ui.minimize_ball", self.ball),
                     ("ui.show_hidden", self.hidden), ("ui.use_recycle_bin", self.recycle),
                     ("ui.confirm_delete", self.confirm), ("update.enabled", self.upd),
                     ("update.channel", self.chan), ("update.feed_url", self.feed),
                     ("update.package_dir", self.pdir), ("network.user_agent", self.ua),
                     ("network.proxy", self.proxy), ("network.timeout", self.timeout),
                     ("network.verify_ssl", self.verify), ("security.kdf_iterations", self.iter),
                     ("security.allow_global_hotkey", self.ghk)):
            self.cfg.set(k, v.get())
        self.cfg.save()
        if callable(self.on_saved):
            try:
                self.on_saved()
            except Exception:
                pass
        messagebox.showinfo("设置", "已保存并应用", parent=self.winfo_toplevel())
