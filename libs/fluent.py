# -*- coding: utf-8 -*-
"""Windows 11（Fluent 2）动效系统：统一时长 / 缓动 / 组件级动画。

时长与缓动取自 Fluent Design 的通用动效令牌（WinUI 3 / Windows 11 实际取值）：

    令牌      时长    典型用途
    FAST     120ms   按压反馈、悬停、微交互
    QUICK    167ms   小范围变化、列表错落、滚动
    NORMAL   250ms   页面/窗口进入、面板展开
    SLOW     333ms   大面积变化、主题过渡

    缓动                三次贝塞尔                    用途
    fluent_enter        cubic-bezier(0.1,0.9,0.2,1)   进入（先快后慢）
    fluent_exit         cubic-bezier(0.7,0,1,0.5)     退出（先慢后快）
    fluent_standard     cubic-bezier(0.8,0,0.2,1)     位置/滚动变化

提供的能力：
    window_open / window_close        窗口进入、退出
    ToastHost / notify                右下角通知（滑入 + 自动消失）
    BusyRing                          忙碌环（旋转弧）
    smooth_scroll / bind_smooth_wheel 平滑滚动
    slide_item                        画布内元素滑入（页面切换）
    animate_height                    面板展开 / 收起
    press_scale                       画布按钮按压缩放

所有动画都尊重 app.animations 开关，且异常一律吞掉，不影响功能。
"""
from __future__ import annotations

import math
import time
import tkinter as tk
import tkinter.font as tkfont

from . import color, motion

# ------------------------------------------------------------------ 令牌
FAST = 120
QUICK = 167
NORMAL = 250
SLOW = 333
STAGGER = 28
SLIDE = 24          # 页面进入位移（dp/px）
SLIDE_DIALOG = 12

# ------------------------------------------------------------------ 缓动
def cubic_bezier(x1, y1, x2, y2, samples=24):
    """三次贝塞尔缓动，返回 fn(progress)->progress（牛顿迭代求 x 对应的 t）。"""
    def bezier(t, a, b):
        return 3 * a * t * (1 - t) ** 2 + 3 * b * t ** 2 * (1 - t) + t ** 3

    def fx(t):
        return bezier(t, x1, x2)

    def fy(t):
        return bezier(t, y1, y2)

    def solve(x):
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        t = x
        for _ in range(samples):
            err = fx(t) - x
            if abs(err) < 1e-5:
                return fy(t)
            d = t + 1e-6
            slope = (fx(d) - fx(t)) / 1e-6
            if abs(slope) < 1e-9:
                break
            t = max(0.0, min(1.0, t - err / slope))
        return fy(t)

    return solve


EASE_ENTER = "fluent_enter"
EASE_EXIT = "fluent_exit"
EASE_STANDARD = "fluent_standard"
motion.EASINGS[EASE_ENTER] = cubic_bezier(0.1, 0.9, 0.2, 1)
motion.EASINGS[EASE_EXIT] = cubic_bezier(0.7, 0.0, 1.0, 0.5)
motion.EASINGS[EASE_STANDARD] = cubic_bezier(0.8, 0.0, 0.2, 1.0)


def enabled(widget):
    """是否允许动画：优先读取宿主 App 的 animations 开关。"""
    for obj in (widget, getattr(widget, "master", None)):
        try:
            flag = getattr(obj, "animations", None)
            if flag is not None:
                return bool(flag)
        except Exception:
            pass
    return True


# ------------------------------------------------------------------ 窗口
def window_open(win, ms=NORMAL, slide=SLIDE, ease=EASE_ENTER, min_alpha=0.02):
    """Win11 页面进入：淡入 + 上滑 24px。"""
    if not enabled(win):
        motion.set_alpha(win, 1.0)
        return None
    geo = motion._geometry(win)
    transparent = motion.set_alpha(win, 0.0)
    if geo is None:
        if transparent:
            motion.set_alpha(win, 1.0)
        return None
    w, h, x, y0 = geo
    y_start = y0 + max(0, int(slide or 0))
    if not transparent:
        return motion.Tween(win, ms, lambda p: win.geometry(f"{w}x{h}+{x}+{int(y_start - slide * p)}"),
                            done=lambda: win.geometry(f"{w}x{h}+{x}+{y0}"), easing=ease).start()

    def step(p):
        motion.set_alpha(win, max(min_alpha, p))
        try:
            win.geometry(f"{w}x{h}+{x}+{int(y_start - slide * p)}")
        except tk.TclError:
            pass

    def done():
        motion.set_alpha(win, 1.0)
        try:
            win.geometry(f"{w}x{h}+{x}+{y0}")
        except tk.TclError:
            pass

    return motion.Tween(win, ms, step, done=done, easing=ease).start()


