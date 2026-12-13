# -*- coding: utf-8 -*-
"""模组框架：扫描 mods/<id>/mod.json，导入 main.py 并调用 install(api)。"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import tempfile
import traceback
from pathlib import Path

from . import config as C


class ModAPI:
    """提供给模组的最小 API，避免模组直接依赖内部实现。"""

    def __init__(self, app, meta, path):
        self.app = app
        self.meta = dict(meta or {})
        self.path = Path(path)
        self.id = self.meta.get("id") or self.path.name
        self.name = self.meta.get("name") or self.id

    @property
    def tokens(self):
        return self.app.tokens

    def selected(self):
        try:
            return list(self.app.sel() or [])
        except Exception:
            return []

    def notify(self, text, kind="info", ms=2200):
        try:
            self.app.notify(text, kind=kind, ms=ms)
        except Exception:
            pass

    def open_url(self, url):
        from . import winopen
        return winopen.open_url(url)

    def add_menu(self, label, callback, menu="工具"):
        try:
            self.app.menus[menu].add_command(label=label, command=callback)
        except Exception:
            pass

    def add_toolbar(self, label, callback):
        """所有模组共用一个「模组」下拉按钮，避免工具栏被撑爆。"""
        try:
            import tkinter as tk
            from tkinter import ttk
            menu = getattr(self.app, "_mod_toolbar_menu", None)
            if menu is None:
                mb = ttk.Menubutton(self.app.toolbar_row, text="模组", style="Tool.TButton")
                menu = tk.Menu(mb, tearoff=0)
                mb.configure(menu=menu)
                mb.pack(side="left", padx=(8, 2))
                self.app._mod_toolbar_menu = menu
            menu.add_command(label=label, command=callback)
        except Exception:
            pass

    def data_dir(self):
        base = os.environ.get("LOCALAPPDATA") or str(C.Paths.cache)
        d = Path(base) / "NeoTry" / "mod_data" / self.id
        try:
            d.mkdir(parents=True, exist_ok=True)
            return d
        except OSError:
            d = Path(tempfile.gettempdir()) / "NeoTry_mod_data" / self.id
            d.mkdir(parents=True, exist_ok=True)
            return d

    def resource_dialog(self, query="", category="游戏"):
        from .extradialogs import ResourceDialog
        ResourceDialog(self.app, query=query, category=category)


def discover(root=None, include_disabled=False):
    root = Path(root or C.Paths.mods)
    if not root.exists():
        return []
    pending = set()
    try:
        pf = pending_file(root)
        if pf.exists():
            pending = {str(Path(x)) for x in json.loads(pf.read_text(encoding="utf-8"))}
    except Exception:
        pending = set()
    out = []
    for d in sorted(root.iterdir()):
        if str(d) in pending:
            continue
        if not d.is_dir() or d.name.startswith(("_", ".")):
            continue
        if ".removing" in d.name or ".deleting" in d.name:
            continue
        meta_path = d / "mod.json"
        if not meta_path.exists():
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if meta.get("enabled", True) is False and not include_disabled:
            continue
        meta.setdefault("id", d.name)
        out.append((d, meta))
    return out


def pending_file(root=None):
    root = Path(root or C.Paths.mods)
    return root / "_removed" / "_pending_delete.json"


def schedule_delete(paths, root=None):
    """删除失败时登记，下次启动重试。"""
    p = pending_file(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        data = []
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                data = []
        data.extend(str(Path(x)) for x in paths)
        p.write_text(json.dumps(sorted(set(data)), ensure_ascii=False, indent=1),
                     encoding="utf-8")
        return True
    except Exception:
        return False


def process_pending_deletes(root=None):
    """启动时清理上次没删掉的模组目录。"""
    p = pending_file(root)
    if not p.exists():
        return 0
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        data = []
    remain, done = [], 0
    for raw in data:
        path = Path(raw)
        if not path.exists():
            done += 1
            continue
        try:
            shutil.rmtree(path)
            done += 1
        except Exception:
            remain.append(str(path))
    try:
        if remain:
            p.write_text(json.dumps(remain, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            p.unlink(missing_ok=True)
    except Exception:
        pass
    return done


def load_all(app, root=None):
    try:
        process_pending_deletes(root)
    except Exception:
        pass
    loaded = []
    for path, meta in discover(root):
        entry = meta.get("entry") or "main.py"
        target = path / entry
        if not target.exists():
            continue
        try:
            spec = importlib.util.spec_from_file_location(
                "neotry_mod_%s" % meta.get("id", path.name), target)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            api = ModAPI(app, meta, path)
            install = getattr(module, "install", None)
            if callable(install):
                install(api)
                loaded.append(meta)
        except Exception:
            try:
                app.log.write("! 模组加载失败 %s: %s" %
                              (meta.get("id", path.name), traceback.format_exc().splitlines()[-1]))
            except Exception:
                pass
    return loaded
