# -*- coding: utf-8 -*-
"""轻量动画引擎：基于 after() 的手写补间，零第三方依赖。

提供：
    ease(name, p)                     缓动曲线
    Tween(master, ms, fn, done)       通用补间（可 stop，可被 stop_all 清理）
    fade_in(win, ms, slide)           窗口淡入 + 轻微上浮
    fade_out(win, ms, destroy)        窗口淡出后销毁
    slide_in(win, dx, dy)             从偏移位置滑入
    stop_all(win)                     清理挂在某窗口上的全部动画

约定：任何动画异常都被吞掉——美化效果绝不能影响主流程可用性。
"""
from __future__ import annotations

import re
import time
import tkinter as tk


# ---------------------------------------------------------------- 缓动
def _linear(p):
    return p


def _out_quad(p):
    return 1 - (1 - p) ** 2


def _in_out_quad(p):
    return 2 * p * p if p < 0.5 else 1 - (-2 * p + 2) ** 2 / 2


def _out_cubic(p):
    return 1 - (1 - p) ** 3


def _in_out_cubic(p):
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def _out_quint(p):
    return 1 - (1 - p) ** 5


def _out_back(p, s=1.70158):
    c3 = s + 1
    return 1 + c3 * (p - 1) ** 3 + s * (p - 1) ** 2


EASINGS = {
    "linear": _linear,
    "out_quad": _out_quad,
    "in_out_quad": _in_out_quad,
    "out_cubic": _out_cubic,
    "in_out_cubic": _in_out_cubic,
    "out_quint": _out_quint,
    "out_back": _out_back,
}


def ease(name, p):
    fn = EASINGS.get(str(name or "").lower(), _out_cubic)
    return fn(max(0.0, min(1.0, float(p))))


# ---------------------------------------------------------------- 补间
def _alive(widget):
    try:
        return bool(widget.winfo_exists())
    except Exception:
        return False


class Tween:
    """把 0..1 的进度按缓动曲线喂给 fn(progress)。"""

    def __init__(self, master, ms, fn, done=None, easing="out_cubic"):
        self.master = master
        self.ms = max(1, int(ms or 1))
        self.fn, self.done = fn, done
        self.easing = EASINGS.get(str(easing or "").lower(), _out_cubic)
        self._job, self._start, self._finished = None, None, False
        self.stopped = False
        self.progress = 0.0
        try:
            bucket = getattr(master, "_dsh_tweens", None)
            if bucket is None:
                bucket = []
                setattr(master, "_dsh_tweens", bucket)
            bucket.append(self)
        except Exception:
            pass

    # -- 生命周期
    def start(self):
        if self._finished or self.stopped:
            return self
        self._start = time.perf_counter()
        self._tick()
        return self

    def stop(self):
        self.stopped = True
        if self._job is not None:
            try:
                self.master.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        self._unregister()
        return self

    def _unregister(self):
        try:
            bucket = getattr(self.master, "_dsh_tweens", None)
            if bucket and self in bucket:
                bucket.remove(self)
        except Exception:
            pass

    def _finish(self):
        if self._finished:
            return
        self._finished = True
        self.progress = 1.0
        if self._job is not None:
            try:
                self.master.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        self._unregister()
        if self.done:
            try:
                self.done()
            except tk.TclError:
                pass
            except Exception:
                pass

    def _tick(self):
        if self.stopped or self._finished:
            return
        if not _alive(self.master):
            self.stopped = True
            self._unregister()
            return
        elapsed = (time.perf_counter() - self._start) * 1000.0
        raw = min(1.0, elapsed / self.ms)
        self.progress = raw
        try:
            self.fn(self.easing(raw))
        except tk.TclError:
            self.stopped = True
            self._unregister()
            return
        except Exception:
            pass
        if raw >= 1.0:
            self._finish()
            return
        interval = max(1, min(16, int(self.ms / 12)))
        try:
            self._job = self.master.after(interval, self._tick)
        except tk.TclError:
            self.stopped = True


def stop_all(widget):
    """停止某窗口上所有动画（窗口销毁前调用，避免 after 回调打到死控件）。"""
    for tw in list(getattr(widget, "_dsh_tweens", []) or []):
        try:
            tw.stop()
        except Exception:
            pass
    try:
        widget._dsh_tweens = []
    except Exception:
        pass


# ---------------------------------------------------------------- 窗口动画
_GEOM = re.compile(r"^(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)$")


def set_alpha(win, value):
    """设置窗口透明度；平台不支持时返回 False。"""
    try:
        win.attributes("-alpha", max(0.0, min(1.0, float(value))))
        return True
    except (tk.TclError, AttributeError, TypeError):
        return False


def _geometry(win):
    try:
        win.update_idletasks()
        m = _GEOM.match(win.geometry().strip())
        if not m:
            return None
        return [int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))]
    except Exception:
        return None


def fade_in(win, ms=280, slide=18, easing="out_cubic", min_alpha=0.02):
    """淡入 + 上浮。不支持 alpha 的平台退化为"只滑动"。"""
    geo = _geometry(win)
    transparent = set_alpha(win, 0.0)
    if geo is None:
        if transparent:
            set_alpha(win, 1.0)
        return None
    w, h, x, y0 = geo
    y_start = y0 + max(0, int(slide or 0))
    if not transparent:
        # 不支持透明：只做位移
        return Tween(win, ms, lambda p: win.geometry(f"{w}x{h}+{x}+{int(y_start - slide * p)}"),
                     done=lambda: win.geometry(f"{w}x{h}+{x}+{y0}"), easing=easing).start()

    def step(p):
        set_alpha(win, max(min_alpha, p))
        win.geometry(f"{w}x{h}+{x}+{int(y_start - slide * p)}")

    def done():
        set_alpha(win, 1.0)
        try:
            win.geometry(f"{w}x{h}+{x}+{y0}")
        except tk.TclError:
            pass

    return Tween(win, ms, step, done=done, easing=easing).start()


def fade_out(win, ms=200, destroy=True, easing="in_out_quad"):
    """淡出，然后（可选）销毁窗口。"""
    if not set_alpha(win, 0.999):
        if destroy:
            try:
                win.after(max(1, int(ms)), win.destroy)
            except tk.TclError:
                pass
        return None

    def step(p):
        set_alpha(win, max(0.0, 1.0 - p))

    def done():
        if destroy:
            try:
                win.destroy()
            except tk.TclError:
                pass
        else:
            set_alpha(win, 1.0)

    return Tween(win, ms, step, done=done, easing=easing).start()


def slide_in(win, dx=0, dy=22, ms=280, easing="out_cubic"):
    geo = _geometry(win)
    if geo is None:
        return None
    w, h, x0, y0 = geo
    x_start, y_start = x0 + int(dx), y0 + int(dy)

    def step(p):
        win.geometry(f"{w}x{h}+{int(x_start - dx * p)}+{int(y_start - dy * p)}")

    return Tween(win, ms, step,
                 done=lambda: win.geometry(f"{w}x{h}+{x0}+{y0}"), easing=easing).start()