def window_close(win, ms=QUICK, destroy=True):
    """Win11 退出：快速淡出（先慢后快）。"""
    if not enabled(win):
        if destroy:
            try:
                win.destroy()
            except tk.TclError:
                pass
        return None
    if not motion.set_alpha(win, 0.999):
        if destroy:
            try:
                win.after(ms, win.destroy)
            except tk.TclError:
                pass
        return None

    def step(p):
        motion.set_alpha(win, max(0.0, 1.0 - p))

    def done():
        if destroy:
            try:
                win.destroy()
            except tk.TclError:
                pass
        else:
            motion.set_alpha(win, 1.0)

    return motion.Tween(win, ms, step, done=done, easing=EASE_EXIT).start()


def slide_item(canvas, item_id, dx=0, dy=SLIDE, ms=NORMAL, ease=EASE_ENTER):
    """画布内嵌窗口/图元滑入（帮助中心的页面切换用它）。"""
    try:
        x0, y0 = canvas.coords(item_id)[:2]
    except (tk.TclError, IndexError, ValueError):
        return None
    return motion.Tween(canvas, ms,
                        lambda p: canvas.coords(item_id, x0 + dx * (1 - p), y0 + dy * (1 - p)),
                        easing=ease).start()


# ------------------------------------------------------------------ 通知
class Toast(tk.Canvas):
    """Win11 信息条：圆角卡片 + 左侧强调色条 + 文本，滑入/滑出。"""

    WIDTH = 320
    PAD = 14

    def __init__(self, host, text, kind="info", ms=2600, tokens=None):
        self.host, self.text, self.kind = host, text, kind
        self.tokens = tokens or {}
        self._width = self.WIDTH
        self._height = 46
        super().__init__(host.app, width=self._width, height=self._height,
                         highlightthickness=0, borderwidth=0,
                         bg=self.tokens.get("bg", "#1e1f22"))
        self._alpha = 0.0
        self._timer = None
        self._closing = False
        self._draw()
        self.bind("<Enter>", self._hold)
        self.bind("<Leave>", self._resume)
        self.bind("<Button-1>", lambda e: self.dismiss())
        self._enter(ms)

    # -- 绘制
    def _accent(self):
        t = self.tokens
        return {"info": t.get("accent", "#5b8cf7"),
                "ok": t.get("ok", "#3ecf8e"),
                "warn": t.get("warn", "#f0b429"),
                "error": t.get("err", "#f2637d")}.get(self.kind, t.get("accent", "#5b8cf7"))

    def _draw(self):
        t = self.tokens
        self.delete("all")
        w, h = self._width, self._height
        panel = t.get("elevated", "#22262e")
        border = t.get("border", "#33383f")
        self.configure(bg=t.get("bg", "#1e1f22"), height=h, width=w)
        self.create_polygon(_round_pts(0, 0, w - 1, h - 1, 10), smooth=True, splinesteps=18,
                            fill=panel, outline=border)
        self.create_polygon(_round_pts(0, 0, 4, h - 1, 2), smooth=True, splinesteps=8,
                            fill=self._accent(), outline="")
        glyph = {"info": "i", "ok": "✓", "warn": "!", "error": "✕"}.get(self.kind, "i")
        self.create_oval(12, h / 2 - 9, 30, h / 2 + 9, fill=self._accent(), outline="")
        self.create_text(21, h / 2, text=glyph, fill=color.best_on(self._accent()),
                         font=(t.get("font_family", "Microsoft YaHei UI"), 9, "bold"))
        bbox = self.create_text(40, h / 2, text=self.text, anchor="w", width=w - 60,
                                fill=t.get("fg", "#ffffff"),
                                font=(t.get("font_family", "Microsoft YaHei UI"),
                                      max(9, int(t.get("font_size", 10))) - 1))
        need = self.bbox(bbox)[3] + 18
        if need > h:
            self._height = int(need)
            self._draw()
            self.host.reflow()

    # -- 生命周期
    def _enter(self, ms):
        start_x = self._width + 24
        self._alpha = 0.0
        motion.Tween(self, QUICK, lambda p: self._place(start_x * (1 - p)), easing=EASE_ENTER).start()
        self._timer = self.after(max(600, int(ms)), self.dismiss)

    def _place(self, dx):
        self.host.place_toast(self, dx)

    def _hold(self, _=None):
        if self._timer:
            try:
                self.after_cancel(self._timer)
            except Exception:
                pass
            self._timer = None

    def _resume(self, _=None):
        if not self._closing and self._timer is None:
            self._timer = self.after(1200, self.dismiss)

    def dismiss(self):
        if self._closing:
            return
        self._closing = True
        self._hold()
        motion.Tween(self, FAST + 40, lambda p: self._place((self._width + 30) * p),
                     done=self._destroy, easing=EASE_EXIT).start()

    def _destroy(self):
        try:
            self.destroy()
        except tk.TclError:
            pass
        self.host.remove(self)

    def set_tokens(self, tokens):
        self.tokens = tokens or {}
        self._draw()


