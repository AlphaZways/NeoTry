# -*- coding: utf-8 -*-
"""文件类型图标：扩展名 -> 类别 -> 预渲染 PNG（assets/icons）。

Tk 每个 PhotoImage 必须保持引用，否则会被 GC；IconSet 内部按 (类别, 尺寸) 缓存。
图标随 DPI 缩放选最近尺寸（100% 用 20px，150% 用 32px）。
"""
from __future__ import annotations

import re
import tkinter as tk
from pathlib import Path

from . import config as C

TEXT = {"txt", "md", "markdown", "log", "rtf", "nfo", "readme"}
CODE = {"py", "pyw", "js", "mjs", "ts", "jsx", "tsx", "html", "htm", "css", "scss",
        "json", "xml", "yml", "yaml", "toml", "c", "h", "cpp", "hpp", "cc", "java",
        "rs", "go", "php", "sh", "bat", "cmd", "ps1", "sql", "lua", "vue"}
CONFIG = {"ini", "con", "cfg", "conf", "env", "properties"}
IMAGE = {"png", "jpg", "jpeg", "gif", "bmp", "webp", "ico", "tif", "tiff", "svg", "heic"}
ARCHIVE = {"zip", "7z", "rar", "tar", "gz", "bz2", "xz", "zst", "cab", "jar", "apk"}
EXE = {"exe", "msi", "msix", "appx", "com", "scr"}
BINARY = {"dll", "so", "sys", "bin", "dat", "pyd", "node", "lib", "o", "obj"}
AUDIO = {"mp3", "wav", "flac", "ogg", "m4a", "aac", "wma", "opus", "mid"}
VIDEO = {"mp4", "mkv", "avi", "mov", "wmv", "flv", "webm", "m4v", "mpg", "mpeg", "ts"}
PDF = {"pdf"}
DOC = {"doc", "docx", "odt", "wps", "pages"}
SHEET = {"xls", "xlsx", "ods", "csv", "numbers"}
SLIDE = {"ppt", "pptx", "odp", "key"}
FONT = {"ttf", "otf", "woff", "woff2", "eot", "fon"}
SCRIPT = {"don"}
LINK = {"lnk", "url", "webloc"}
DISK = {"iso", "img", "vhd", "vhdx", "vmdk", "dmg"}

EXT_MAP = {}
for _cat, _exts in (
        ("text", TEXT), ("code", CODE), ("config", CONFIG), ("image", IMAGE),
        ("archive", ARCHIVE), ("exe", EXE), ("binary", BINARY), ("audio", AUDIO),
        ("video", VIDEO), ("pdf", PDF), ("doc", DOC), ("sheet", SHEET),
        ("slide", SLIDE), ("font", FONT), ("script", SCRIPT), ("link", LINK),
        ("disk", DISK)):
    for _e in _exts:
        EXT_MAP[_e] = _cat

CATEGORIES = ("folder", "drive", "text", "code", "config", "image", "archive",
              "exe", "binary", "audio", "video", "pdf", "doc", "sheet", "slide",
              "font", "script", "link", "unknown", "disk")

_DRIVE = re.compile(r"^[A-Za-z]:[\\/]?$")


def category_for(name, is_dir=False, path=None):
    """根据名称/路径判断图标类别。"""
    if is_dir:
        target = str(path or name or "")
        if _DRIVE.match(target.strip()):
            return "drive"
        return "folder"
    suffix = Path(str(name)).suffix.lower().lstrip(".")
    if not suffix:
        return "unknown"
    return EXT_MAP.get(suffix, "unknown")


class IconSet:
    """预渲染图标的加载与缓存。"""

    def __init__(self, base=None, scale=1.0):
        self.dir = Path(base) if base else (C.Paths.root / "assets" / "icons")
        self._cache = {}
        self.available = self._scan_sizes()
        self.size = 20
        self.set_scale(scale)

    def _scan_sizes(self):
        sizes = set()
        try:
            for p in self.dir.glob("*_*.png"):
                try:
                    sizes.add(int(p.stem.rsplit("_", 1)[1]))
                except (ValueError, IndexError):
                    continue
        except OSError:
            pass
        return sorted(sizes) or [20]

    def set_scale(self, scale):
        target = 20.0 * float(scale or 1.0)
        self.size = min(self.available, key=lambda s: abs(s - target))
        return self.size

    def photo(self, name="", is_dir=False, path=None):
        cat = category_for(name, is_dir, path)
        return self._load(cat)

    def _load(self, cat):
        key = (cat, self.size)
        if key in self._cache:
            return self._cache[key]
        path = self.dir / f"{cat}_{self.size}.png"
        try:
            img = tk.PhotoImage(file=str(path))
        except Exception:
            img = None
        self._cache[key] = img
        return img

    def clear(self):
        self._cache.clear()
