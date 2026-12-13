# -*- coding: utf-8 -*-
"""安装包 QA：静默安装、校验、启动截图、卸载清理。"""
import ctypes
import json
import re
import shutil
import subprocess
import time
import winreg
from ctypes import wintypes
from pathlib import Path

from PIL import Image, ImageGrab

ROOT = Path(".").resolve()
SETUP = ROOT / "dist" / "NeoTry-setup-1.9.1.exe"
TARGET = ROOT / ".cache" / "qa_install"
OUT = ROOT / "-neotryplus-tests"
SHOT = OUT / "截图"
LOG = OUT / "日志"
SHOT.mkdir(parents=True, exist_ok=True)
LOG.mkdir(parents=True, exist_ok=True)
results = []


def check(name, ok, detail=""):
    results.append({"name": name, "ok": bool(ok), "detail": str(detail)[:160]})
    print(("PASS " if ok else "FAIL ") + name, detail)


class _BMIH(ctypes.Structure):
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_long),
                ("biHeight", ctypes.c_long), ("biPlanes", ctypes.c_uint16),
                ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                ("biSizeImage", ctypes.c_uint32), ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", ctypes.c_uint32),
                ("biClrImportant", ctypes.c_uint32)]


def capture_hwnd(hwnd, path):
    """PrintWindow 截图，不受窗口遮挡影响。"""
    try:
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        user32.GetWindowDC.restype = ctypes.c_void_p
        gdi32.CreateCompatibleDC.restype = ctypes.c_void_p
        gdi32.CreateCompatibleBitmap.restype = ctypes.c_void_p
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w, h = rect.right - rect.left, rect.bottom - rect.top
        if w < 50 or h < 50:
            return False
        hdc = user32.GetWindowDC(hwnd)
        mem = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        gdi32.SelectObject(mem, bmp)
        user32.PrintWindow(hwnd, mem, 2)
        bmi = _BMIH()
        bmi.biSize = ctypes.sizeof(_BMIH)
        bmi.biWidth = w
        bmi.biHeight = -h
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        buf = ctypes.create_string_buffer(w * h * 4)
        gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bmi), 0)
        img = Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)
        img.save(path)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(hwnd, hdc)
        return True
    except Exception:
        return False


shutil.rmtree(TARGET, ignore_errors=True)
t0 = time.time()
proc = subprocess.run([str(SETUP), "/S", "/D=" + str(TARGET), "/NOLAUNCH"],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
elapsed = int(time.time() - t0)
check("静默安装退出码", proc.returncode == 0, "exit=%d %ds" % (proc.returncode, elapsed))
check("安装文件", (TARGET / "NeoTry.exe").exists() and (TARGET / "libs" / "mods.py").exists())
check("安装模组", len(list((TARGET / "mods").glob("*/mod.json"))) == 6,
      len(list((TARGET / "mods").glob("*/mod.json"))))
log = TARGET / "install.log"
check("安装日志", log.exists() and "成功" in log.read_text(encoding="utf-8", errors="replace"))
version = ""
try:
    import json as _json
    version = _json.loads((TARGET / "iconfig.con").read_text(encoding="utf-8"))["version"]
except Exception:
    pass
check("安装版本", version == "1.9.1.0", version)

user32 = ctypes.windll.user32


def find_window():
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        cls = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, cls, 128)
        if re.match(r"^NeoTry\s+\d", buf.value) or "TkTopLevel" in cls.value:
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            if r.right - r.left > 300:
                found.append((buf.value, cls.value, (r.left, r.top, r.right, r.bottom), hwnd))
        return True

    user32.EnumWindows(cb, 0)
    return found


app = subprocess.Popen([str(TARGET / "NeoTry.exe")], cwd=str(TARGET),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
wins = []
for _ in range(30):
    time.sleep(1)
    wins = find_window()
    if wins:
        break
check("安装版窗口", bool(wins), wins[0][0] if wins else "未找到窗口")
if wins:
    title, cls, rect, hwnd = wins[0]
    check("安装版标题", title.startswith("NeoTry"), title)
    if not capture_hwnd(hwnd, SHOT / "安装包-主界面.png"):
        try:
            user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)
            time.sleep(0.8)
            ImageGrab.grab(rect).save(SHOT / "安装包-主界面.png")
            user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002)
        except Exception:
            pass
    print("shot installer", title)
app.terminate()
time.sleep(1)
subprocess.run(["taskkill", "/IM", "pythonw.exe", "/F"], stdout=subprocess.DEVNULL,
               stderr=subprocess.DEVNULL)
try:
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER,
                     r"Software\Microsoft\Windows\CurrentVersion\Uninstall\NeoTry")
except Exception:
    pass
for lnk in (Path.home() / "Desktop" / "NeoTry.lnk",
            Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" /
            "Start Menu" / "Programs" / "NeoTry.lnk"):
    try:
        lnk.unlink()
    except OSError:
        pass
time.sleep(1)
shutil.rmtree(TARGET, ignore_errors=True)
check("安装测试清理", not TARGET.exists())

(OUT / "安装包-结果.json").write_text(json.dumps(results, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
fail = sum(1 for r in results if not r["ok"])
(LOG / "安装包-摘要.txt").write_text(
    "安装包 QA：%d 项，通过 %d，失败 %d，耗时 %ds\n" %
    (len(results), len(results) - fail, fail, elapsed), encoding="utf-8")
print("DONE fail", fail, "elapsed", elapsed)
