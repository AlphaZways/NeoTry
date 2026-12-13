# -*- coding: utf-8 -*-
"""文件预览：文本/代码/图片/十六进制/目录/媒体/信息+哈希"""
import os, re, time
from pathlib import Path

TEXT_EXT = {".txt", ".md", ".log", ".csv", ".json", ".xml", ".html", ".htm", ".css", ".js",
            ".py", ".bat", ".cmd", ".sh", ".yml", ".yaml", ".ini", ".con", ".don", ".c", ".h", ".java"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".ico", ".tiff"}
BIN_EXT = {".exe", ".dll", ".so", ".bin", ".dat", ".iso", ".img"}
def _dir(self, p):
    import tkinter as tk
    from tkinter import ttk
    t = tk.Text(self.frame, font=("Consolas", 10),
                bg=self.tokens["bg"], fg=self.tokens["fg"])
    n = 0
    try:
        it = Path(p).iterdir()
    except OSError as e:
        t.insert("end", f"无法访问该目录：{e}\n")
        t.config(state="disabled"); t.pack(fill="both", expand=True); return
    for item in it:                       # 逐项捕获，坏一个跳一个
        try:
            t.insert("end", f"{'[D] ' if item.is_dir() else '    '}{item.name}\n")
            n += 1
        except OSError:
            t.insert("end", f"[无权限] {item.name}\n")
        if n > 400:
            t.insert("end", "…\n"); break
    t.config(state="disabled"); t.pack(fill="both", expand=True)
def show(self, path):
    for w in self.frame.winfo_children():
        w.destroy()
    self._img = None
    p = Path(path)
    try:
        if not p.exists():
            self._label("文件不存在"); return
        kind = detect(p)
        if kind == "text":      self._text(p)
        elif kind == "image":   self._image(p)
        elif kind == "dir":     self._dir(p)
        elif kind == "media":   self._kv(media_info(p))
        elif kind == "noperm":  self._label("无权访问该文件")
        else:                   self._hex(p)
        self._footer(p, kind)
    except Exception as e:                  # 最后一道闸
        for w in self.frame.winfo_children():
            w.destroy()
        self._label(f"无法预览：{e}")
def detect(path: Path):
    p = Path(path)

    try:
        if p.is_dir():
            return "dir"
        size = p.stat().st_size
    except OSError:
        return "noperm"
    e = p.suffix.lower()
    if e in TEXT_EXT:
        return "text"
    if e in IMG_EXT:
        return "image"
    if e in {".mp4",".mkv",".avi",".mov",".mp3",".wav",".flac",".ogg"}:
        return "media"
    if e in BIN_EXT or size > 200 * 1024 * 1024:
        return "binary"
    try:
        head = p.open("rb").read(4096)
    except OSError:
        return "noperm"
    return "text" if b"\x00" not in head else "binary"
def read_text(path: Path, limit=512 * 1024):
    raw = Path(path).open("rb").read(limit)
    for enc in ("utf-8", "gbk", "big5", "utf-16", "latin-1"):
        try:
            return raw.decode(enc), enc
        except Exception:
            pass
    return raw.decode("utf-8", "replace"), "utf-8(replace)"

def hexdump(data: bytes, start=0, width=16):
    lines = []
    for i in range(0, len(data), width):
        chunk = data[i:i + width]
        asc = "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)
        lines.append(f"{start + i:08X}  {' '.join(f'{c:02X}' for c in chunk):<{width * 3}}  {asc}")
    return "\n".join(lines)

def media_info(path: Path):
    import shutil, subprocess
    if not shutil.which("ffprobe"):
        return {"note": "未安装 ffprobe，仅显示基础信息"}
    try:
        out = subprocess.check_output(["ffprobe", "-v", "error", "-show_format", "-show_streams",
                                       "-of", "json", str(path)], stderr=subprocess.DEVNULL).decode("utf-8")
        import json
        return json.loads(out)
    except Exception as e:
        return {"error": str(e)}

