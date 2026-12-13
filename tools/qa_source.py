# -*- coding: utf-8 -*-
"""源码版全功能 QA：截图 + 断言 + 日志，输出到 -neotryplus-tests。"""
import json
import shutil
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path

sys.path.insert(0, ".")
from PIL import Image, ImageGrab

from libs import config as C, extras, ui, winopen
from libs.extradialogs import ModManagerDialog, ResourceDialog
from libs.guidedialog import GuideDialog

ROOT = Path(".").resolve()
OUT = ROOT / "-neotryplus-tests"
SHOT = OUT / "截图"
LOG = OUT / "日志"
for d in (SHOT, LOG):
    d.mkdir(parents=True, exist_ok=True)

results = []


def check(name, ok, detail=""):
    results.append({"name": name, "ok": bool(ok), "detail": str(detail)[:160]})
    print(("PASS " if ok else "FAIL ") + name, detail)


demo = ROOT / ".cache" / "qa_demo"
demo.mkdir(parents=True, exist_ok=True)
(demo / "vc_redist.x64.exe").write_bytes(b"MZ" + b"\0" * 2048)
(demo / "manual.pdf").write_bytes(b"%PDF-1.4 demo")
(demo / "readme.md").write_text("# demo", encoding="utf-8")

cfg = C.Config(ROOT / ".cache" / "qa.con")
cfg.load()
cfg.set("ui.scheme", "midnight")
cfg.set("ui.animations", True)
app = ui.App(cfg)
app.geometry("1400x900+30+30")
app.update()


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def grab(win, name):
    pump(0.4)
    x, y = win.winfo_rootx(), win.winfo_rooty()
    ImageGrab.grab((x, y, x + win.winfo_width(), y + win.winfo_height())).save(SHOT / name)
    print("shot", name)


pump(1.2)
check("模组加载", len(getattr(app, "mods", [])) == 6, str(len(getattr(app, "mods", []))))
check("侧栏模组条目", "模组" in app.tree.item(app.tree.get_children()[0], "text"))
app.cd(demo)
pump(0.8)
grab(app, "源码-主界面.png")

app.on_select([demo / "vc_redist.x64.exe"])
try:
    app.right_nb.select(1)
except Exception:
    pass
app.info.show(demo / "vc_redist.x64.exe")
end = time.time() + 10
while time.time() < end:
    pump(0.2)
    if app.info.data and app.info.data.get("status") in ("ok", "cached", "offline", "offline-cache", "local"):
        break
pump(0.5)
official = ((app.info.data or {}).get("official") or {}).get("url", "")
check("情报面板官网", bool(official), official)
grab(app, "源码-情报面板.png")

# 教程
gdlg = GuideDialog(app)
gdlg.geometry("860x660+120+60")
gdlg.name_var.set("Steam")
gdlg.kind_var.set("软件")
gdlg.generate()
end = time.time() + 18
while time.time() < end and not gdlg.markdown:
    app.update()
    time.sleep(0.02)
check("教程生成", len(gdlg.markdown) > 200, len(gdlg.markdown))
grab(gdlg, "源码-教程窗口.png")
gdlg.destroy()
pump(0.3)

# 资源库
rd = ResourceDialog(app, query="原神", category="游戏")
end = time.time() + 15
while time.time() < end:
    pump(0.2)
    if rd.tv.get_children():
        break
count = len(rd.tv.get_children())
check("资源库结果", count >= 10, count)
grab(rd, "源码-资源库.png")
rd.destroy()
pump(0.3)

# 模组管理
md = ModManagerDialog(app)
pump(0.6)
rows = len(md.rows)
check("模组管理列表", rows >= 6, rows)
md.tv.selection_set(md.tv.get_children()[0])
grab(md, "源码-模组管理.png")
# 介绍
md.show_intro()
pump(0.5)
tops = [w for w in md.winfo_children() if w.winfo_class() == "Toplevel"]
check("模组介绍窗口", bool(tops), len(tops))
if tops:
    grab(tops[-1], "源码-模组介绍.png")
    tops[-1].destroy()
md.destroy()
pump(0.3)

# 运行库体检
from libs import dialogs
rt = dialogs.RuntimeDialog(app, app.tokens, app.queue)
pump(0.4)
rt.vars["exe"].set(str(demo / "vc_redist.x64.exe"))
rt.submit()
end = time.time() + 8
while time.time() < end and not rt._log.get("1.0", "end").strip():
    pump(0.2)
check("运行库体检输出", bool(rt._log.get("1.0", "end").strip()),
      rt._log.get("1.0", "end").strip()[:40])
grab(rt._win, "源码-运行库体检.png")
rt._win.destroy()
pump(0.3)

# 设置
app.settings()
pump(1.0)
tops = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"]
if tops:
    grab(tops[-1], "源码-设置.png")
    tops[-1].destroy()
pump(0.2)

# 功能断言
base = Path(tempfile.mkdtemp(prefix="qa_"))
try:
    src = base / "box"
    src.mkdir()
    (src / "a.txt").write_text("hi", encoding="utf-8")
    out = extras.vault_pack(src, "pw")
    check("保险箱生成", out.exists() and out.read_bytes()[:4] == b"NEO1")
    dest = base / "out"
    extras.vault_unpack(out, "pw", dest)
    check("保险箱还原", (dest / "box" / "a.txt").read_text(encoding="utf-8") == "hi")
    bad = base / "p.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("x.txt", "x")
    try:
        extras.crack_zip(bad)
        raised = False
    except ValueError:
        raised = True
    check("无密码识别", raised)
finally:
    shutil.rmtree(base, ignore_errors=True)
check("外链校验", winopen.is_http("https://www.bilibili.com/") and
      not winopen.is_http("file:///x"))

(LOG / "源码-app.log").write_text(app.log.dump(), encoding="utf-8")
(OUT / "源码-结果.json").write_text(json.dumps(results, ensure_ascii=False, indent=1),
                                     encoding="utf-8")
fail = sum(1 for r in results if not r["ok"])
(LOG / "源码-摘要.txt").write_text(
    "源码版 QA：%d 项，通过 %d，失败 %d\n" % (len(results), len(results) - fail, fail),
    encoding="utf-8")
app.destroy()
print("DONE fail", fail)
