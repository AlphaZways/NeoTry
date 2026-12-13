#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NeoTry 主入口：默认启动图形界面（全部功能均在 GUI 内），CLI 仅作兜底/自动化。
  python main.py                     启动 GUI
  python main.py --hash 文件 [算法]   命令行算哈希
  python main.py --don a.don         命令行跑 .don
  python main.py --pack 1.2.0.0      打更新包（开发）
  python main.py --apply-update      更新包安装器调用
"""
import argparse, sys, time, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from libs import config as C, runtime as RT, hasher, donscript, updater  # noqa: E402

def bootstrap():
    C.Paths.ensure()
    cfg = C.Config(C.Paths.config).load()
    if cfg.get("runtime.auto_fill", True):
        RT.ensure_python_modules(auto_install=False)
    return cfg

def main():
    ap = argparse.ArgumentParser(prog="neotry")
    ap.add_argument("--hash", nargs="+", metavar="PATH")
    ap.add_argument("--don", metavar="SCRIPT")
    ap.add_argument("--pack", metavar="VERSION")
    ap.add_argument("--released", default=time.strftime("%y/%m/%d"))
    ap.add_argument("--apply-update", action="store_true")
    ap.add_argument("--after-update", metavar="VER")
    ap.add_argument("--no-update", action="store_true")
    ap.add_argument("--scheme", metavar="NAME", help="启动时使用指定美化方案（见 --list-schemes）")
    ap.add_argument("--no-anim", action="store_true", help="关闭窗口动画")
    ap.add_argument("--list-schemes", action="store_true", help="列出全部美化方案")
    args = ap.parse_args()
    cfg = bootstrap()

    if args.list_schemes:
        from libs import theme
        for key, label, kind in theme.schemes():
            print(f"{key:10s} {label}\t{'深色' if kind == 'dark' else '浅色'}\t{theme.SCHEMES[key]['hint']}")
        return 0
    if args.scheme:
        from libs import theme
        key = theme.resolve(args.scheme)
        cfg.set("ui.scheme", key)
        cfg.set("ui.theme", theme.kind_of(key))
    if args.no_anim:
        cfg.set("ui.animations", False)

    if args.hash:
        algos = args.hash[1:] or ["md5", "sha256"]
        for f in args.hash:
            for a in algos:
                print(f"{f}\t{a}\t{hasher.hash_file(f, a)}")
        return 0
    if args.don:
        rep = donscript.DonEngine(cfg).run_file(Path(args.don))
        print("\n".join(rep["log"])); return 0 if rep["fail"] == 0 else 1
    if args.pack:
        print("更新包:", updater.pack(args.pack, args.released, ROOT / "dist")); return 0
    if args.apply_update:
        return updater.apply_local(cfg)
    if args.after_update:
        updater.finalize(cfg, args.after_update); print("升级完成:", args.after_update); return 0

    try:
        from libs import dpi
        dpi.enable_awareness()          # 必须在创建 Tk 窗口之前
    except Exception:
        pass
    try:
        from libs import winfx
        winfx.set_taskbar_identity()    # 任务栏按 NeoTry 图标分组
    except Exception:
        pass

    try:
        import tkinter as tk
        from libs import ui
        app = ui.App(cfg)
        if not args.no_update and cfg.get("update.enabled", True):
            app.after(500, lambda: app.auto_check_update())
        app.mainloop()
    except Exception:
        traceback.print_exc()
        try:
            import tkinter.messagebox as mb; mb.showerror("NeoTry 启动失败", traceback.format_exc())
        except Exception:
            pass
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())