class PreviewView:
    """右侧预览面板：show(path) 渲染对应控件"""
    def __init__(self, parent, tokens):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk, self.tokens = tk, ttk, tokens
        self.frame = ttk.Frame(parent)
        self._img = None
        self._path = None
        self._placeholder()

    def _placeholder(self):
        for w in self.frame.winfo_children():
            try:
                w.destroy()
            except self.tk.TclError:
                pass
        self.ttk.Label(self.frame, text="选择文件以预览", style="Muted.TLabel").pack(expand=True)
    def set_tokens(self, tokens):
        """换主题时只改已渲染文本控件的颜色，不重新读文件（避免每帧 IO）。"""
        self.tokens = tokens or {}
        for w in self.frame.winfo_children():
            try:
                if isinstance(w, self.tk.Text):
                    w.configure(bg=self.tokens.get("bg", "#1e1f22"),
                                fg=self.tokens.get("fg", "#e6e6e6"),
                                insertbackground=self.tokens.get("fg", "#e6e6e6"))
            except (self.tk.TclError, AttributeError):
                pass
    def show(self, path):
        for w in self.frame.winfo_children():
            w.destroy()
        self._img = None
        p = Path(path)
        self._path = p
        if not p.exists():
            self._label("文件不存在"); return
        kind = detect(p)
        if kind == "text":
            self._text(p)
        elif kind == "image":
            self._image(p)
        elif kind == "dir":
            self._dir(p)
        elif kind == "media":
            self._kv(media_info(p))
        else:
            self._hex(p)
    def _label(self, s):
        l = self.ttk.Label(self.frame, text=s); l.pack(pady=20); return l
    def _text(self, p):
        limit = 128 * 1024
        try:
            size = p.stat().st_size
        except OSError:
            size = 0
        txt, enc = read_text(p, limit)
        if size > limit:
            txt += f"\n\n…（仅预览前 {limit // 1024} KB，共 {size:,} 字节）"
        t = self.tk.Text(self.frame, wrap="none", font=("Consolas", 10),
                         bg=self.tokens["bg"], fg=self.tokens["fg"], insertbackground=self.tokens["fg"])
        t.insert("1.0", txt); t.config(state="disabled")
        try:
            from . import fluent
            fluent.bind_smooth_wheel(t, units=3)
        except Exception:
            pass
        sb = self.ttk.Scrollbar(self.frame, command=t.yview); t.config(yscrollcommand=sb.set)
        t.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self._label(f"[{enc}] {len(txt):,} 字符").pack(side="top", anchor="w")
    def _image(self, p):
        try:
            from PIL import Image, ImageTk
            im = Image.open(p); im.thumbnail((520, 520))
            self._img = ImageTk.PhotoImage(im)
            self.ttk.Label(self.frame, image=self._img).pack(pady=10)
        except Exception:
            self._label("无法预览该图片（需 Pillow）")
    def _hex(self, p):
        data = p.open("rb").read(4096)
        t = self.tk.Text(self.frame, font=("Consolas", 9), bg=self.tokens["bg"], fg=self.tokens["fg"])
        t.insert("1.0", hexdump(data)); t.config(state="disabled")
        t.pack(fill="both", expand=True)
    def _dir(self, p):
        t = self.tk.Text(self.frame, font=("Consolas", 10), bg=self.tokens["bg"], fg=self.tokens["fg"])
        for i, item in enumerate(Path(p).iterdir()):
            t.insert("end", f"{'[D] ' if item.is_dir() else '    '}{item.name}\n")
            if i > 400:
                t.insert("end", "…\n"); break
        t.config(state="disabled"); t.pack(fill="both", expand=True)
    def _kv(self, d):
        f = self.ttk.Frame(self.frame); f.pack(fill="both", expand=True, padx=8, pady=8)
        for i, (k, v) in enumerate(d.items()):
            self.ttk.Label(f, text=str(k), anchor="w").grid(row=i, column=0, sticky="w")
            self.ttk.Label(f, text=str(v)[:80], anchor="w").grid(row=i, column=1, sticky="w")