# -*- coding: utf-8 -*-
"""打开文件：目录本地跳转(不唤起资源管理器) / 系统关联自动匹配 / 手动指定 / 系统对话框

约定：open_file() 只负责"打开文件"。目录一律不在此处用 os.startfile 唤起 explorer，
而是返回 False，由上层 UI 捕获后在程序内部 cd 跳转。需要外部显示时用 reveal_in_explorer()。
"""
import os, re, subprocess, sys
from pathlib import Path

APP = "NeoTry"


def _reg_read(key, sub):
    try:
        import winreg
        with winreg.OpenKey(key, sub) as h:
            return winreg.QueryValue(h, None)
    except Exception:
        return None


def associations():
    """从注册表收集 扩展名 -> 程序名/命令（非 Windows 返回空）"""
    exts = {}
    if os.name != "nt":
        return exts
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "") as h:
            for i in range(2048):
                try:
                    name = winreg.EnumKey(h, i)
                except OSError:
                    break
                if not name.startswith("."):
                    continue
                prog = _reg_read(winreg.HKEY_CLASSES_ROOT, name)
                cmd = _reg_read(winreg.HKEY_CLASSES_ROOT, f"{prog}\\shell\\open\\command") if prog else None
                exts[name.lower()] = {"prog": prog or "", "cmd": cmd or ""}
    except Exception:
        pass
    return exts


def apps_for(ext: str):
    """返回 [(显示名, 可执行文件/命令)]，来源：关联 + App Paths + 常见程序"""
    ext = ext.lower()
    out, seen = [], set()
    a = associations().get(ext, {})
    if a.get("cmd"):
        m = re.match(r'"?([^"\s]+)"?', a["cmd"])
        if m and m.group(1).lower() not in seen:
            out.append((a.get("prog") or Path(m.group(1)).stem, m.group(1)))
            seen.add(m.group(1).lower())
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths") as h:
                for i in range(256):
                    try:
                        exe = winreg.EnumKey(h, i)
                    except OSError:
                        break
                    p = _reg_read(h, exe)
                    if p and p.lower() not in seen:
                        out.append((Path(exe).stem, p))
                        seen.add(p.lower())
        except Exception:
            pass
    for name, exe in (("记事本", "notepad.exe"), ("写字板", "wordpad.exe"), ("画图", "mspaint.exe"),
                      ("浏览器", "msedge.exe"), ("VS Code", "code.exe")):
        if exe not in seen:
            out.append((name, exe))
            seen.add(exe)
    return out


def is_dir(path) -> bool:
    """供 UI 判断是否应本地跳转"""
    try:
        return Path(path).is_dir()
    except OSError:
        return False


def open_file(path, app=None, mode="default", cfg=None) -> bool:
    """打开"文件"。目录一律返回 False，交给上层内部跳转，绝不唤起资源管理器。
    mode: default(按关联/手动) | app(指定程序)
    """
    path = Path(path)
    try:
        if path.is_dir():
            return False
    except OSError:
        pass
    if cfg is not None and mode == "default":
        manual = cfg.get(f"openwith.{path.suffix.lower()}", "")
        if manual:
            app = manual
    if app:
        try:
            subprocess.Popen([app, str(path)])
            return True
        except Exception as e:
            print("指定程序打开失败，回退系统关联:", e)
    if os.name == "nt":
        try:
            os.startfile(str(path))
            return True
        except Exception as e:
            print("startfile 失败:", e)
            return False
    else:
        for opener_ in ("xdg-open", "open"):
            try:
                subprocess.Popen([opener_, str(path)])
                return True
            except Exception:
                pass
    return False


def open_with_dialog(parent, path, cfg=None):
    """手动选择打开方式（内置列表 + 浏览 + 系统对话框兜底）"""
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    path = Path(path)
    if path.is_dir():
        messagebox.showinfo("打开方式", "目录请在程序内双击跳转，无需选择打开方式。", parent=parent)
        return None
    win = tk.Toplevel(parent)
    win.title(f"打开方式 - {path.name}")
    win.geometry("440x380")
    win.transient(parent)
    ttk.Label(win, text=f"为 {path.suffix or '此文件'} 选择程序：").pack(pady=8)
    lb = tk.Listbox(win, height=12)
    lb.pack(fill="both", expand=True, padx=10)
    apps = apps_for(path.suffix)
    for i, (n, e) in enumerate(apps):
        lb.insert(i, f"{n}    {e}")
    var = tk.BooleanVar(value=True)
    ttk.Checkbutton(win, text="记住此选择（写入 iconfig.con）", variable=var).pack(pady=6)

    def ok(_=None):
        if not lb.curselection():
            return
        s = lb.get(lb.curselection()[0])
        exe = s.split("    ", 1)[1]
        if var.get() and cfg is not None:
            cfg.set(f"openwith.{path.suffix.lower()}", exe)
            cfg.save()
        open_file(path, exe, mode="app")
        win.destroy()

    def browse():
        exe = filedialog.askopenfilename(parent=win, title="选择程序",
                                        filetypes=[("程序", "*.exe"), ("所有", "*.*")])
        if exe:
            if var.get() and cfg is not None:
                cfg.set(f"openwith.{path.suffix.lower()}", exe)
                cfg.save()
            open_file(path, exe, mode="app")
            win.destroy()

    f = ttk.Frame(win)
    f.pack(pady=8)
    ttk.Button(f, text="打开", command=ok).pack(side="left", padx=4)
    ttk.Button(f, text="浏览…", command=browse).pack(side="left", padx=4)
    ttk.Button(f, text="系统打开方式…", command=lambda: (
        subprocess.call(["rundll32.exe", "shell32.dll,SHOpenWithDialog", str(path)])
        if os.name == "nt" else None)).pack(side="left", padx=4)
    win.bind("<Return>", ok)
    return win


def reveal_in_explorer(path):
    """仅用于右键"在资源管理器显示"——这是刻意唤起外部 explorer；正常打开文件/目录不走这里"""
    if os.name != "nt":
        subprocess.Popen(["xdg-open", str(Path(path).parent)])
        return
    subprocess.Popen(["explorer", "/select,", str(Path(path))])
