# -*- coding: utf-8 -*-
"""Windows 11 原生窗口边框美化（DWM）：圆角、深色/主题色标题栏、主题色描边。

做法是调用 DWM 的私有属性，**保留系统原生边框**——因此贴边、最大化、最小化、
Win+方向键这些系统动画与行为完全不变，只是外观跟着 NeoTry 的配色走。

非 Windows 或调用失败时全部静默跳过，返回 False，程序照常运行。
"""
from __future__ import annotations

import ctypes
import os

from . import color

# DWM 窗口属性编号（Windows 11 SDK）
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36

DWMWCP_DEFAULT = 0
DWMWCP_DONOTROUND = 1
DWMWCP_ROUND = 2
DWMWCP_ROUNDSMALL = 3

_GA_ROOT = 2


def supported():
    return os.name == "nt"


def _colorref(hex_color):
    """'#rrggbb' -> COLORREF(0x00BBGGRR)；无法解析返回 0xFFFFFFFF（表示"不设置"）。"""
    rgb = color.parse(hex_color)
    if rgb is None:
        return 0xFFFFFFFF
    r, g, b = rgb
    return (b << 16) | (g << 8) | r


def _top_hwnd(win):
    """取顶层窗口句柄（Tk 的 toplevel 外面还有一层 wrapper）。"""
    try:
        hwnd = int(win.winfo_id())
        user32 = ctypes.windll.user32
        root = user32.GetAncestor(hwnd, _GA_ROOT)
        return int(root) if root else hwnd
    except Exception:
        return 0


class FrameThemer:
    """把主窗口的边框刷成当前主题的样式。"""

    def __init__(self, win, tokens=None):
        self.win = win
        self.tokens = tokens or {}
        self.hwnd = 0
        self.applied = False

    # -- 内部
    def _set(self, attr, value):
        if not self.hwnd:
            return False
        try:
            data = ctypes.c_int(int(value))
            hr = ctypes.windll.dwmapi.DwmSetWindowAttribute(
                self.hwnd, int(attr), ctypes.byref(data), ctypes.sizeof(data))
            return hr == 0
        except Exception:
            return False

    def _flush(self):
        try:
            user32 = ctypes.windll.user32
            swp = 0x0001 | 0x0002 | 0x0004 | 0x0020  # NOSIZE|NOMOVE|NOZORDER|FRAMECHANGED
            user32.SetWindowPos(self.hwnd, 0, 0, 0, 0, 0, swp)
        except Exception:
            pass

    # -- 外部
    def apply(self, tokens=None, rounded=True, accent_border=True):
        if not supported():
            return False
        if tokens is not None:
            self.tokens = tokens
        t = self.tokens
        if not t:
            return False
        self.hwnd = _top_hwnd(self.win)
        if not self.hwnd:
            return False
        dark = t.get("kind") == "dark"
        ok = self._set(DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if dark else 0)
        ok = self._set(DWMWA_WINDOW_CORNER_PREFERENCE,
                       DWMWCP_ROUND if rounded else DWMWCP_DONOTROUND) or ok
        # 只改边框色：标题栏交给系统深色模式（自带白色文字），避免自定义标题色把文字压暗
        border = color.mix(t.get("border", "#333333"), t.get("accent", "#5b8cf7"),
                           0.45 if accent_border else 0.15)
        ok = self._set(DWMWA_BORDER_COLOR, _colorref(border)) or ok
        self._flush()
        self.applied = ok
        return ok

    def refresh(self):
        return self.apply()


def apply_frame(win, tokens=None, rounded=True):
    """一次性入口：失败返回 False，不抛异常。"""
    try:
        return FrameThemer(win, tokens).apply(rounded=rounded)
    except Exception:
        return False


def set_taskbar_identity(app_id="NeoTry.FileManager"):
    """让任务栏按 NeoTry 的图标/身份分组，而不是 pythonw.exe。

    必须在创建窗口之前调用。
    """
    if not supported():
        return False
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(app_id))
        return True
    except Exception:
        return False


def set_window_icon(win, ico_path):
    """显式给窗口设置大小图标（WM_SETICON），确保任务栏与 Alt+Tab 用我们的图标。

    Tk 的 iconbitmap 有时只影响标题栏；这里同时设置 ICON_BIG / ICON_SMALL。
    """
    if not supported():
        return False
    try:
        hwnd = _top_hwnd(win)
        if not hwnd:
            return False
        user32 = ctypes.windll.user32
        from ctypes import wintypes
        user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                      ctypes.c_int, ctypes.c_int, wintypes.UINT]
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                        wintypes.WPARAM, wintypes.LPARAM]
        user32.SendMessageW.restype = wintypes.LPARAM
        IMAGE_ICON, LR_LOADFROMFILE = 1, 0x10
        WM_SETICON, ICON_SMALL, ICON_BIG = 0x80, 0, 1
        ok = False
        for which, size in ((ICON_BIG, 32), (ICON_SMALL, 16)):
            h = user32.LoadImageW(None, ctypes.c_wchar_p(str(ico_path)), IMAGE_ICON,
                                  size, size, LR_LOADFROMFILE)
            if not h:
                h = user32.LoadImageW(None, ctypes.c_wchar_p(str(ico_path)), IMAGE_ICON,
                                      0, 0, LR_LOADFROMFILE)
            if h:
                user32.SendMessageW(hwnd, WM_SETICON, which, h)
                ok = True
        return ok
    except Exception:
        return False
