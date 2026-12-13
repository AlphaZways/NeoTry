# -*- coding: utf-8 -*-
"""生成 NeoTry 图标：圆角渐变方块 + 几何 "N" + 右下角 "+" 徽标。

输出：
    neo.icon        多尺寸 ICO（Windows 窗口/任务栏图标）
    helps/icon.png  512px PNG（README / 捐赠页使用）
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
S = 1024
TOP = (91, 140, 247)      # #5b8cf7 强调色
BOTTOM = (157, 107, 255)  # #9d6bff 第二强调色


def gradient(size, top, bottom):
    img = Image.new("RGB", (size, size))
    d = ImageDraw.Draw(img)
    for y in range(size):
        t = y / max(1, size - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.line([(0, y), (size, y)], fill=c)
    return img


def rounded_mask(size, radius):
    mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return mask


def build():
    img = gradient(S, TOP, BOTTOM).convert("RGBA")
    mask = rounded_mask(S, int(S * 0.23))
    img.putalpha(mask)

    # 顶部柔光
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-S * 0.35, -S * 0.75, S * 0.95, S * 0.35], fill=(255, 255, 255, 46))
    glow = glow.filter(ImageFilter.GaussianBlur(S * 0.06))
    img = Image.alpha_composite(img, Image.composite(glow, Image.new("RGBA", (S, S), (0, 0, 0, 0)), mask))

    d = ImageDraw.Draw(img)
    white = (255, 255, 255, 255)

    # 几何 "N"：左竖 + 右竖 + 斜杠
    x0, x1 = int(S * 0.175), int(S * 0.265)
    y0, y1 = int(S * 0.275), int(S * 0.755)
    w = int(S * 0.045)
    d.rounded_rectangle([x0, y0, x1, y1], radius=w, fill=white)
    rx0, rx1 = int(S * 0.475), int(S * 0.565)
    d.rounded_rectangle([rx0, y0, rx1, y1], radius=w, fill=white)
    d.polygon([(x1 - int(S * 0.02), y0), (x1 + int(S * 0.035), y0),
               (rx1, y1), (rx1 - int(S * 0.075), y1)], fill=white)

    # "+" 徽标：白色圆 + 渐变加号（放在右下角，避开 N 的右竖）
    cx, cy, r = int(S * 0.745), int(S * 0.745), int(S * 0.145)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=white)
    bar = int(r * 0.30)
    r2 = int(r * 0.60)
    d.rounded_rectangle([cx - bar // 2, cy - r2, cx + bar // 2, cy + r2], radius=bar // 2, fill=BOTTOM + (255,))
    d.rounded_rectangle([cx - r2, cy - bar // 2, cx + r2, cy + bar // 2], radius=bar // 2, fill=BOTTOM + (255,))

    return img


def main():
    img = build()
    big = img.resize((512, 512), Image.LANCZOS)
    (ROOT / "helps").mkdir(exist_ok=True)
    big.save(ROOT / "helps" / "icon.png")

    ico = img.resize((256, 256), Image.LANCZOS)
    sizes = [(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48),
             (64, 64), (128, 128), (256, 256)]
    ico.save(ROOT / "neo.icon", format="ICO", sizes=sizes)
    print("wrote", ROOT / "neo.icon", (ROOT / "neo.icon").stat().st_size, "bytes")
    print("wrote", ROOT / "helps" / "icon.png", (ROOT / "helps" / "icon.png").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
