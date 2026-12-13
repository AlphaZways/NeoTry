# -*- coding: utf-8 -*-
"""美化方案画廊：卡片式预览全部配色方案，点击即应用（带过渡动画）。

每张卡片用「该方案自己的颜色」绘制，所以预览就是最终效果；
卡片底部一排小圆点展示强调色 / 第二强调色 / 浮起层 / 正文色。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import color, gradient, motion, theme

CARD_W, CARD_H = 254, 176
COLS = 3

# 一键切换的强调色预设（auto = 跟随方案）
ACCENT_PRESETS = ("auto", "#5b8cf7", "#9d6bff", "#4dd0c4", "#e2b45c",
                  "#d8578f", "#2f6fed", "#ff7a45", "#3ecf8e")


class SchemeCard(tk.Canvas):
    """单张方案卡片：圆角卡片 + 渐变头图 + 名称/类型/提示 + 调色板圆点。"""

    def __init__(self, master, key, tokens, current=False, on_pick=None):
        self.key = key
        self.current = current
        self.on_pick = on_pick
        self.tokens = tokens or {}
        self._hover = False
        super().__init__(master, width=CARD_W, height=CARD_H, highlightthickness=0,
                         borderwidth=0, bg=self.tokens.get("bg", "#1e1f22"), cursor="hand2")
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", lambda e: self._pick())
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    # -- 交互
    def _set_hover(self, on):
        if on != self._hover:
            self._hover = on
            self._draw()

    def _pick(self):
        if callable(self.on_pick):
            try:
                self.on_pick(self.key)
            except Exception:
                pass

    def set_current(self, current):
        if current != self.current:
            self.current = current
            self._draw()

    def set_tokens(self, tokens):
        self.tokens = tokens or {}
        try:
            self.configure(bg=self.tokens.get("bg", "#1e1f22"))
        except tk.TclError:
            pass
        self._draw()

    # -- 绘制
    def _draw(self):
        self.delete("all")
        s = theme.SCHEMES[self.key]
        t = self.tokens
        fam = t.get("font_family", "Microsoft YaHei UI")
        size = int(t.get("font_size", 10))
        w, h = CARD_W, CARD_H
        r = 16
        fill = color.lighten(s["surface"], 0.03) if self._hover else s["surface"]
        border = s["accent"] if (self.current or self._hover) else s["border"]
        width = 2 if (self.current or self._hover) else 1
        self.create_polygon(gradient.round_points(1, 1, w - 1, h - 1, r), smooth=True,
                            splinesteps=22, fill=fill, outline=border, width=width)
        # 渐变头图
        gradient.paint_rounded_gradient(self, (14, 14, w - 14, 84), 10,
                                        (s["accent"], s["accent2"]))
        # 文字
        self.create_text(16, 96, text=s["label"], anchor="nw", fill=s["fg"],
                         font=(fam, size + 3, "bold"))
        kind = "深色" if s["kind"] == "dark" else "浅色"
        self.create_text(16, 124, text=f"{kind} · {s['hint']}", anchor="nw", fill=s["sub"],
                         font=(fam, max(7, size - 1)))
        # 调色板圆点
        dots = (s["accent"], s["accent2"], s["surface2"], s["fg"])
        for i, c in enumerate(dots):
            x = 17 + i * 22
            self.create_oval(x, 148, x + 14, 162, fill=c, outline=s["border"])
        # 当前标记
        if self.current:
            bx0, by0 = w - 70, 96
            self.create_polygon(gradient.round_points(bx0, by0, w - 16, by0 + 22, 11),
                                smooth=True, splinesteps=16, fill=s["accent"], outline="")
            self.create_text((bx0 + w - 16) / 2, by0 + 11, text="当前", fill=color.best_on(s["accent"]),
                             font=(fam, max(7, size - 1), "bold"))
        elif self._hover:
            self.create_text(w - 20, 107, text="点击应用", anchor="e", fill=color.mix(s["accent"], s["surface"], 0.75),
                             font=(fam, max(7, size - 1), "bold"))


class SchemeGallery(tk.Toplevel):
    """方案选择窗口：标题渐变区 + 卡片网格 + 强调色预设 + 完成。"""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.tokens = app.tokens
        self.title("美化方案")
        self.transient(app)
        try:
            self.configure(bg=self.tokens["bg"])
        except tk.TclError:
            pass
        self.geometry(f"{theme.px(900)}x{theme.px(720)}")
        self.minsize(theme.px(780), theme.px(600))

        self.header = gradient.GradientCanvas(self, colors=(self.tokens["hero_a"], self.tokens["hero_b"]),
                                              height=78)
        self.header.pack(fill="x")
        self.header.bind("<Configure>", lambda e: self._draw_header())

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=16, pady=(14, 6))
        self.cards = {}
        for i, key in enumerate(theme.scheme_keys()):
            card = SchemeCard(body, key, self.tokens, current=(key == app.scheme), on_pick=self.pick)
            card.grid(row=i // COLS, column=i % COLS, padx=7, pady=7, sticky="n")
            self.cards[key] = card
        for c in range(COLS):
            body.columnconfigure(c, weight=1)

        foot = ttk.Frame(self)
        foot.pack(fill="x", padx=16, pady=(4, 14))
        ttk.Label(foot, text="强调色", style="Muted.TLabel").pack(side="left", padx=(0, 8))
        self.chips = []
        for value in ACCENT_PRESETS:
            self.chips.append(self._accent_chip(foot, value))
        self.done_btn = gradient.PillButton(foot, "完成", command=self.close,
                                            tokens=self.tokens, kind="accent", height=28)
        self.done_btn.pack(side="right")

        self.bind("<Escape>", lambda e: self.close())
        self.animations = getattr(app, "animations", True)
        try:
            from . import fluent
            fluent.window_open(self, fluent.NORMAL, fluent.SLIDE)
        except Exception:
            pass
        self.bind("<Destroy>", lambda e: motion.stop_all(self))

    # -- 强调色小方块
    def _accent_chip(self, parent, value):
        t = self.tokens
        current = str(self.app.cfg.get("ui.accent") or "auto").lower() == str(value).lower()
        c = tk.Canvas(parent, width=24, height=24, highlightthickness=0, borderwidth=0,
                      bg=t["bg"], cursor="hand2")
        c.pack(side="left", padx=3)

        def draw(hover=False):
            c.delete("all")
            if value == "auto":
                c1, c2 = t["accent"], t["accent2"]
            else:
                c1, c2 = value, color.spin(value, 30)
            if hover:
                c1, c2 = color.lighten(c1, 0.12), color.lighten(c2, 0.12)
            gradient.paint_rounded_gradient(c, (2, 2, 22, 22), 7, (c1, c2))
            if current:
                c.create_polygon(gradient.round_points(1, 1, 23, 23, 8), smooth=True,
                                 splinesteps=14, fill="", outline=t["fg"], width=2)

        def pick(_=None):
            self.app.apply_accent(value)
            self.refresh()

        c.bind("<Enter>", lambda e: draw(True))
        c.bind("<Leave>", lambda e: draw(False))
        c.bind("<Button-1>", pick)
        draw()
        c._redraw = draw
        return c

    # -- 应用
    def pick(self, key):
        self.app.apply_scheme(key)
        self.tokens = self.app.tokens
        self.refresh()
        # 过渡动画结束后再刷一次，让画廊底色与主窗口同步
        try:
            self.after(360, self.refresh)
        except tk.TclError:
            pass

    def refresh(self):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self.tokens = self.app.tokens
        try:
            self.configure(bg=self.tokens["bg"])
        except tk.TclError:
            pass
        for c in self.chips:
            try:
                c._redraw()
            except Exception:
                pass
        for key, card in self.cards.items():
            card.set_tokens(self.tokens)
            card.set_current(key == self.app.scheme)
        try:
            self.done_btn.set_tokens(self.tokens)
        except Exception:
            pass
        try:
            self.header.set_colors(self.tokens["hero_a"], self.tokens["hero_b"])
        except Exception:
            pass
        self._draw_header()

    def _draw_header(self):
        c = self.header
        t = self.app.tokens
        try:
            w, h = c.winfo_width(), c.winfo_height()
        except tk.TclError:
            return
        if w <= 1:
            w, h = 900, 78
        c.delete("ui")
        fam = t["font_family"]
        size = int(t["font_size"])
        dim = color.fit_contrast(t["muted"], t["hero_a"], 3.2)
        c.create_text(22, h / 2 - 10, text="美化方案", anchor="w", fill=t["hero_fg"],
                      font=(fam, size + 8, "bold"), tags="ui")
        c.create_text(24, h / 2 + 16, text="点击卡片立即应用 · 换主题时颜色逐帧过渡，不是硬切",
                      anchor="w", fill=dim, font=(fam, max(7, size - 1)), tags="ui")
        gradient.paint_rounded_gradient(c, (0, h - 3, w, h), 0, (t["stripe_a"], t["stripe_b"]),
                                        tags=("ui",), orient="horizontal")
        c.tag_lower("grad")

    def close(self):
        try:
            from . import fluent
            if getattr(self.app, "animations", True):
                fluent.window_close(self, fluent.QUICK, destroy=True)
                return
        except Exception:
            pass
        self.destroy()
