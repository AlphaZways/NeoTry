# -*- coding: utf-8 -*-
"""截图工具：启动主窗口（或某个对话框）并抓图，用于肉眼验收美化效果。

用法：
    python tools/ui_shot.py                                  # 默认深空蓝主窗口
    python tools/ui_shot.py sakura .cache/a.png              # 指定方案 + 输出
    python tools/ui_shot.py midnight .cache/g.png --gallery  # 方案画廊
    python tools/ui_shot.py midnight .cache/s.png --dialog settings
    python tools/ui_shot.py midnight .cache/p.png --dialog palette
"""
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import ImageGrab  # noqa: E402

from libs import config as C, theme  # noqa: E402
from libs import ui  # noqa: E402


def grab_window(win, path, with_frame=False):
    win.update_idletasks()
    x, y = win.winfo_rootx(), win.winfo_rooty()
    w, h = win.winfo_width(), win.winfo_height()
    shot = ImageGrab.grab()
    scale = shot.size[0] / float(win.winfo_screenwidth())
    pad_top = 36 if with_frame else 0
    pad = 8 if with_frame else 0
    box = (int((x - pad) * scale), int((y - pad_top) * scale),
           int((x + w + pad) * scale), int((y + h + pad) * scale))
    shot.crop(box).save(path)
    print(f"saved {path}  box={box}  scale={scale:.2f}")


def _arg(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


def main():
    scheme = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else "midnight"
    positional = [a for a in sys.argv[1:] if not a.startswith("-")]
    out = Path(positional[1]) if len(positional) > 1 else ROOT / ".cache" / "shot.png"
    want_gallery = "--gallery" in sys.argv
    dialog = _arg("--dialog")

    cfg_path = ROOT / ".cache" / "shot_iconfig.con"
    cfg_path.unlink(missing_ok=True)
    cfg = C.Config(cfg_path)
    cfg.load()
    cfg.set("ui.scheme", theme.resolve(scheme))
    cfg.set("ui.theme", theme.kind_of(scheme))
    cfg.set("ui.animations", False)
    cfg.set("ui.accent", "auto")

    app = ui.App(cfg)
    s = getattr(app, "ui_scale", 1.0) or 1.0
    app.geometry(f"{int(1280 * s)}x{int(820 * s)}+40+40")
    app.attributes("-topmost", True)
    app.update()

    state = {"target": None}

    def find_toplevel():
        for w in app.winfo_children():
            if isinstance(w, tk.Toplevel) and w is not app:
                return w
        return None

    def capture_target():
        target = state["target"] or app
        try:
            if "--bottom" in sys.argv and hasattr(target, "canvas"):
                target.canvas.yview_moveto(1.0)
                target.update_idletasks()
            if target is not app:
                target.lift()
                target.attributes("-topmost", True)
            app.after(350, lambda: _finish(target))
        except tk.TclError:
            _finish(app)

    def _finish(target):
        try:
            grab_window(target, out, with_frame="--frame" in sys.argv)
        except Exception as e:
            print("capture failed:", e)
        app.destroy()

    def open_dialog():
        try:
            if want_gallery:
                app.gallery()
            elif dialog == "tutorial":
                app.tutorial(_arg("--section"))
            elif dialog:
                getattr(app, dialog)()
            app.after(700, lambda: (state.update(target=find_toplevel()), capture_target()))
        except Exception as e:
            print("open failed:", e)
            app.destroy()

    app.after(800, open_dialog if (want_gallery or dialog) else capture_target)
    app.mainloop()
    cfg_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
