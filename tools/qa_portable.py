# -*- coding: utf-8 -*-
"""便携版 QA：启动、窗口截图、版本、模组检查。"""
import ctypes
import json
import re
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

from PIL import ImageGrab

ROOT = Path(".").resolve()
BUNDLE = ROOT / "dist" / "NeoTry-portable"
OUT = ROOT / "-neotryplus-tests"
SHOT = OUT / "截图"
LOG = OUT / "日志"
SHOT.mkdir(parents=True, exist_ok=True)
LOG.mkdir(parents=True, exist_ok=True)
results = []


def check(name, ok, detail=""):
    results.append({"name": name, "ok": bool(ok), "detail": str(detail)[:160]})
    print(("PASS " if ok else "FAIL ") + name, detail)


def find_app_window():
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        title = buf.value
        cls = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, cls, 128)
        if re.match(r"^NeoTry\s+\d", title) or "TkTopLevel" in cls.value:
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            if r.right - r.left > 300:
                found.append((title, cls.value, (r.left, r.top, r.right, r.bottom)))
        return True

    user32.EnumWindows(cb, 0)
    return found


exe = BUNDLE / "NeoTry.exe"
check("便携版启动器存在", exe.exists())
prov = subprocess.run([str(BUNDLE / "runtime" / "python.exe"), "-c",
                       "import sys; sys.path.insert(0,'.');"
                       "from libs import mods;"
                       "print(len(mods.discover(include_disabled=True)))"],
                      cwd=str(BUNDLE), capture_output=True, text=True)
check("便携版模组加载", prov.returncode == 0 and prov.stdout.strip() == "6",
      prov.stdout.strip() or prov.stderr[-80:])
check("知识库文件", (BUNDLE / "assets" / "kb" / "catalog.json.gz").exists())

proc = subprocess.Popen([str(exe)], cwd=str(BUNDLE),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
wins = []
for _ in range(30):
    time.sleep(1)
    wins = find_app_window()
    if wins:
        break
check("便携版窗口", bool(wins), wins[0][0] if wins else "20s 内未找到 Tk 窗口")
if wins:
    title, cls, rect = wins[0]
    check("便携版标题", title.startswith("NeoTry"), title)
    ImageGrab.grab(rect).save(SHOT / "便携版-主界面.png")
    print("shot portable", title, cls)
proc.terminate()
time.sleep(1)

(OUT / "便携版-结果.json").write_text(json.dumps(results, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
fail = sum(1 for r in results if not r["ok"])
(LOG / "便携版-摘要.txt").write_text(
    "便携版 QA：%d 项，通过 %d，失败 %d\n" % (len(results), len(results) - fail, fail),
    encoding="utf-8")
print("DONE fail", fail)
