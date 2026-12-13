# -*- coding: utf-8 -*-
"""可靠地打开外部链接（pythonw / 便携版 / 无默认关联环境）。

优先直接启动注册表里的默认浏览器 exe（可见窗口），再依次尝试
ShellExecuteW、os.startfile、rundll32、cmd start、webbrowser。
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import webbrowser

LAST_METHOD = ""


def is_http(url):
    return str(url or "").strip().lower().startswith(("http://", "https://"))


def _default_browser_exe():
    if os.name != "nt":
        return ""
    try:
        import winreg
        with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice") as k:
            prog = winreg.QueryValueEx(k, "ProgId")[0]
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, prog + r"\shell\open\command") as k:
            cmd = winreg.QueryValueEx(k, "")[0]
        exe = cmd.split('"')[1] if '"' in cmd else cmd.split()[0]
        return exe if exe and os.path.exists(exe) else ""
    except Exception:
        return ""


def _popen(args):
    try:
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        return True
    except Exception:
        return False


def _shell_execute(url):
    if os.name != "nt":
        return False
    try:
        r = ctypes.windll.shell32.ShellExecuteW(None, "open", url, None, None, 1)
        return int(r) > 32
    except Exception:
        return False


def open_url(url):
    """返回 (ok, error)。ok=True 表示已把打开请求交给系统/浏览器。"""
    global LAST_METHOD
    url = str(url or "").strip().strip('"')
    if not is_http(url):
        return False, "不是有效的 http/https 链接"
    errors = []
    exe = _default_browser_exe()
    if exe:
        # 最可靠：直接启动浏览器进程（部分系统 ShellExecute 会静默无窗口）
        if _popen([exe, url]):
            LAST_METHOD = "browser:" + os.path.basename(exe)
            return True, ""
        errors.append("默认浏览器启动失败")
    if os.name == "nt":
        if _shell_execute(url):
            LAST_METHOD = "ShellExecute"
            return True, ""
        errors.append("ShellExecute 失败")
        try:
            os.startfile(url)  # type: ignore[attr-defined]
            LAST_METHOD = "startfile"
            return True, ""
        except Exception as exc:  # noqa: BLE001
            errors.append("startfile: %s" % exc)
        if _popen(["rundll32.exe", "url.dll,FileProtocolHandler", url]):
            LAST_METHOD = "rundll32"
            return True, ""
        if _popen(["cmd", "/c", "start", "", url]):
            LAST_METHOD = "cmd start"
            return True, ""
    try:
        if webbrowser.open(url, new=2):
            LAST_METHOD = "webbrowser"
            return True, ""
        errors.append("webbrowser 未找到可用浏览器")
    except Exception as exc:  # noqa: BLE001
        errors.append("webbrowser: %s" % exc)
    return False, "；".join(errors) or "系统没有可用的浏览器"
