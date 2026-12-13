# -*- coding: utf-8 -*-
"""生成文件类型图标：assets/icons/<category>_<size>.png

风格与 NeoTry 主图标一致：圆角方块 + 双色渐变 + 白色几何字形。
所有图标从 256px 母版缩放，保证 16px 下依然清晰。
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "icons"
S = 256
SIZES = [16, 20, 24, 32, 40, 48, 64, 128]

PALETTE = {
    "folder":  ("#f6c15a", "#e08a2e"),
    "drive":   ("#9aa4b2", "#5b6472"),
    "text":    ("#8fb3ff", "#4f74c9"),
    "code":    ("#3ad0c0", "#0e9aa0"),
    "config":  ("#a9b4c8", "#6d7a90"),
    "image":   ("#f78fb3", "#b061e0"),
    "archive": ("#ffb066", "#d2691e"),
    "exe":     ("#ff8a7a", "#d93636"),
    "binary":  ("#8b93ff", "#4a4fd0"),
    "audio":   ("#b28dff", "#7a4fd0"),
    "video":   ("#66d9ff", "#1f8fd6"),
    "pdf":     ("#ff8f8f", "#c62828"),
    "doc":     ("#7fb0ff", "#2b6cd4"),
    "sheet":   ("#6fd68a", "#1f8f4e"),
    "slide":   ("#ffc46b", "#d97a1e"),
    "font":    ("#b8c0cc", "#6b7280"),
    "script":  ("#7de0a8", "#1c9a63"),
    "link":    ("#78c8ff", "#2a7fd4"),
    "unknown": ("#a9b1bd", "#6b7280"),
    "disk":    ("#a9c4d8", "#5b7f99"),
}

FONT_CANDIDATES = [
    "C:/Windows/Fonts/seguisb.ttf",   # Segoe UI Semibold
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def font(size):
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def tile(c1, c2, radius=int(S * 0.22)):
    top, bottom = rgb(c1), rgb(c2)
    img = Image.new("RGB", (S, S))
    d = ImageDraw.Draw(img)
    for y in range(S):
        t = y / (S - 1)
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.line([(0, y), (S, y)], fill=col)
    img = img.convert("RGBA")
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=radius, fill=255)
    img.putalpha(mask)
    # 顶部柔光
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([-S * 0.3, -S * 0.7, S * 0.9, S * 0.3], fill=(255, 255, 255, 38))
    img = Image.alpha_composite(img, Image.composite(glow, Image.new("RGBA", (S, S), (0, 0, 0, 0)), mask))
    return img


def text_glyph(d, text, size_ratio=0.40, dy=0.0):
    f = font(int(S * size_ratio))
    d.text((S / 2, S / 2 + S * dy), text, font=f, fill=(255, 255, 255, 245), anchor="mm")


def page(d, fold=True):
    x0, y0, x1, y1 = S * 0.29, S * 0.20, S * 0.71, S * 0.80
    d.rounded_rectangle([x0, y0, x1, y1], radius=S * 0.05, fill=(255, 255, 255, 240))
    if fold:
        f = S * 0.14
        d.polygon([(x1 - f, y0), (x1, y0 + f), (x1 - f, y0 + f)], fill=(255, 255, 255, 150))


def lines(d, n=3, color=(120, 120, 140, 210)):
    for i in range(n):
        y = S * (0.42 + i * 0.11)
        w = S * (0.28 if i == n - 1 else 0.34)
        d.rounded_rectangle([S * 0.36, y, S * 0.36 + w, y + S * 0.035],
                            radius=S * 0.02, fill=color)


def glyph(cat, d):
    w = (255, 255, 255, 240)
    if cat == "folder":
        d.rounded_rectangle([S * 0.24, S * 0.34, S * 0.76, S * 0.74], radius=S * 0.06, fill=w)
        d.rounded_rectangle([S * 0.24, S * 0.28, S * 0.46, S * 0.40], radius=S * 0.04, fill=w)
        d.rounded_rectangle([S * 0.30, S * 0.46, S * 0.70, S * 0.49], radius=S * 0.02,
                            fill=(230, 170, 60, 120))
    elif cat == "drive":
        d.rounded_rectangle([S * 0.24, S * 0.36, S * 0.76, S * 0.66], radius=S * 0.08, fill=w)
        d.ellipse([S * 0.62, S * 0.47, S * 0.70, S * 0.55], fill=(90, 100, 115, 255))
        d.rounded_rectangle([S * 0.28, S * 0.44, S * 0.52, S * 0.47], radius=S * 0.015,
                            fill=(120, 128, 140, 200))
    elif cat == "text":
        page(d)
        lines(d, 3)
    elif cat == "code":
        text_glyph(d, "</>", 0.34)
    elif cat == "config":
        text_glyph(d, "{ }", 0.34)
    elif cat == "image":
        d.rounded_rectangle([S * 0.24, S * 0.28, S * 0.76, S * 0.72], radius=S * 0.07,
                            outline=w, width=int(S * 0.045))
        d.ellipse([S * 0.34, S * 0.36, S * 0.44, S * 0.46], fill=w)
        d.polygon([(S * 0.30, S * 0.66), (S * 0.46, S * 0.48), (S * 0.60, S * 0.66)], fill=w)
        d.polygon([(S * 0.50, S * 0.66), (S * 0.62, S * 0.52), (S * 0.72, S * 0.66)], fill=w)
    elif cat == "archive":
        d.rounded_rectangle([S * 0.26, S * 0.30, S * 0.74, S * 0.72], radius=S * 0.06,
                            outline=w, width=int(S * 0.045))
        for i in range(4):
            y = S * (0.36 + i * 0.09)
            d.rectangle([S * 0.47, y, S * 0.53, y + S * 0.045], fill=w)
    elif cat == "exe":
        text_glyph(d, "EXE", 0.30)
    elif cat == "binary":
        text_glyph(d, "DLL", 0.30)
    elif cat == "audio":
        d.ellipse([S * 0.30, S * 0.56, S * 0.48, S * 0.70], fill=w)
        d.rectangle([S * 0.45, S * 0.30, S * 0.50, S * 0.64], fill=w)
        d.polygon([(S * 0.50, S * 0.30), (S * 0.66, S * 0.36), (S * 0.66, S * 0.44),
                   (S * 0.50, S * 0.38)], fill=w)
    elif cat == "video":
        d.rounded_rectangle([S * 0.24, S * 0.32, S * 0.76, S * 0.68], radius=S * 0.07,
                            outline=w, width=int(S * 0.045))
        d.polygon([(S * 0.44, S * 0.40), (S * 0.64, S * 0.50), (S * 0.44, S * 0.60)], fill=w)
    elif cat in ("pdf", "doc"):
        page(d)
        lines(d, 3, color=(120, 120, 140, 200))
    elif cat == "sheet":
        page(d)
        for i in range(3):
            y = S * (0.40 + i * 0.10)
            d.line([(S * 0.34, y), (S * 0.66, y)], fill=(40, 120, 70, 200), width=int(S * 0.022))
        for i in range(2):
            x = S * (0.44 + i * 0.11)
            d.line([(x, S * 0.38), (x, S * 0.66)], fill=(40, 120, 70, 200), width=int(S * 0.018))
    elif cat == "slide":
        d.rounded_rectangle([S * 0.24, S * 0.30, S * 0.76, S * 0.66], radius=S * 0.05, fill=w)
        d.rounded_rectangle([S * 0.30, S * 0.44, S * 0.38, S * 0.58], radius=S * 0.015,
                            fill=(210, 120, 30, 200))
        d.rounded_rectangle([S * 0.42, S * 0.38, S * 0.50, S * 0.58], radius=S * 0.015,
                            fill=(210, 120, 30, 160))
        d.rounded_rectangle([S * 0.54, S * 0.48, S * 0.62, S * 0.58], radius=S * 0.015,
                            fill=(210, 120, 30, 200))
    elif cat == "font":
        text_glyph(d, "A", 0.46)
    elif cat == "script":
        text_glyph(d, ">_", 0.30)
    elif cat == "link":
        d.rounded_rectangle([S * 0.28, S * 0.42, S * 0.58, S * 0.58], radius=S * 0.08,
                            outline=w, width=int(S * 0.05))
        d.rounded_rectangle([S * 0.42, S * 0.42, S * 0.72, S * 0.58], radius=S * 0.08,
                            outline=w, width=int(S * 0.05))
    elif cat == "disk":
        d.ellipse([S * 0.24, S * 0.24, S * 0.76, S * 0.76], fill=w)
        d.ellipse([S * 0.42, S * 0.42, S * 0.58, S * 0.58], fill=(90, 120, 145, 255))
        d.arc([S * 0.30, S * 0.30, S * 0.70, S * 0.70], 200, 340,
              fill=(255, 255, 255, 160), width=int(S * 0.02))
    else:
        text_glyph(d, "?", 0.42)


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    count = 0
    for cat, (c1, c2) in PALETTE.items():
        img = tile(c1, c2)
        glyph(cat, ImageDraw.Draw(img))
        for size in SIZES:
            out = OUT / f"{cat}_{size}.png"
            img.resize((size, size), Image.LANCZOS).save(out)
            count += 1
    print(f"wrote {count} icons to {OUT}")
    return count


if __name__ == "__main__":
    build()