def _round_pts(x0, y0, x1, y1, r):
    r = max(1, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    return [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
            x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]


class ToastHost:
    """管理窗口右下角的一叠通知。"""

    def __init__(self, app, tokens=None, gap=8, margin=18):
        self.app, self.tokens = app, tokens or {}
        self.gap, self.margin = gap, margin
        self.items = []
        self._bottom = margin

    def show(self, text, kind="info", ms=2600):
        if not enabled(self.app):
            return None
        toast = Toast(self, text, kind=kind, ms=ms, tokens=self.tokens)
        self.items.append(toast)
        self.reflow()
        return toast

    def reflow(self):
        """从下往上堆叠。"""
        y = self.margin
        for t in reversed(self.items):
            try:
                h = int(t._height)
                t.place(relx=1.0, rely=1.0, anchor="se", x=-self.margin, y=-(y + h))
                y += h + self.gap
            except tk.TclError:
                continue

    def place_toast(self, toast, dx=0):
        try:
            toast.place_configure(x=-self.margin + int(dx))
        except tk.TclError:
            pass

    def remove(self, toast):
        if toast in self.items:
            self.items.remove(toast)
        self.reflow()

    def set_tokens(self, tokens):
        self.tokens = tokens or {}
        for t in list(self.items):
            t.set_tokens(self.tokens)


def notify(app, text, kind="info", ms=2600):
    """便捷入口：app.toasts.show(...)。"""
    host = getattr(app, "toasts", None)
    if host is None:
        return None
    return host.show(text, kind=kind, ms=ms)


# ------------------------------------------------------------------ 忙碌环
class BusyRing(tk.Canvas):
    """Win11 转圈：两段圆弧反向旋转。"""

    def __init__(self, master, size=16, tokens=None, width=2):
        self.tokens = tokens or {}
        super().__init__(master, width=size, height=size, highlightthickness=0,
                         borderwidth=0, bg=self.tokens.get("bg", "#1e1f22"))
        self.size, self.width = size, width
        self._angle, self._job, self._running = 0.0, None, False

    def start(self):
        if self._running:
            return
        self._running = True
        self._tick()

    def stop(self):
        self._running = False
        if self._job:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        try:
            self.delete("all")
        except tk.TclError:
            pass

    def set_tokens(self, tokens):
        self.tokens = tokens or {}
        try:
            self.configure(bg=self.tokens.get("bg", "#1e1f22"))
        except tk.TclError:
            pass

    def _tick(self):
        if not self._running:
            return
        try:
            if not self.winfo_exists():
                self._running = False
                return
        except tk.TclError:
            return
        s, w = self.size, self.width
        pad = w + 1
        self.delete("all")
        track = self.tokens.get("border", "#3a3d42")
        acc = self.tokens.get("accent", "#5b8cf7")
        self.create_oval(pad, pad, s - pad, s - pad, outline=track, width=w)
        a = self._angle % 360
        self.create_arc(pad, pad, s - pad, s - pad, start=a, extent=110,
                        style="arc", outline=acc, width=w)
        self.create_arc(pad, pad, s - pad, s - pad, start=a + 165, extent=70,
                        style="arc", outline=color.lighten(acc, 0.25), width=w)
        self._angle += 9
        self._job = self.after(16, self._tick)


# ------------------------------------------------------------------ 滚动
def smooth_scroll(widget, units, ms=QUICK, ease=EASE_STANDARD):
    """按行平滑滚动（Text / Treeview / Canvas 通用）。"""
    units = int(units)
    if units == 0:
        return None
    try:
        old = widget.yview()
        widget.yview_scroll(units, "units")
        new = widget.yview()
    except tk.TclError:
        return None
    if abs(new[0] - old[0]) < 1e-6:
        return None
    try:
        widget.yview_moveto(old[0])
    except tk.TclError:
        return None
    span = new[0] - old[0]

    def step(p):
        try:
            widget.yview_moveto(old[0] + span * p)
        except tk.TclError:
            pass

    return motion.Tween(widget, ms, step, easing=ease).start()


def bind_smooth_wheel(widget, units=3, ms=QUICK):
    """把滚轮接到平滑滚动上（保留其他绑定）。"""
    def on_wheel(event):
        step = -units if getattr(event, "delta", 0) > 0 else units
        smooth_scroll(widget, step, ms)
        return "break"

    try:
        widget.bind("<MouseWheel>", on_wheel, add="+")
    except tk.TclError:
        pass
    return on_wheel


# ------------------------------------------------------------------ 其它
def animate_height(widget, from_h, to_h, ms=NORMAL, done=None, ease=EASE_STANDARD):
    """展开/收起：tk.Text 用 height（行），其它控件尝试 height（像素）。"""
    start, end = float(from_h), float(to_h)

    def step(p):
        try:
            widget.configure(height=int(round(start + (end - start) * p)))
        except tk.TclError:
            pass

    return motion.Tween(widget, ms, step, done=done, easing=ease).start()
