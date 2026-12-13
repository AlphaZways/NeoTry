# -*- coding: utf-8 -*-
"""渐变绘制与美化控件（纯 Canvas 实现，不依赖 Pillow / 图片文件）。

Tk 的 Canvas 没有 alpha 通道，也不能直接填充渐变，这里的做法是：
  * 线性渐变   -> 拆成逐像素色带（float 坐标，肉眼无缝）；
  * 圆角渐变   -> 逐行算出圆角内缩量再画该行色带，得到真正的圆角渐变填充；
  * 半透明玻璃感 -> 用 color.alpha_over() 预先混到底色上（因为不能真透明）。

对外：
    corner_inset(offset, radius)
    paint_rounded_gradient(canvas, box, radius, colors, orient) -> rows
    tint_rows(canvas, rows, c1, c2)      # 只改颜色，用于悬停/动画
    GradientCanvas                        # 自适应尺寸的渐变背景容器
    Divider(parent, tokens)               # 1px 分隔线
    PillButton(master, text, command, tokens, kind)
    ChipRow(master, tokens, on_pick, current)   # 方案色卡选择条
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont

from . import color, motion


# ---------------------------------------------------------------- 基础绘制
def corner_inset(offset, radius):
    """距圆角边缘 offset 像素处，水平方向需要内缩多少。"""
    if radius <= 0:
        return 0.0
    if offset >= radius:
        return 0.0
    dx = radius - max(0.0, offset)
    inner = radius * radius - dx * dx
    return radius - (inner ** 0.5 if inner > 0 else 0.0)


def paint_rounded_gradient(cv, box, radius, colors, tags=(), orient="vertical", steps=220):
    """在 cv 上画一块圆角渐变，返回 [(item_id, p), ...] 便于后续改色。

    steps 限制色带数量：小控件逐像素（完全平滑），
    超长区域（状态条、背景）自动合并色带，避免上千个图元拖慢动画帧。
    """
    x0, y0, x1, y1 = (float(v) for v in box)
    if x1 - x0 < 1 or y1 - y0 < 1:
        return []
    c1, c2 = colors[0], colors[1]
    horizontal = orient == "horizontal"
    start, end = (x0, x1) if horizontal else (y0, y1)
    length = end - start
    n = max(1, min(int(length), max(1, int(steps))))
    unit = length / n
    rows = []
    for i in range(n):
        p = i / max(1, n - 1)
        a = start + i * unit
        b = a + unit
        off = max(0.0, min(a - start, end - b))
        inset = corner_inset(off, radius)
        fill = color.mix(c1, c2, p)
        if horizontal:
            item = cv.create_rectangle(a, y0 + inset, b + 0.6, y1 - inset,
                                       outline="", fill=fill, tags=tags)
        else:
            item = cv.create_rectangle(x0 + inset, a, x1 - inset, b + 0.6,
                                       outline="", fill=fill, tags=tags)
        rows.append((item, p))
    return rows


def tint_rows(cv, rows, c1, c2):
    """只重设颜色，不重建图元（动画帧里用它，开销极小）。"""
    for item, p in rows:
        try:
            cv.itemconfigure(item, fill=color.mix(c1, c2, p))
        except tk.TclError:
            return


# ---------------------------------------------------------------- 渐变背景
class GradientCanvas(tk.Canvas):
    """铺满父容器的渐变画布：尺寸变化后自动重绘（带防抖）。"""

    def __init__(self, master, colors=("#000000", "#111111"), orient="vertical",
                 radius=0, sheen=False, bg=None, **kw):
        kw.setdefault("highlightthickness", 0)
        kw.setdefault("borderwidth", 0)
        super().__init__(master, bg=bg or (colors[1] if colors else "#000000"), **kw)
        self._colors = list(colors)[:2] if colors else ["#000000", "#111111"]
        self._orient, self._radius, self._sheen = orient, radius, sheen
        self._job = None
        self._size = (0, 0)
        self.bind("<Configure>", self._on_resize)

    # -- 外部接口
    def set_colors(self, c1=None, c2=None, redraw=True):
        if c1:
            self._colors[0] = c1
        if c2:
            self._colors[1] = c2
        try:
            self.configure(bg=self._colors[1])
        except tk.TclError:
            pass
        if redraw:
            self.redraw()
        return self

    def redraw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1 or h <= 1:
            return
        self.delete("grad")
        paint_rounded_gradient(self, (0, 0, w, h), self._radius, self._colors,
                               tags=("grad",), orient=self._orient)
        if self._sheen:
            self.create_line(0, 0.5, w, 0.5, fill=color.lighten(self._colors[0], 0.18), tags=("grad",))

    # -- 内部
    def _on_resize(self, event=None):
        size = (getattr(event, "width", 0), getattr(event, "height", 0))
        if size == self._size:
            return
        self._size = size
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
        self._job = self.after(24, self._redraw_safe)

    def _redraw_safe(self):
        self._job = None
        try:
            self.redraw()
        except tk.TclError:
            pass


class Divider(tk.Frame):
    """1px 分隔线。"""

    def __init__(self, master, tokens, orient="horizontal", **kw):
        super().__init__(master, bg=tokens["border"], height=1, width=1, **kw)
        if orient == "vertical":
            self.configure(width=1, height=1)


# ---------------------------------------------------------------- 胶囊按钮
class PillButton(tk.Canvas):
    """圆角渐变按钮：悬停时颜色平滑过渡，比 ttk 按钮更"软"。"""

    KINDS = ("accent", "ghost", "soft", "danger", "plain")

    def __init__(self, master, text="", command=None, tokens=None, kind="accent",
                 height=30, padx=16, radius=None, font=None, width=None, takefocus=True):
        self.tokens = tokens or {}
        t = self.tokens
        super().__init__(master, height=height, width=width or 80, highlightthickness=0,
                         borderwidth=0, bg=t.get("bg", "#1e1f22"), cursor="hand2")
        self.text, self.command, self.kind = text, command, kind if kind in self.KINDS else "accent"
        self._height_px = int(height)
        self._radius = radius if radius is not None else height // 2
        self._font = font or (t.get("font_family", "Microsoft YaHei UI"),
                              max(9, int(t.get("font_size", 10))),
                              "bold" if self.kind == "accent" else "normal")
        self._padx = padx
        self._enabled = True
        self._lift = 0.0          # 0 常态，1 悬停/按下
        self._target = 0.0
        self._tween = None
        self._sunk = False
        self._rows, self._text_id = [], None
        if takefocus:
            self.configure(takefocus=1)
        self._pw = int(width) if width else self._measure()
        self.configure(width=self._pw)
        self.bind("<Configure>", lambda e: self._paint())
        self.bind("<Enter>", lambda e: self._hover(1.0))
        self.bind("<Leave>", lambda e: self._hover(0.0, pressed=False))
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<FocusIn>", lambda e: self._paint())
        self.bind("<FocusOut>", lambda e: self._paint())
        self.bind("<Return>", lambda e: self._fire())
        self.bind("<space>", lambda e: self._fire())

    # -- 尺寸 / 配色
    def _measure(self):
        try:
            f = tkfont.Font(font=self._font)
            return f.measure(self.text) + self._padx * 2
        except Exception:
            return 90

    def _palette(self, lift=0.0):
        t = self.tokens
        if self.kind == "accent":
            c1, c2 = t.get("accent", "#4f8cff"), t.get("accent2", "#9d6bff")
            fg = t.get("on_accent", "#ffffff")
            c1, c2 = color.lighten(c1, 0.13 * lift), color.lighten(c2, 0.13 * lift)
        elif self.kind == "danger":
            c1 = c2 = t.get("err", "#f2637d")
            fg = color.best_on(c1)
            c1, c2 = color.lighten(c1, 0.12 * lift), color.lighten(c2, 0.12 * lift)
        elif self.kind == "soft":
            c1 = c2 = color.mix(t.get("accent", "#4f8cff"), t.get("bg", "#000000"),
                                0.20 + 0.12 * lift)
            fg = t.get("accent", "#4f8cff")
        elif self.kind == "ghost":
            base = t.get("bg", "#000000")
            c1 = c2 = color.mix(t.get("elevated", base), base, 1.0 - lift)
            fg = color.mix(t.get("fg", "#ffffff"), t.get("sub", "#999999"), lift)
        else:  # plain
            c1 = c2 = color.mix(t.get("elevated", "#222222"), t.get("panel", "#111111"), 1.0 - lift)
            fg = t.get("fg", "#ffffff")
        return (c1, c2), fg

    # -- 绘制
    def _paint(self):
        w = self.winfo_width() if self.winfo_width() > 1 else self._pw
        h = self.winfo_height() if self.winfo_height() > 1 else self._height_px
        (c1, c2), fg = self._palette(self._lift)
        if not self._rows:
            self.delete("all")
            self._rows = paint_rounded_gradient(self, (0, 0, w, h), self._radius, (c1, c2))
            self._text_id = self.create_text(w / 2, h / 2 + 0.5, text=self.text,
                                             font=self._font, fill=fg)
            if self.kind in ("ghost", "plain"):
                self.create_oval(0, 0, 0, 0, outline="")  # 占位，避免空画布
        else:
            tint_rows(self, self._rows, c1, c2)
            if self._text_id:
                self.itemconfigure(self._text_id, fill=fg)
        if self.focus_get() is self:
            self._ring(h, w)

    def _ring(self, h, w):
        self.delete("ring")
        ring = [(2, 2, w - 2, h - 2)]
        for x0, y0, x1, y1 in ring:
            self.create_polygon(_round_points(x0, y0, x1, y1, max(2, self._radius - 1)),
                                smooth=True, splinesteps=18, fill="", outline=self.tokens.get("accent", "#4f8cff"),
                                width=1, tags=("ring",))

    # -- 交互
    def _hover(self, target, pressed=True):
        if not self._enabled:
            return
        self._target = target
        start = self._lift
        if self._tween:
            self._tween.stop()
        delta = self._target - start
        if abs(delta) < 0.01:
            self._lift = self._target
            self._paint()
            return

        def step(p):
            self._lift = start + delta * p
            self._paint()

        self._tween = motion.Tween(self, 120, step, easing="out_quad").start()

    def _on_press(self, _=None):
        if not self._enabled:
            return
        self.focus_set()
        self._sink(1)
        self._hover(0.45)

    def _on_release(self, event=None):
        if not self._enabled:
            return
        self._sink(-1)
        inside = True
        if event is not None:
            inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        self._hover(1.0 if inside else 0.0)
        if inside:
            self._fire()

    def _sink(self, dy):
        """按下时整体下沉 1px（Win11 触感反馈），松开复位。"""
        if self._sunk and dy > 0:
            return
        if not self._sunk and dy < 0:
            return
        try:
            self.move("all", 0, dy)
            self._sunk = dy > 0
        except tk.TclError:
            pass

    def _fire(self):
        if self._enabled and callable(self.command):
            try:
                self.command()
            except Exception:
                pass

    # -- 外部接口
    def set_tokens(self, tokens):
        self.tokens = tokens or {}
        try:
            self.configure(bg=self.tokens.get("bg", "#1e1f22"))
        except tk.TclError:
            pass
        self._rows, self._text_id = [], None
        self._paint()

    def set_text(self, text):
        self.text = text
        self._pw = self._measure()
        self.configure(width=self._pw)
        self._rows, self._text_id = [], None
        self._paint()

    def set_enabled(self, enabled):
        self._enabled = bool(enabled)
        try:
            self.configure(cursor="hand2" if enabled else "")
        except tk.TclError:
            pass
        self._hover(0.0)


def _round_points(x0, y0, x1, y1, r):
    r = max(1, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    return [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
            x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]


# ---------------------------------------------------------------- 方案色卡
class ChipRow(tk.Canvas):
    """一排主题色卡：点击切换方案，当前方案带高亮描边，悬停有轻微抬升。"""

    def __init__(self, master, tokens=None, on_pick=None, current=None,
                 chip=(30, 18), gap=8, bg=None):
        self.tokens = tokens or {}
        self.on_pick = on_pick
        self.current = current
        self.chip, self.gap = chip, gap
        self._keys = list(_scheme_keys())
        height = chip[1] + 10
        width = len(self._keys) * (chip[0] + gap) + gap
        super().__init__(master, height=height, width=width, highlightthickness=0,
                         borderwidth=0, bg=bg or self.tokens.get("bg", "#1e1f22"))
        self._hover_idx = None
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", self._move)
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self._draw()

    def _x(self, idx):
        return self.gap + idx * (self.chip[0] + self.gap)

    def _idx_at(self, x):
        for i in range(len(self._keys)):
            if self._x(i) <= x <= self._x(i) + self.chip[0]:
                return i
        return None

    def _draw(self):
        self.delete("all")
        h = self.chip[1]
        top = 5
        for i, key in enumerate(self._keys):
            s = _scheme_info(key)
            x0 = self._x(i)
            lift = 1 if (self._hover_idx == i) else 0
            c1, c2 = s["accent"], s["accent2"]
            if lift:
                c1, c2 = color.lighten(c1, 0.1), color.lighten(c2, 0.1)
            paint_rounded_gradient(self, (x0, top - lift, x0 + self.chip[0], top + h - lift),
                                   6, (c1, c2))
            if key == self.current:
                self.create_polygon(_round_points(x0 - 2, top - 3, x0 + self.chip[0] + 2, top + h + 1, 8),
                                    smooth=True, splinesteps=16, fill="", outline=s["accent"], width=2)
            elif self._hover_idx == i:
                self.create_polygon(_round_points(x0 - 2, top - 2, x0 + self.chip[0] + 2, top + h, 8),
                                    smooth=True, splinesteps=16, fill="", outline=self.tokens.get("muted", "#888888"))

    def _move(self, event):
        self._set_hover(self._idx_at(event.x))

    def _set_hover(self, idx):
        if idx != self._hover_idx:
            self._hover_idx = idx
            self._draw()
            try:
                self.configure(cursor="hand2" if idx is not None else "")
            except tk.TclError:
                pass

    def _click(self, event):
        idx = self._idx_at(event.x)
        if idx is not None:
            key = self._keys[idx]
            self.current = key
            self._draw()
            if callable(self.on_pick):
                try:
                    self.on_pick(key)
                except Exception:
                    pass

    def set_tokens(self, tokens):
        self.tokens = tokens or {}
        try:
            self.configure(bg=self.tokens.get("bg", "#1e1f22"))
        except tk.TclError:
            pass
        self._draw()

    def set_current(self, key):
        self.current = key
        self._draw()


round_points = _round_points


def _scheme_keys():
    from . import theme
    return theme.scheme_keys()


def _scheme_info(key):
    from . import theme
    return theme.SCHEMES[key]
