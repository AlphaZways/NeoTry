# -*- coding: utf-8 -*-
"""主题系统：多套美化方案 + 自动色度校正 + ttk 深度定制 + 主题过渡动画。

对外契约（保持向后兼容，旧代码 theme.apply(app, "dark", "#4f8cff", ...) 仍可用）：
    SCHEMES          方案表：key -> {label, kind, bg, surface, ...}
    resolve(name)    名称/别名（dark、light、中文名）-> 方案 key
    tokens(scheme)   生成完整颜色令牌（已做对比度校正）
    apply(...)       应用方案并返回令牌
    apply_tokens(...)直接应用一份令牌（过渡动画逐帧调用）
    transition(...)  旧令牌 -> 新令牌 的平滑过渡

令牌中的颜色全部经过 color.fit_contrast 校正：
    正文 fg >= 7:1，次级 sub >= 4.5:1，弱化 muted >= 3.2:1，
    因此换任何方案、任何强调色都不会出现"看不清"的灰字。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import color

DEFAULT = "midnight"
DEFAULT_FONT = "Microsoft YaHei UI"
DEFAULT_SIZE = 10

# 界面缩放：由 App 在拿到窗口 DPI 后设置（96dpi -> 1.0，150% -> 1.5）
SCALE = 1.0


def set_scale(value):
    global SCALE
    try:
        SCALE = max(0.75, min(3.0, float(value)))
    except (TypeError, ValueError):
        SCALE = 1.0
    return SCALE


def px(value):
    """按当前缩放取整像素（用于行高、内边距、图标尺寸）。"""
    return int(round(float(value) * SCALE))


def pair(a, b):
    return (px(a), px(b))

# ------------------------------------------------------------------ 方案表
# surface = 面板/卡片底，surface2 = 悬停/浮起层，field = 输入框底
SCHEMES = {
    "midnight": {
        "label": "深空蓝", "kind": "dark", "hint": "深邃海军蓝，蓝紫渐变",
        "bg": "#0e1220", "surface": "#151b2e", "surface2": "#1e2740",
        "field": "#101627", "border": "#28324d",
        "fg": "#e9edf9", "sub": "#a8b3cc", "muted": "#7c88a6",
        "accent": "#5b8cf7", "accent2": "#9d6bff",
        "ok": "#3ecf8e", "warn": "#f0b429", "err": "#f2637d",
    },
    "graphite": {
        "label": "石墨灰", "kind": "dark", "hint": "中性灰调，青蓝点缀",
        "bg": "#17181b", "surface": "#1e2025", "surface2": "#272a31",
        "field": "#1a1c21", "border": "#33373f",
        "fg": "#eceef2", "sub": "#a9aeb8", "muted": "#7d838f",
        "accent": "#4dd0c4", "accent2": "#6f9dff",
        "ok": "#4cc38a", "warn": "#e8b24a", "err": "#f07178",
    },
    "obsidian": {
        "label": "曜石金", "kind": "dark", "hint": "近黑暖调，香槟金",
        "bg": "#0d0c0b", "surface": "#151310", "surface2": "#211d17",
        "field": "#12100e", "border": "#2e2820",
        "fg": "#f3ece0", "sub": "#b3a794", "muted": "#857a68",
        "accent": "#e2b45c", "accent2": "#d97b3c",
        "ok": "#7bbf6a", "warn": "#e2b45c", "err": "#e0674f",
    },
    "neon": {
        "label": "霓虹夜", "kind": "dark", "hint": "紫夜霓虹，洋红青",
        "bg": "#100c1c", "surface": "#171128", "surface2": "#221838",
        "field": "#130e21", "border": "#332450",
        "fg": "#f0e9ff", "sub": "#b3a3d6", "muted": "#8677a8",
        "accent": "#c25bff", "accent2": "#35d0e0",
        "ok": "#46e0a0", "warn": "#ffcc4d", "err": "#ff5c8a",
    },
    "porcelain": {
        "label": "瓷白", "kind": "light", "hint": "冷调纯白，科技蓝",
        "bg": "#f7f9fc", "surface": "#ffffff", "surface2": "#eef2f8",
        "field": "#ffffff", "border": "#d8dfeb",
        "fg": "#131926", "sub": "#4a5568", "muted": "#6b7689",
        "accent": "#2f6fed", "accent2": "#7b5cff",
        "ok": "#00875a", "warn": "#b25e00", "err": "#d1242f",
    },
    "latte": {
        "label": "拿铁米", "kind": "light", "hint": "暖米底色，陶土橙",
        "bg": "#faf7f2", "surface": "#fffdf9", "surface2": "#f2ece1",
        "field": "#fffdf9", "border": "#e2d8c8",
        "fg": "#241f18", "sub": "#5c5346", "muted": "#7b7163",
        "accent": "#c2703a", "accent2": "#e0a15a",
        "ok": "#3f8f5c", "warn": "#a06a08", "err": "#c0392b",
    },
    "sakura": {
        "label": "樱雾", "kind": "light", "hint": "樱粉薄雾，玫紫渐变",
        "bg": "#fbf7fa", "surface": "#ffffff", "surface2": "#f5ecf3",
        "field": "#ffffff", "border": "#e6d5e1",
        "fg": "#241a22", "sub": "#5d4b57", "muted": "#7d6b78",
        "accent": "#d8578f", "accent2": "#9b6bd8",
        "ok": "#2f8f6a", "warn": "#a86616", "err": "#cf3550",
    },
}

ALIASES = {"dark": "midnight", "light": "porcelain", "深色": "midnight", "浅色": "porcelain",
           "default": DEFAULT, "auto": DEFAULT}
KIND_DEFAULT = {"dark": "midnight", "light": "porcelain"}


def scheme_keys():
    return list(SCHEMES.keys())


def schemes(kind=None):
    """[(key, label, kind), ...]，可按 dark/light 过滤。"""
    return [(k, s["label"], s["kind"]) for k, s in SCHEMES.items() if kind in (None, s["kind"])]


def resolve(name):
    """名称 -> 方案 key，未知名称回退到默认方案。"""
    if name is None:
        return DEFAULT
    key = str(name).strip()
    low = key.lower()
    if low in SCHEMES:
        return low
    if low in ALIASES:
        return ALIASES[low]
    for k, s in SCHEMES.items():
        if s["label"] == key:
            return k
    return DEFAULT


def kind_of(name):
    return SCHEMES[resolve(name)]["kind"]


def label_of(name):
    return SCHEMES[resolve(name)]["label"]


def accent_of(name):
    return SCHEMES[resolve(name)]["accent"]


def _pick_accent(value, key):
    """'auto'/空 -> 方案自带强调色；否则用用户给的颜色。"""
    if not value:
        return SCHEMES[key]["accent"]
    text = str(value).strip()
    if text.lower() in ("auto", "default", "跟随方案", "自动"):
        return SCHEMES[key]["accent"]
    return text if color.is_color(text) else SCHEMES[key]["accent"]


# ------------------------------------------------------------------ 令牌
def tokens(scheme=DEFAULT, accent=None, font_family=DEFAULT_FONT, font_size=DEFAULT_SIZE):
    key = resolve(scheme)
    s = SCHEMES[key]
    bg = s["bg"]
    acc = _pick_accent(accent, key)
    custom = acc.lower() != s["accent"].lower()
    acc2 = color.spin(acc, 34) if custom else s["accent2"]
    acc2 = color.mix(acc2, bg, 0.9)

    t = {
        "scheme": key, "name": key, "label": s["label"], "kind": s["kind"], "hint": s["hint"],
        "bg": bg,
        "panel": s["surface"],
        "elevated": s["surface2"],
        "field": s["field"],
        "border": s["border"],
        "fg": color.fit_contrast(s["fg"], bg, 7.0),
        "sub": color.fit_contrast(s["sub"], bg, 4.5),
        "muted": color.fit_contrast(s["muted"], bg, 3.2),
        "accent": acc,
        "accent2": acc2,
        "accent_soft": color.mix(acc, bg, 0.16),
        "on_accent": color.best_on(acc),
        "ok": color.fit_contrast(s["ok"], bg, 4.5),
        "warn": color.fit_contrast(s["warn"], bg, 4.5),
        "err": color.fit_contrast(s["err"], bg, 4.5),
        "shadow": color.darken(bg, 0.55),
        "font_family": font_family or DEFAULT_FONT,
        "font_size": int(font_size or DEFAULT_SIZE),
    }
    t["hover"] = color.mix(t["elevated"], acc, 0.10)
    t["sel"] = color.mix(acc, bg, 0.30)
    t["sel_fg"] = color.fit_contrast(t["fg"], t["sel"], 4.5)
    t["hero_a"] = color.mix(acc, bg, 0.24)
    t["hero_b"] = bg
    t["hero_fg"] = color.fit_contrast(t["fg"], t["hero_a"], 4.5)
    t["stripe_a"] = acc
    t["stripe_b"] = acc2
    t["card"] = s["surface"]
    t["card2"] = s["surface2"]
    t["icon"] = color.mix(acc, t["fg"], 0.55)
    t["divider"] = color.mix(t["border"], bg, 0.6)
    # 兼容旧代码里可能出现的键
    t["title"] = t["fg"]
    return t


def interp(a, b, p):
    """按进度 p（0=a，1=b）混合两份令牌；非颜色键取 b 的值。

    混合后会把文字色重新校正到中间底色的可读范围，
    避免深色->浅色过渡时出现"灰字压灰底"的瞬间。
    """
    p = max(0.0, min(1.0, float(p)))
    out = dict(b)
    for k, va in a.items():
        vb = b.get(k, va)
        if isinstance(va, str) and isinstance(vb, str) and color.is_color(va) and color.is_color(vb):
            out[k] = color.mix(va, vb, 1.0 - p)
    for key, bg_key, target in (("fg", "bg", 7.0), ("sub", "bg", 4.5), ("muted", "bg", 3.2),
                                ("sel_fg", "sel", 4.5), ("hero_fg", "hero_a", 4.5)):
        if key in out and bg_key in out:
            out[key] = color.fit_contrast(out[key], out[bg_key], target)
    if "accent" in out:
        out["on_accent"] = color.best_on(out["accent"])
    return out


# ------------------------------------------------------------------ 应用
def apply(root, scheme=DEFAULT, accent=None, font_family=DEFAULT_FONT, font_size=DEFAULT_SIZE):
    """应用方案，返回新令牌。"""
    t = tokens(scheme, accent, font_family, font_size)
    apply_tokens(root, t)
    return t


def apply_tokens(root, t):
    """把一份令牌刷到 root 的 ttk 样式与选项库上（过渡动画逐帧调用它）。"""
    try:
        root.configure(bg=t["bg"])
    except tk.TclError:
        pass
    _options(root, t)
    _build(_style(root), t)
    return t


def _style(root):
    st = ttk.Style(root)
    try:
        if st.theme_use() != "clam":
            st.theme_use("clam")
    except tk.TclError:
        pass
    return st


def _options(root, t):
    """tk（非 ttk）控件与下拉列表、菜单的颜色，走选项库统一。"""
    pairs = (
        ("*TCombobox*Listbox.background", t["field"]),
        ("*TCombobox*Listbox.foreground", t["fg"]),
        ("*TCombobox*Listbox.selectBackground", t["sel"]),
        ("*TCombobox*Listbox.selectForeground", t["sel_fg"]),
        ("*Listbox.background", t["field"]),
        ("*Listbox.foreground", t["fg"]),
        ("*Listbox.selectBackground", t["sel"]),
        ("*Listbox.selectForeground", t["sel_fg"]),
        ("*Menu.background", t["panel"]),
        ("*Menu.foreground", t["fg"]),
        ("*Menu.activeBackground", t["sel"]),
        ("*Menu.activeForeground", t["sel_fg"]),
        ("*Menu.selectColor", t["accent"]),
        ("*Text.background", t["bg"]),
        ("*Text.foreground", t["fg"]),
    )
    for pat, val in pairs:
        try:
            root.option_add(pat, val)
        except (tk.TclError, AttributeError):
            pass


def _set(style, name, **kw):
    try:
        style.configure(name, **kw)
    except tk.TclError:
        for k, v in kw.items():
            try:
                style.configure(name, **{k: v})
            except tk.TclError:
                pass


def _map(style, name, **kw):
    try:
        style.map(name, **kw)
    except tk.TclError:
        for k, v in kw.items():
            try:
                style.map(name, **{k: v})
            except tk.TclError:
                pass


def _build(style, t):
    family, size = t["font_family"], int(t["font_size"])
    body = (family, size)
    small = (family, max(7, size - 1))
    acc = t["accent"]

    _set(style, ".", background=t["bg"], foreground=t["fg"], fieldbackground=t["field"],
         bordercolor=t["border"], lightcolor=t["border"], darkcolor=t["border"],
         troughcolor=t["bg"], selectbackground=t["sel"], selectforeground=t["sel_fg"],
         insertcolor=t["fg"], focuscolor=acc, font=body)

    # 容器与文字
    _set(style, "TFrame", background=t["bg"])
    _set(style, "Card.TFrame", background=t["panel"])
    _set(style, "Elevated.TFrame", background=t["elevated"])
    _set(style, "Hero.TFrame", background=t["hero_b"])
    _set(style, "TLabel", background=t["bg"], foreground=t["fg"])
    _set(style, "Card.TLabel", background=t["panel"], foreground=t["fg"])
    _set(style, "Muted.TLabel", background=t["bg"], foreground=t["muted"])
    _set(style, "Sub.TLabel", background=t["bg"], foreground=t["sub"])
    _set(style, "Accent.TLabel", background=t["bg"], foreground=acc)
    _set(style, "H1.TLabel", background=t["bg"], foreground=t["fg"],
         font=(family, size + 8, "bold"))
    _set(style, "H2.TLabel", background=t["bg"], foreground=t["fg"],
         font=(family, size + 3, "bold"))
    _set(style, "H3.TLabel", background=t["bg"], foreground=t["sub"], font=(family, size, "bold"))
    _set(style, "TSeparator", background=t["border"])

    # 按钮：默认 / 主操作 / 幽灵 / 工具条 / 危险
    _set(style, "TButton", width=0, background=t["panel"], foreground=t["fg"],
         bordercolor=t["border"], lightcolor=t["panel"], darkcolor=t["panel"],
         focuscolor=acc, relief="flat", borderwidth=0, padding=pair(12, 6), anchor="center")
    _map(style, "TButton",
         background=[("disabled", t["panel"]), ("pressed", t["accent_soft"]), ("active", t["hover"])],
         foreground=[("disabled", t["muted"]), ("active", t["fg"])],
         bordercolor=[("active", acc)],
         lightcolor=[("active", t["hover"])], darkcolor=[("active", t["hover"])])

    _set(style, "Accent.TButton", width=0, background=acc, foreground=t["on_accent"], bordercolor=acc,
         lightcolor=acc, darkcolor=acc, padding=pair(14, 6), font=(family, size, "bold"))
    _map(style, "Accent.TButton",
         background=[("disabled", t["border"]), ("pressed", color.darken(acc, 0.18)),
                     ("active", color.lighten(acc, 0.14))],
         foreground=[("disabled", t["muted"])],
         bordercolor=[("active", color.lighten(acc, 0.2))],
         lightcolor=[("active", color.lighten(acc, 0.1))],
         darkcolor=[("active", color.lighten(acc, 0.1))])

    _set(style, "Soft.TButton", width=0, background=t["accent_soft"], foreground=acc,
         bordercolor=t["accent_soft"], lightcolor=t["accent_soft"], darkcolor=t["accent_soft"],
         padding=pair(12, 6))
    _map(style, "Soft.TButton",
         background=[("active", color.mix(acc, t["bg"], 0.26)), ("pressed", t["sel"])],
         foreground=[("active", acc)])

    _set(style, "Ghost.TButton", width=0, background=t["bg"], foreground=t["sub"], bordercolor=t["bg"],
         lightcolor=t["bg"], darkcolor=t["bg"], padding=pair(10, 6))
    _map(style, "Ghost.TButton",
         background=[("active", t["hover"])], foreground=[("active", t["fg"])],
         bordercolor=[("active", t["border"])])

    _set(style, "Tool.TButton", width=0, background=t["panel"], foreground=t["sub"], padding=pair(8, 4),
         font=small, borderwidth=0, relief="flat", bordercolor=t["border"])
    _map(style, "Tool.TButton",
         background=[("active", t["hover"]), ("pressed", t["accent_soft"])],
         foreground=[("active", t["fg"])], bordercolor=[("active", t["accent_soft"])])

    _set(style, "Danger.TButton", width=0, background=t["err"], foreground=color.best_on(t["err"]),
         bordercolor=t["err"], lightcolor=t["err"], darkcolor=t["err"])
    _map(style, "Danger.TButton",
         background=[("active", color.lighten(t["err"], 0.12))])

    # 输入控件
    _set(style, "TEntry", fieldbackground=t["field"], foreground=t["fg"], background=t["field"],
         bordercolor=t["border"], lightcolor=t["border"], darkcolor=t["border"],
         insertcolor=t["fg"], padding=pair(9, 5), relief="flat", borderwidth=1)
    _map(style, "TEntry",
         bordercolor=[("focus", acc)], lightcolor=[("focus", acc)], darkcolor=[("focus", acc)],
         fieldbackground=[("disabled", t["panel"]), ("readonly", t["field"])],
         foreground=[("disabled", t["muted"])])

    _set(style, "TCombobox", fieldbackground=t["field"], background=t["field"],
         foreground=t["fg"], bordercolor=t["border"], lightcolor=t["border"],
         darkcolor=t["border"], arrowcolor=t["sub"], arrowsize=px(14), padding=pair(9, 5),
         relief="flat", borderwidth=1)
    _map(style, "TCombobox",
         fieldbackground=[("readonly", t["field"]), ("disabled", t["panel"])],
         foreground=[("readonly", t["fg"]), ("disabled", t["muted"])],
         background=[("active", t["hover"]), ("pressed", t["elevated"])],
         bordercolor=[("focus", acc)],
         selectbackground=[("readonly", t["field"])],
         selectforeground=[("readonly", t["fg"])],
         arrowcolor=[("active", acc)])

    _set(style, "TSpinbox", fieldbackground=t["field"], background=t["field"], foreground=t["fg"],
         bordercolor=t["border"], lightcolor=t["border"], darkcolor=t["border"],
         arrowcolor=t["sub"], arrowsize=px(13), padding=pair(9, 5), relief="flat")
    _map(style, "TSpinbox", bordercolor=[("focus", acc)], arrowcolor=[("active", acc)],
         fieldbackground=[("disabled", t["panel"])])

    # 表格
    _set(style, "Treeview", background=t["bg"], fieldbackground=t["bg"], foreground=t["fg"],
         bordercolor=t["border"], lightcolor=t["bg"], darkcolor=t["bg"],
         borderwidth=0, relief="flat", rowheight=px(30), font=body)
    _map(style, "Treeview", background=[("selected", t["sel"])],
         foreground=[("selected", t["sel_fg"])])
    _set(style, "Treeview.Heading", background=t["panel"], foreground=t["sub"],
         relief="flat", borderwidth=0, padding=pair(10, 7), font=(family, max(7, size - 1), "bold"))
    _map(style, "Treeview.Heading",
         background=[("active", t["hover"]), ("pressed", t["elevated"])],
         foreground=[("active", t["fg"])])

    # 滚动条：细轨道 + 强调色拖动块
    for orient in ("Vertical", "Horizontal"):
        _set(style, f"{orient}.TScrollbar", background=t["border"], troughcolor=t["bg"],
             bordercolor=t["bg"], lightcolor=t["border"], darkcolor=t["border"],
             arrowcolor=t["sub"], arrowsize=px(13), gripcount=0, width=px(12))
        _map(style, f"{orient}.TScrollbar",
             background=[("active", t["muted"]), ("pressed", acc)],
             arrowcolor=[("active", acc)])

    # 选项卡
    _set(style, "TNotebook", background=t["bg"], borderwidth=0, tabmargins=(0, px(6), 0, 0))
    _set(style, "TNotebook.Tab", background=t["bg"], foreground=t["muted"],
         padding=pair(18, 8), borderwidth=0, font=body)
    _map(style, "TNotebook.Tab",
         background=[("selected", t["panel"]), ("active", t["hover"])],
         foreground=[("selected", t["fg"]), ("active", t["fg"])])

    # 分组框 / 进度条 / 勾选
    _set(style, "TLabelframe", background=t["bg"], bordercolor=t["border"], relief="flat",
         borderwidth=1, padding=pair(12, 10), lightcolor=t["border"], darkcolor=t["border"])
    _set(style, "TLabelframe.Label", background=t["bg"], foreground=t["sub"],
         font=(family, size, "bold"))
    _set(style, "TProgressbar", background=acc, troughcolor=t["elevated"],
         bordercolor=t["bg"], lightcolor=acc, darkcolor=acc, thickness=px(6))
    for name in ("TCheckbutton", "TRadiobutton"):
        _set(style, name, background=t["bg"], foreground=t["fg"],
             indicatorbackground=t["field"], indicatorforeground=t["fg"],
             indicatormargin=(0, px(1), px(6), px(1)), upperbordercolor=t["border"],
             lowerbordercolor=t["border"], focuscolor=t["accent"], padding=pair(2, 4))
        _map(style, name, background=[("active", t["bg"])], foreground=[("active", t["fg"])],
             indicatorbackground=[("selected", acc), ("active", t["accent_soft"])],
             indicatorforeground=[("selected", t["on_accent"])],
             upperbordercolor=[("selected", acc)], lowerbordercolor=[("selected", acc)])
    # 顶部菜单按钮与紧凑主按钮
    _set(style, "Menu.TButton", width=0, background=t["bg"], foreground=t["sub"], bordercolor=t["bg"],
         lightcolor=t["bg"], darkcolor=t["bg"], padding=pair(7, 4),
         font=(family, max(7, size - 1)), relief="flat", borderwidth=0)
    _map(style, "Menu.TButton",
         background=[("active", t["panel"]), ("pressed", t["elevated"])],
         foreground=[("active", t["fg"])])
    _set(style, "CompactAccent.TButton", width=0, background=acc, foreground=t["on_accent"],
         bordercolor=acc, lightcolor=acc, darkcolor=acc, padding=pair(11, 4),
         font=(family, size, "bold"))
    _map(style, "CompactAccent.TButton",
         background=[("pressed", color.darken(acc, 0.18)), ("active", color.lighten(acc, 0.14))],
         bordercolor=[("active", color.lighten(acc, 0.2))])

    _set(style, "TMenubutton", background=t["panel"], foreground=t["fg"], borderwidth=0,
         padding=pair(10, 5), relief="flat")

    # 左侧工具条：窄按钮 + 分组标题
    _set(style, "RailHead.TLabel", background=t["panel"], foreground=t["muted"],
         font=(family, max(7, size - 2), "bold"))
    _set(style, "Rail.TButton", width=0, background=t["panel"], foreground=t["sub"],
         bordercolor=t["panel"], lightcolor=t["panel"], darkcolor=t["panel"], padding=pair(2, 5),
         font=(family, max(7, size - 1)), relief="flat", borderwidth=0, anchor="center")
    _map(style, "Rail.TButton",
         background=[("active", t["elevated"]), ("pressed", t["accent_soft"])],
         foreground=[("active", t["fg"])],
         bordercolor=[("active", t["border"])])
    _set(style, "TPanedwindow", background=t["bg"])
    _set(style, "Sash", background=t["border"], sashthickness=px(3))
    _set(style, "TScale", background=t["bg"], troughcolor=t["elevated"], bordercolor=t["border"])


# ------------------------------------------------------------------ 过渡动画
def transition(root, old, new, ms=260, easing="in_out_cubic", on_frame=None, on_done=None):
    """旧令牌 -> 新令牌 的平滑过渡（逐帧刷新 ttk 样式）。

    返回 motion.Tween；调用方负责保存引用以便中断。
    """
    from . import motion

    def step(p):
        cur = interp(old, new, p)
        apply_tokens(root, cur)
        if on_frame:
            try:
                on_frame(cur)
            except Exception:
                pass

    return motion.Tween(root, ms, step, done=on_done, easing=easing).start()


def audit():
    """自检：返回 {scheme: {key: 对比度}}，用于测试与调色校验。"""
    out = {}
    for key in SCHEMES:
        t = tokens(key)
        out[key] = {
            "fg/bg": round(color.contrast(t["fg"], t["bg"]), 2),
            "sub/bg": round(color.contrast(t["sub"], t["bg"]), 2),
            "muted/bg": round(color.contrast(t["muted"], t["bg"]), 2),
            "on_accent/accent": round(color.contrast(t["on_accent"], t["accent"]), 2),
            "sel_fg/sel": round(color.contrast(t["sel_fg"], t["sel"]), 2),
        }
    return out
