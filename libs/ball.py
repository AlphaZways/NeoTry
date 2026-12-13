# -*- coding: utf-8 -*-
"""夸克式「最小化悬浮球」：圆形异形小窗，点击恢复主窗口，全程动画。

Windows 上用分层窗口（UpdateLayeredWindow）实现真正的逐像素透明：
圆形边缘平滑、带阴影、可任意位置悬浮。非 Windows 或分层失败时退回
transparentcolor 方案（硬边圆）。

动画：
  * 出现：0.55 倍放大 + 淡入（out_back）
  * 消失：缩到 0.6 + 淡出
  * 悬停：放大到 1.07；按下：缩到 0.94
  * 拖动：跟随鼠标；单击（位移 < 4px）触发恢复
"""
from __future__ import annotations

import ctypes
import os
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from . import motion

IS_WIN = os.name == "nt"

# ---- Win32 常量 ----
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080
GWL_EXSTYLE = -20
ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
DIB_RGB_COLORS = 0
GA_ROOT = 2




class _BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_long),
                ("biHeight", ctypes.c_long), ("biPlanes", ctypes.c_uint16),
                ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                ("biSizeImage", ctypes.c_uint32), ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", ctypes.c_uint32),
                ("biClrImportant", ctypes.c_uint32)]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", ctypes.c_uint32 * 3)]



