# -*- coding: utf-8 -*-
"""颜色工具：解析 / 混合 / 明暗与饱和度调整 / 渐变取色 / WCAG 对比度校正。

纯 Python（仅用标准库 colorsys），不导入 tkinter，
因此可在无图形环境（编译检查、单元测试）中安全导入。

设计要点：
  * 所有函数接收并返回 "#rrggbb" 字符串，内部按 sRGB 通道做整数运算；
  * mix(a, b, t) 中 t 表示 a 的权重（t=0 -> b，t=1 -> a）；
  * fit_contrast() 会在不改色相的前提下把颜色推向可读的一侧，
    这是"自动色度优化"的核心：任何主题都不会出现看不清的正文。
"""
from __future__ import annotations

import colorsys

WHITE = "#ffffff"
BLACK = "#000000"

# 只收录常用的无 # 写法，其余请用 #rrggbb
NAMED = {
    "white": "#ffffff", "black": "#000000", "red": "#ff0000", "green": "#008000",
    "blue": "#0000ff", "gray": "#808080", "grey": "#808080", "silver": "#c0c0c0",
    "orange": "#ffa500", "purple": "#800080", "yellow": "#ffff00", "cyan": "#00ffff",
    "magenta": "#ff00ff", "transparent": None,
}


# ---------------------------------------------------------------- 解析 / 输出
def parse(color):
    """把颜色写法转成 (r, g, b)，无法解析时返回 None。"""
    if color is None:
        return None
    if isinstance(color, (tuple, list)) and len(color) >= 3:
        try:
            return tuple(max(0, min(255, int(v))) for v in color[:3])
        except (TypeError, ValueError):
            return None
    if not isinstance(color, str):
        return None
    s = color.strip().lower()
    if s in NAMED:
        s = NAMED[s]
        if s is None:
            return None
    if s.startswith("rgb"):
        body = s[s.find("(") + 1:s.rfind(")")]
        parts = [p.strip() for p in body.replace("/", ",").split(",") if p.strip()]
        try:
            vals = []
            for p in parts[:3]:
                vals.append(int(round(float(p[:-1]) * 2.55)) if p.endswith("%") else int(float(p)))
            if len(vals) == 3:
                return tuple(max(0, min(255, v)) for v in vals)
        except ValueError:
            return None
    s = s.lstrip("#")
    if len(s) in (3, 4):
        s = "".join(ch * 2 for ch in s[:3])
    elif len(s) in (6, 8):
        s = s[:6]
    else:
        return None
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def is_color(value):
    return isinstance(value, str) and parse(value) is not None


def hexc(rgb):
    """(r, g, b) -> '#rrggbb'"""
    r, g, b = (max(0, min(255, int(round(v)))) for v in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def clamp_rgb(rgb):
    return tuple(max(0, min(255, int(round(v)))) for v in rgb)


# ---------------------------------------------------------------- 混合 / 调整
def mix(a, b, t=0.5):
    """线性混合：t 为 a 的权重（0 -> 全 b，1 -> 全 a）。任一颜色非法时退回 b。"""
    ca, cb = parse(a), parse(b)
    if ca is None:
        return b if cb is not None else a
    if cb is None:
        return a
    t = max(0.0, min(1.0, float(t)))
    return hexc(tuple(ca[i] * t + cb[i] * (1.0 - t) for i in range(3)))


def lighten(color, amount):
    """向白色靠拢 amount（0~1）。"""
    return mix(WHITE, color, max(0.0, min(1.0, amount)))


def darken(color, amount):
    """向黑色靠拢 amount（0~1）。"""
    return mix(BLACK, color, max(0.0, min(1.0, amount)))


def alpha_over(fg, bg, alpha):
    """模拟半透明叠加（Canvas 无 alpha 时用它伪造玻璃感）。"""
    return mix(fg, bg, max(0.0, min(1.0, alpha)))


def saturate(color, amount):
    """amount>0 提高饱和度，<0 降低；亮度保持不变。"""
    c = parse(color)
    if c is None:
        return color
    h, l, s = colorsys.rgb_to_hls(*(v / 255.0 for v in c))
    s = max(0.0, min(1.0, s * (1.0 + amount)))
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return hexc((r * 255, g * 255, b * 255))


def spin(color, degrees):
    """旋转色相（用于生成和谐的渐变第二色）。"""
    c = parse(color)
    if c is None:
        return color
    h, l, s = colorsys.rgb_to_hls(*(v / 255.0 for v in c))
    h = (h + degrees / 360.0) % 1.0
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return hexc((r * 255, g * 255, b * 255))


def desaturate(color, amount):
    return saturate(color, -abs(amount))


# ---------------------------------------------------------------- 亮度 / 对比度
def luma(color):
    """WCAG 相对亮度，0（黑）~1（白）。"""
    c = parse(color)
    if c is None:
        return 0.0
    chans = []
    for v in c:
        s = v / 255.0
        chans.append(s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * chans[0] + 0.7152 * chans[1] + 0.0722 * chans[2]


def contrast(a, b):
    """WCAG 对比度（1~21）。"""
    la, lb = luma(a), luma(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def is_dark(color):
    return luma(color) < 0.42


def best_on(bg, light=WHITE, dark="#0b0d12"):
    """在给定底色上挑一个更清晰的前景色。"""
    return light if contrast(light, bg) >= contrast(dark, bg) else dark


def fit_contrast(fg, bg, target=4.5):
    """把 fg 朝更清晰的一侧推移，直到与 bg 的对比度达到 target。

    只沿"白/黑"方向插值，保持原始色相不变，避免出现灰脏色。
    """
    if contrast(fg, bg) >= target:
        return fg
    ref = WHITE if luma(bg) < 0.45 else BLACK
    for i in range(1, 21):
        cand = mix(ref, fg, i / 20.0)
        if contrast(cand, bg) >= target:
            return cand
    return ref


# ---------------------------------------------------------------- 渐变
def ramp(c1, c2, steps):
    """返回 steps 个从 c1 过渡到 c2 的颜色（含两端）。"""
    steps = max(2, int(steps))
    return [mix(c1, c2, 1.0 - i / (steps - 1.0)) for i in range(steps)]


def ramp3(c1, c2, c3, steps):
    """三段式渐变（用于更耐看的"深-亮-深"横向条）。"""
    steps = max(3, int(steps))
    half = steps // 2
    return ramp(c1, c2, half) + ramp(c2, c3, steps - half)


def gradient(c1, c2, n):
    return ramp(c1, c2, n)


# ---------------------------------------------------------------- 其它
def luminance_text_ok(color, bg, size="body"):
    """粗判某颜色文字在 bg 上是否可读（body 需 4.5，large 需 3.0）。"""
    target = 3.0 if size == "large" else 4.5
    return contrast(color, bg) >= target


def blend_scheme(colors, bg, strength=0.2):
    """把一组颜色压到统一底色上，做出同色系统一感。"""
    return [mix(c, bg, strength) for c in colors]
