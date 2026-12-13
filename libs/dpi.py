# -*- coding: utf-8 -*-
"""Windows 高 DPI 支持：让 Tk 按真实像素渲染，而不是被系统位图拉伸。

在创建任何窗口之前调用 enable_awareness()，窗口建立后用 window_dpi() 取实际 DPI，
再据此设置 Tk 的 scaling 与界面尺寸比例（theme.set_scale）。

非 Windows 或调用失败时全部静默跳过，保持默认 96 DPI 行为。
"""
from __future__ import annotations

import ctypes
import os

_AWARE = None


def enable_awareness():
    """开启 Per-Monitor V2（失败退回 System Aware）。必须在 Tk 窗口创建前调用。"""
    global _AWARE
    if _AWARE is not None:
        return _AWARE
    if os.name != "nt":
        _AWARE = False
        return False
    try:
        user32 = ctypes.windll.user32
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            _AWARE = True
            return True
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        _AWARE = True
        return True
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
        _AWARE = True
        return True
    except Exception:
        _AWARE = False
        return False


def window_dpi(win, default=96):
    """取窗口所在显示器的 DPI（96 = 100%）。"""
    if os.name != "nt":
        return default
    try:
        return int(ctypes.windll.user32.GetDpiForWindow(win.winfo_id())) or default
    except Exception:
        try:
            return int(ctypes.windll.user32.GetDeviceCaps(
                ctypes.windll.user32.GetDC(0), 88)) or default
        except Exception:
            return default