# ---- Win32 函数原型（64 位句柄必须显式声明，否则会被截断）----
if IS_WIN:
    from ctypes import wintypes
    _user32 = ctypes.windll.user32
    _gdi32 = ctypes.windll.gdi32
    _user32.GetDC.argtypes = [wintypes.HWND]
    _user32.GetDC.restype = wintypes.HDC
    _user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    _user32.ReleaseDC.restype = ctypes.c_int
    _user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.GetWindowLongW.restype = wintypes.LONG
    _user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
    _user32.SetWindowLongW.restype = wintypes.LONG
    _user32.UpdateLayeredWindow.argtypes = [
        wintypes.HWND, wintypes.HDC, ctypes.POINTER(_POINT), ctypes.POINTER(_SIZE),
        wintypes.HDC, ctypes.POINTER(_POINT), wintypes.DWORD,
        ctypes.POINTER(_BLENDFUNCTION), wintypes.DWORD]
    _user32.UpdateLayeredWindow.restype = wintypes.BOOL
    _gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    _gdi32.CreateCompatibleDC.restype = wintypes.HDC
    _gdi32.DeleteDC.argtypes = [wintypes.HDC]
    _gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    _gdi32.SelectObject.restype = wintypes.HGDIOBJ
    _gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    _gdi32.CreateDIBSection.argtypes = [
        wintypes.HDC, ctypes.POINTER(_BITMAPINFO), wintypes.UINT,
        ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
    _gdi32.CreateDIBSection.restype = wintypes.HBITMAP


def _top_hwnd(win):
    try:
        hwnd = int(win.winfo_id())
        root = ctypes.windll.user32.GetAncestor(hwnd, GA_ROOT)
        return int(root) if root else hwnd
    except Exception:
        return 0


def _premultiplied_bgra(img: Image.Image):
    """RGBA -> 预乘 alpha 的 BGRA bytes（UpdateLayeredWindow 要求）。"""
    img = img.convert("RGBA")
    buf = bytearray()
    data = img.getdata()
    for r, g, b, a in data:
        if a == 0:
            buf += b"\x00\x00\x00\x00"
        else:
            buf += bytes(((b * a) // 255, (g * a) // 255, (r * a) // 255, a))
    return bytes(buf)


class _LayeredWindow:
    """把 PIL 图像画到分层窗口上（逐像素 alpha）。"""

    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.ok = False
        self._dc_screen = None
        self._dibs = {}
        if not IS_WIN or not hwnd:
            return
        try:
            user32 = ctypes.windll.user32
            style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE,
                                  style | WS_EX_LAYERED | WS_EX_TOOLWINDOW)
            self.ok = True
        except Exception:
            self.ok = False

    def paint(self, img, x, y, alpha=255):
        """把图像贴到分层窗口；同尺寸的 DIB 会复用，逐帧只剩一次 UpdateLayeredWindow。"""
        if not self.ok:
            return False
        try:
            user32 = ctypes.windll.user32
            gdi32 = ctypes.windll.gdi32
            w, h = img.size
            key = (w, h)
            cached = self._dibs.get(key)
            if cached is None:
                data = _premultiplied_bgra(img)
                if self._dc_screen is None:
                    self._dc_screen = user32.GetDC(0)
                hdc_mem = gdi32.CreateCompatibleDC(self._dc_screen)
                bmi = _BITMAPINFO()
                bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
                bmi.bmiHeader.biWidth = w
                bmi.bmiHeader.biHeight = -h
                bmi.bmiHeader.biPlanes = 1
                bmi.bmiHeader.biBitCount = 32
                bmi.bmiHeader.biCompression = 0
                bits = ctypes.c_void_p()
                hbmp = gdi32.CreateDIBSection(hdc_mem, ctypes.byref(bmi), DIB_RGB_COLORS,
                                              ctypes.byref(bits), None, 0)
                if not hbmp:
                    gdi32.DeleteDC(hdc_mem)
                    return False
                ctypes.memmove(bits, data, len(data))
                gdi32.SelectObject(hdc_mem, hbmp)
                cached = (hdc_mem, hbmp)
                self._dibs[key] = cached
            hdc_mem = cached[0]
            if self._dc_screen is None:
                self._dc_screen = user32.GetDC(0)
            blend = _BLENDFUNCTION(AC_SRC_OVER, 0, max(0, min(255, int(alpha))), AC_SRC_ALPHA)
            dst = _POINT(int(x), int(y))
            size = _SIZE(w, h)
            src = _POINT(0, 0)
            return bool(user32.UpdateLayeredWindow(
                self.hwnd, self._dc_screen, ctypes.byref(dst), ctypes.byref(size),
                hdc_mem, ctypes.byref(src), 0, ctypes.byref(blend), ULW_ALPHA))
        except Exception:
            return False

    def close(self):
        try:
            gdi32 = ctypes.windll.gdi32
            user32 = ctypes.windll.user32
            for hdc, hbmp in self._dibs.values():
                try:
                    gdi32.DeleteObject(hbmp)
                except Exception:
                    pass
                try:
                    gdi32.DeleteDC(hdc)
                except Exception:
                    pass
            self._dibs.clear()
            if self._dc_screen:
                user32.ReleaseDC(0, self._dc_screen)
                self._dc_screen = None
        except Exception:
            pass


class MiniBall:
    """圆形悬浮球窗口。"""

    def __init__(self, app, icon_path, on_click=None, base=46):
        self.app = app
        self.on_click = on_click
        self.base = int(theme_px(base))
        self.scale = 1.0
        self.alpha = 0.0
        self._tween = None
        self._drag = None
        self._master = self._build_master(icon_path)
        self.win = tk.Toplevel(app)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.withdraw()
        self.win.configure(bg="#000000")
        self._size = self.base
        self._x = 0
        self._y = 0
        self._layered = _LayeredWindow(_top_hwnd(self.win)) if IS_WIN else None
        self._fallback_img = None
        self._fallback_label = None
        if not (self._layered and self._layered.ok):
            self._setup_fallback()

        self.win.bind("<ButtonPress-1>", self._press)
        self.win.bind("<B1-Motion>", self._motion)
        self.win.bind("<ButtonRelease-1>", self._release)
        self.win.bind("<Enter>", lambda e: self._hover(True))
        self.win.bind("<Leave>", lambda e: self._hover(False))
        self.win.bind("<Double-Button-1>", lambda e: self._click())

    # ---------------------------------------------------------- 图像
    def _build_master(self, icon_path):
        """圆形图标 + 外发光阴影，母版 128px。"""
        S = 128
        canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas)
        pad = 8
        r = (S - pad * 2) // 2
        cx = cy = S // 2
        # 阴影
        shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).ellipse([pad - 2, pad + 1, S - pad + 2, S - pad + 5],
                                       fill=(0, 0, 0, 120))
        canvas = Image.alpha_composite(canvas, shadow.filter(ImageFilter.GaussianBlur(5)))
        # 图标本体（圆形裁切）
        try:
            icon = Image.open(icon_path).convert("RGBA")
        except Exception:
            icon = Image.new("RGBA", (S, S), (91, 140, 247, 255))
        icon = icon.resize((r * 2, r * 2), Image.LANCZOS)
        mask = Image.new("L", (r * 2, r * 2), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, r * 2 - 1, r * 2 - 1], fill=255)
        body = Image.new("RGBA", (r * 2, r * 2), (0, 0, 0, 0))
        body.paste(icon, (0, 0), mask)
        canvas.alpha_composite(body, (cx - r, cy - r))
        # 高光描边
        d = ImageDraw.Draw(canvas)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 70), width=2)
        return canvas

    def _image_at(self, scale):
        size = max(12, int(round(self.base * scale)))
        cache = self.__dict__.setdefault("_img_cache", {})
        img = cache.get(size)
        if img is None:
            img = self._master.resize((size, size), Image.LANCZOS)
            if len(cache) > 96:
                cache.clear()
            cache[size] = img
        return img

    # ---------------------------------------------------------- 平台
    def _setup_fallback(self):
        try:
            self.win.attributes("-alpha", 0.0)
        except tk.TclError:
            pass
        key = "#ff00fe"
        try:
            self.win.attributes("-transparentcolor", key)
        except tk.TclError:
            pass
        self._fallback = tk.Canvas(self.win, width=self.base, height=self.base,
                                   bg=key, highlightthickness=0, bd=0)
        self._fallback.pack()
        from PIL import ImageTk
        self._fallback_img = ImageTk.PhotoImage(self._image_at(1.0))
        self._fallback.create_image(self.base // 2, self.base // 2, image=self._fallback_img)
        self._fallback.bind("<ButtonPress-1>", self._press)
        self._fallback.bind("<B1-Motion>", self._motion)
        self._fallback.bind("<ButtonRelease-1>", self._release)

    def _apply(self, scale, alpha):
        self.scale, self.alpha = scale, alpha
        size = max(12, int(round(self.base * scale)))
        img = self._image_at(scale)
        if self._layered and self._layered.ok:
            try:
                self.win.geometry(f"{size}x{size}+{self._x}+{self._y}")
            except tk.TclError:
                pass
            self._layered.paint(img, self._x, self._y, alpha)
        else:
            from PIL import ImageTk
            self._fallback_img = ImageTk.PhotoImage(img)
            try:
                self._fallback.configure(width=size, height=size)
                self._fallback.delete("all")
                self._fallback.create_image(size // 2, size // 2, image=self._fallback_img)
                self.win.geometry(f"{size}x{size}+{self._x}+{self._y}")
                self.win.attributes("-alpha", max(0.0, min(1.0, alpha / 255.0)))
            except tk.TclError:
                pass

    # ---------------------------------------------------------- 动画
    def _animate(self, target_scale, target_alpha, ms, done=None, easing="out_cubic"):
        if self._tween is not None:
            self._tween.stop()
        s0, a0 = self.scale, self.alpha
        s1, a1 = target_scale, target_alpha

        def step(p):
            self._apply(s0 + (s1 - s0) * p, a0 + (a1 - a0) * p)

        def finish():
            self._tween = None
            if done:
                done()

        self._tween = motion.Tween(self.win, ms, step, done=finish, easing=easing).start()

    def show(self, x=None, y=None, animate=True):
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        if x is None:
            x = sw - self.base - 28
        if y is None:
            y = sh - self.base - 96
        self._x, self._y = int(x), int(y)
        self.win.deiconify()
        if not (self._layered and self._layered.ok):
            try:
                self.win.attributes("-alpha", 1.0)
            except tk.TclError:
                pass
        self.win.lift()
        if animate:
            self._apply(0.55 * self.base / self.base, 0)
            self._animate(1.0, 255, 240, easing="out_back")
        else:
            self._apply(1.0, 255)

    def hide(self, animate=True, then=None):
        if animate:
            self._animate(0.6, 0, 150, easing="in_out_quad",
                          done=lambda: (self.win.withdraw(), then and then()))
        else:
            self.win.withdraw()
            if then:
                then()

    def destroy(self):
        try:
            if self._tween:
                self._tween.stop()
            if self._layered:
                self._layered.close()
            self.win.destroy()
        except tk.TclError:
            pass

    # ---------------------------------------------------------- 交互
    def _press(self, event):
        self._drag = {"rx": event.x_root, "ry": event.y_root,
                      "x": self._x, "y": self._y, "moved": False}
        self._animate(0.94, 235, 90)

    def _motion(self, event):
        if not self._drag:
            return
        dx = event.x_root - self._drag["rx"]
        dy = event.y_root - self._drag["ry"]
        if abs(dx) > 3 or abs(dy) > 3:
            self._drag["moved"] = True
        self._x = self._drag["x"] + dx
        self._y = self._drag["y"] + dy
        self._apply(self.scale, self.alpha)

    def _release(self, event):
        moved = bool(self._drag and self._drag.get("moved"))
        self._drag = None
        self._animate(1.0, 255, 120)
        if not moved:
            self._click()

    def _click(self):
        if callable(self.on_click):
            try:
                self.on_click()
            except Exception:
                pass

    def _hover(self, inside):
        if self._drag:
            return
        self._animate(1.07 if inside else 1.0, 255, 140)

    # ---------------------------------------------------------- 定位
    def center(self):
        return (self._x + self.base // 2, self._y + self.base // 2)


def theme_px(v):
    try:
        from . import theme
        return theme.px(v)
    except Exception:
        return int(v)
