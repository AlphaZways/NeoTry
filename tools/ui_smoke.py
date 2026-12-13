# -*- coding: utf-8 -*-
"""UI 冒烟测试：无需人工看界面，验证美化层（配色/渐变/动画/主窗口）不崩。

用法：python tools/ui_smoke.py
退出码 0 = 全部通过；非 0 = 有失败项（会打印失败原因）。
"""
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from libs import color, theme, gradient, motion, fluent  # noqa: E402
from libs import tutorial_content as TC  # noqa: E402

_ok, _fail = 0, 0


def check(name, cond, extra=""):
    global _ok, _fail
    if cond:
        _ok += 1
        print(f"  [PASS] {name}")
    else:
        _fail += 1
        print(f"  [FAIL] {name}  {extra}")


# ---------------------------------------------------------------- 纯计算
def test_colors():
    print("[1] 颜色运算")
    check("hex 解析", color.parse("#1e2a3b") == (30, 42, 59))
    check("短写解析", color.parse("#abc") == (170, 187, 204))
    check("混合中点", color.mix("#000000", "#ffffff", 0.5) == "#808080")
    check("黑白对比度≈21", abs(color.contrast("#ffffff", "#000000") - 21) < 0.05)
    fixed = color.fit_contrast("#777777", "#101010", 4.5)
    check("fit_contrast 达 AA", color.contrast(fixed, "#101010") >= 4.5, fixed)
    check("渐变端点", color.ramp("#000000", "#ffffff", 3) == ["#000000", "#808080", "#ffffff"])
    check("色相旋转不崩", color.is_color(color.spin("#5b8cf7", 30)))


def test_tokens():
    print("[2] 方案令牌与可读性")
    for key in theme.scheme_keys():
        t = theme.tokens(key)
        fg = color.contrast(t["fg"], t["bg"])
        sub = color.contrast(t["sub"], t["bg"])
        sel = color.contrast(t["sel_fg"], t["sel"])
        check(f"{key}: 正文对比度 {fg:.1f} >= 7", fg >= 7.0)
        check(f"{key}: 次级对比度 {sub:.1f} >= 4.5", sub >= 4.5)
        check(f"{key}: 选中可读 {sel:.1f} >= 4.5", sel >= 4.5)
    check("别名 dark -> midnight", theme.resolve("dark") == "midnight")
    check("中文名解析", theme.resolve("樱雾") == "sakura")
    check("未知名称回退", theme.resolve("不存在") == theme.DEFAULT)
    a, b = theme.tokens("midnight"), theme.tokens("porcelain")
    mid = theme.interp(a, b, 0.5)
    check("过渡中间色", mid["bg"] not in (a["bg"], b["bg"]), mid["bg"])
    check("自定义强调色生效", theme.tokens("midnight", "#ff7a45")["accent"] == "#ff7a45")


# ---------------------------------------------------------------- GUI
def pump(root, seconds=1.0, until=None):
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        if until and until():
            return True
        time.sleep(0.008)
    return bool(until and until())


def test_widgets():
    print("[3] 渐变 / 胶囊按钮 / 色卡 / 表格 / 日志")
    import tkinter as tk
    from tkinter import ttk
    from libs.widgets import Table, LogPanel

    root = tk.Tk()
    # 放到屏幕外，保证控件真的被 map（渐变画布需要真实尺寸），又不会闪到用户
    root.geometry("760x560+-3000+-3000")
    root.update()
    rows = [{"path": f"c:/tmp/{i}.txt", "name": f"{i}.txt", "size": "1",
             "type": ".txt", "mtime": "2026-12-12 10:00"} for i in range(6)]
    try:
        for key in theme.scheme_keys():
            t = theme.apply(root, key)
            frame = ttk.Frame(root)
            frame.pack()
            try:
                g = gradient.GradientCanvas(frame, colors=(t["hero_a"], t["hero_b"]), height=86)
                g.pack(fill="x")
                g.update_idletasks()
                g.redraw()
                check(f"{key}: 渐变画布", len(g.find_all()) > 20, len(g.find_all()))

                pill = gradient.PillButton(frame, "执行", tokens=t)
                pill.pack()
                root.update_idletasks()
                pill._paint()
                check(f"{key}: 胶囊按钮", len(pill.find_all()) > 5, len(pill.find_all()))

                chips = gradient.ChipRow(frame, tokens=t, current=key)
                chips.pack()
                chips.update_idletasks()
                check(f"{key}: 方案色卡", len(chips.find_all()) > len(theme.scheme_keys()))

                table = Table(frame, tokens=t)
                table.pack(fill="both", expand=True)
                table.set_rows(rows)
                table.update_idletasks()
                tags = [table.tv.item(i, "tags") for i in table.tv.get_children()]
                check(f"{key}: 表格斑马纹", len(set(tags)) >= 2, tags[:3])
                table.tv.selection_set(table.tv.get_children()[0])
                table._on_select()
                first = table.tv.item(table.tv.get_children()[0], "tags")
                check(f"{key}: 选中色生效", first == ("sel",), first)

                log = LogPanel(frame, t, height=3)
                log.pack(fill="x")
                log.write("✓ 任务完成")
                log.write("✗ 任务失败")
                log.update_idletasks()
                check(f"{key}: 日志着色", len(log.txt.tag_names()) >= 4)
            finally:
                frame.destroy()
                root.update()
    finally:
        root.destroy()
        root.quit()


def test_animation():
    print("[4] 动画收敛")
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    try:
        done = {"v": False}
        tw = motion.Tween(root, 90, lambda p: None, done=lambda: done.update(v=True))
        tw.start()
        check("补间按时完成", pump(root, 2.0, lambda: done["v"]))
        check("补间不越界", tw.progress <= 1.0)

        win = tk.Toplevel(root)
        win.geometry("220x120+80+80")
        win.update_idletasks()
        motion.fade_in(win, 80, slide=10)
        pump(root, 1.5)
        alpha = float(win.attributes("-alpha"))
        check("淡入后不透明", abs(alpha - 1.0) < 0.01, alpha)
        motion.stop_all(win)
        win.destroy()

        from libs import theme as th
        frames = {"n": 0, "last": None}
        finished = {"v": False}

        def on_frame(cur):
            frames["n"] += 1
            frames["last"] = cur

        th.transition(root, th.tokens("midnight"), th.tokens("porcelain"), 150,
                      on_frame=on_frame, on_done=lambda: finished.update(v=True))
        pump(root, 2.0, lambda: finished["v"])
        check("主题过渡完成", finished["v"])
        check("过渡有中间帧", frames["n"] >= 3, frames["n"])
        check("过渡落在目标方案", frames["last"]["scheme"] == "porcelain")
    finally:
        root.destroy()
        root.quit()


def test_app():
    print("[5] 主窗口构造 / 换肤 / 关闭")
    from libs import config as C
    from libs import ui
    cfg_path = ROOT / ".cache" / "smoke_iconfig.con"
    if cfg_path.exists():
        cfg_path.unlink()
    cfg = C.Config(cfg_path)
    cfg.load()
    cfg.set("ui.animations", False)
    app = ui.App(cfg)
    try:
        app.geometry("900x600+-3000+-3000")
        app.update()
        check("主窗口构造", app.winfo_exists() == 1)
        check("默认方案", app.scheme == "midnight", app.scheme)
        app.apply_scheme("porcelain", animate=False)
        app.update()
        check("切换方案", app.tokens["label"] == "瓷白", app.tokens["label"])
        app.cycle_scheme()
        app.update()
        check("循环方案", app.scheme in theme.scheme_keys())
        app.apply_accent("#ff7a45")
        app.update()
        check("强调色应用", app.tokens["accent"] == "#ff7a45", app.tokens["accent"])
        app.apply_accent("auto")
        app.update()
        check("强调色恢复 auto", app.tokens["accent"] == theme.accent_of(app.scheme))

        # 动画换肤（交叉淡入）路径
        app.animations = True
        app.anim_ms = 140
        app.apply_scheme("sakura")
        pump(app, 0.6)
        check("动画换肤不崩", app.scheme == "sakura")
        app.animations = False
        app.refresh()
        check("文件列表刷新", app.table.tv.winfo_exists() == 1)
        rows = app.table.tv.get_children()
        if rows:
            iid = rows[0]
            has_img = bool(app.table.tv.item(iid, "image"))
            text = str(app.table.tv.item(iid, "text"))
            check("图标后留空格", (not has_img) or text.startswith(" "), text[:6])

        import tkinter as tk
        app.gallery()
        app.update()
        tops = [w for w in app.winfo_children() if isinstance(w, tk.Toplevel)]
        check("方案画廊可打开", bool(tops), len(tops))
        for w in tops:
            w.destroy()
        app.update()

        app.settings()
        app.update()
        tops = [w for w in app.winfo_children() if isinstance(w, tk.Toplevel)]
        check("设置面板可打开", bool(tops), len(tops))
        for w in tops:
            w.destroy()
        app.update()

        from libs import tutorial as T
        try:
            app.focus_force()
        except tk.TclError:
            pass
        app.update()
        app.event_generate("<F1>")
        app.update()
        tops = [w for w in app.winfo_children() if isinstance(w, tk.Toplevel)]
        check("F1 打开教程", any(isinstance(w, T.TutorialWindow) for w in tops), len(tops))
        for w in tops:
            w.destroy()
        app.update()

        # 布局：左侧工具栏 / 右侧情报页 / 侧栏收起
        check("左侧工具栏", len(app.rail.winfo_children()) >= 14, len(app.rail.winfo_children()))
        check("右侧含情报页", app.info is not None)
        app.show_info()
        check("情报入口不崩", True)
        app.toggle_sidebar()
        app.update()
        app.toggle_sidebar()
        app.update()
        check("侧栏可收起展开", True)

        from libs import winfx
        check("边框主题可调用", isinstance(winfx.apply_frame(app, app.tokens), bool))

        # 任务栏图标 + 悬浮球
        import ctypes
        hwnd = winfx._top_hwnd(app)
        big = ctypes.windll.user32.SendMessageW(hwnd, 0x7F, 1, 0)
        check("任务栏大图标", bool(big))
        check("悬浮球开关", hasattr(app, "_ball_mode"))
        app.minimize_to_ball()
        app.update()
        check("悬浮球创建", app._ball is not None)
        if app._ball is not None:
            app.restore_from_ball()
            app.update()
            check("悬浮球恢复", app.state() == "normal", app.state())
    finally:
        app.destroy()


def test_fluent():
    print("[6] Fluent 动效令牌与组件")
    import tkinter as tk
    root = tk.Tk()
    root.geometry("420x320+-3000+-3000")
    root.update()
    try:
        ease = fluent.cubic_bezier(0.1, 0.9, 0.2, 1)
        check("贝塞尔起点为 0", abs(ease(0.0)) < 1e-3)
        check("贝塞尔终点为 1", abs(ease(1.0) - 1.0) < 1e-3)
        check("贝塞尔单调", all(ease(i / 10) <= ease((i + 1) / 10) + 1e-6 for i in range(10)))
        check("令牌齐全", fluent.FAST < fluent.QUICK < fluent.NORMAL < fluent.SLOW)

        win = tk.Toplevel(root)
        win.geometry("300x200+80+80")
        win.update()
        fluent.window_open(win, 80, 12)
        pump(root, 1.2)
        check("窗口进入后不透明", abs(float(win.attributes("-alpha")) - 1.0) < 0.01)
        fluent.window_close(win, 80, destroy=True)
        pump(root, 1.2, lambda: not _exists(win))
        check("窗口退出销毁", not _exists(win))

        host = fluent.ToastHost(root)
        toast = host.show("测试通知", kind="ok", ms=6000)
        root.update()
        check("通知创建", toast is not None and _exists(toast))
        toast.dismiss()
        pump(root, 1.2, lambda: not _exists(toast))
        check("通知可关闭", not _exists(toast))

        ring = fluent.BusyRing(root, size=18)
        ring.pack()
        ring.start()
        pump(root, 0.25)
        ring.stop()
        check("忙碌环可启停", True)

        txt = tk.Text(root, height=10)
        txt.pack()
        txt.insert("1.0", "\n".join(str(i) for i in range(300)))
        txt.update()
        before = txt.yview()[0]
        fluent.smooth_scroll(txt, 8)
        pump(root, 0.5)
        check("平滑滚动生效", txt.yview()[0] > before, (before, txt.yview()[0]))
        fluent.animate_height(txt, 10, 3, 80)
        pump(root, 0.5)
        check("高度动画收敛", int(txt.cget("height")) == 3)
    finally:
        try:
            root.destroy()
            root.quit()
        except tk.TclError:
            pass


def _exists(widget):
    try:
        return bool(widget.winfo_exists())
    except tk.TclError:
        return False


def test_tutorial():
    print("[7] 帮助教程：内容 / 渲染 / 搜索 / Markdown")
    import tkinter as tk
    from libs import config as C, ui
    cfg = C.Config(ROOT / ".cache" / "smoke_tut.con")
    if cfg.path.exists():
        cfg.path.unlink()
    cfg.load()
    cfg.set("ui.animations", False)
    app = ui.App(cfg)
    try:
        app.withdraw()
        app.update()
        from libs import tutorial
        tw = tutorial.TutorialWindow(app)
        app.update()
        check("教程窗口开", tw.winfo_exists() == 1)
        check("章节数量", len(tw._sections) == 8, len(tw._sections))
        ok = 0
        for i in range(len(tw._sections)):
            try:
                tw.show(i, animate=False)
                app.update_idletasks()
                ok += 1
            except Exception as e:
                check(f"渲染第 {i + 1} 节", False, repr(e))
        check("全部章节可渲染", ok == len(tw._sections), ok)
        tw.search_var.set("加密")
        tw._filter()
        check("教程搜索命中", len(tw._visible) >= 1, len(tw._visible))
        tw.search_var.set("")
        tw._filter()
        md = TC.render_markdown()
        check("Markdown 生成", len(md) > 5000 and "## " in md, len(md))
        check("示例代码齐全", "def register(app)" in TC.SAMPLE_MOD and "COMPRESS zip" in TC.SAMPLE_DON_BAK)
        try:
            tw.close()
        except Exception:
            pass
        app.update()
    finally:
        try:
            app.destroy()
        except tk.TclError:
            pass


def test_intel():
    print("[8] 文件情报：本地 / 知识库 / 缓存 / 官网候选")
    from libs import webinfo
    demo = ROOT / ".cache" / "demo"
    demo.mkdir(parents=True, exist_ok=True)
    target = demo / "vc_redist.x64.exe"
    target.write_bytes(b"MZ" + b"\x00" * 1024)

    local = webinfo.local_info(target)
    check("本地大小", local["size"] == 1026, local["size"])
    check("sha256 计算", len(local["sha256"]) == 64)
    check("修改时间", bool(local["mtime"]))

    kb = webinfo.detect_kb("vc_redist.x64.exe")
    check("知识库命中", bool(kb) and "Visual C++" in kb["name"])
    check("未命中返回 None", webinfo.detect_kb("zzz-no-such-software-9876.bin") is None)

    data = webinfo.lookup(target, online=False)
    check("离线状态", data["status"] == "local", data["status"])
    check("官网来自知识库",
          ((data.get("official") or {}).get("url", "")).startswith("https://"))
    check("运行库提示", bool(data.get("runtime")))
    check("摘要可生成", "sha256" in webinfo.summary(data))

    webinfo._save_cache("smoke-key", {"status": "ok", "local": {}, "web": [{"title": "t"}]})
    cached = webinfo._load_cache("smoke-key")
    check("缓存读写", bool(cached) and cached["data"]["status"] == "ok")

    picked = webinfo._pick_official(
        [{"title": "x", "url": "https://zhihu.com/q/1"},
         {"title": "y", "url": "https://www.python.org/downloads/"}],
        "python-3.12.0-amd64.exe")
    check("官网候选过滤", bool(picked) and "python.org" in picked["url"], picked)
    no_site = webinfo._pick_official(
        [{"title": "m", "url": "https://www.manualslib.com/x"}], "manual.pdf")
    check("文档类不判官网", no_site is None, no_site)
    usage, src = webinfo._generic_usage({"ext": ".pdf", "is_dir": False})
    check("PDF 用法兜底", src == "local" and "PDF" in usage, (src, usage[:20]))
    check("查询串含官网", "官网" in webinfo._query(target, kb))
    check("摘要去重", webinfo._summarize([{"snippet": "甲"}, {"snippet": "甲"}]) == "甲")

    from libs import runtime
    rinfo = runtime.resolve(None)
    check("运行库字段完整", "python" in rinfo and "note" in rinfo, sorted(rinfo))
    check("运行库 Python 版本", bool(rinfo.get("python")))


def test_assets():
    print("[9] 图标 / 捐赠页 / 便携版")
    from PIL import Image
    ico = ROOT / "neo.icon"
    check("ICO 存在", ico.exists() and ico.stat().st_size > 5000,
          ico.stat().st_size if ico.exists() else 0)
    try:
        im = Image.open(ico)
        check("ICO 尺寸 256", im.size == (256, 256), im.size)
    except Exception as e:
        check("ICO 可解析", False, repr(e))
    check("PNG 图标", (ROOT / "helps" / "icon.png").exists())

    html = (ROOT / "donate.html").read_text(encoding="utf-8")
    check("捐赠页 ¥1", 'data-amount="1"' in html)
    check("捐赠页 ¥10", 'data-amount="10"' in html)
    check("捐赠页零外链", "http://" not in html and "https://" not in html)

    readme = (ROOT / "readme.md").read_text(encoding="utf-8")
    check("README 用图标", "helps/icon.png" in readme)
    check("README 提便携版", "NeoTry-portable" in readme or "便携版" in readme)

    exe = ROOT / "dist" / "NeoTry-portable" / "NeoTry.exe"
    rt = ROOT / "dist" / "NeoTry-portable" / "runtime" / "pythonw.exe"
    if exe.exists():
        check("便携版启动器", exe.stat().st_size > 10000, exe.stat().st_size)
        check("便携版内置运行时", rt.exists())
    else:
        print("  [SKIP] 未构建便携版（python tools/build_portable.py）")


def test_packaging():
    print("[10] 主程序 / 捐助入口 / 安装包")
    import py_compile
    try:
        py_compile.compile(str(ROOT / "main.py"), doraise=True)
        check("main.py 可编译", True)
    except Exception as e:
        check("main.py 可编译", False, repr(e))

    from libs import ui
    names = [text for _, items in ui.App.RAIL_GROUPS for text, _ in items]
    check("工具栏含捐助", "捐助" in names, names[-4:])
    check("捐助页存在", (ROOT / "donate.html").exists())

    check("签名证书", (ROOT / "certs" / "NeoTry-CodeSigning.cer").exists())
    sig_info = ROOT / "dist" / "签名信息.txt"
    if sig_info.exists():
        text = sig_info.read_text(encoding="utf-8", errors="replace")
        check("签名信息", "NeoTry" in text)

    setups = sorted((ROOT / "dist").glob("NeoTry-setup-*.exe"))
    if setups:
        check("安装包存在", setups[-1].stat().st_size > 10 * 1024 * 1024,
              setups[-1].stat().st_size)
    else:
        print("  [SKIP] 未构建安装包")
    bundle = ROOT / "dist" / "NeoTry-portable"
    check("便携版可用", (bundle / "NeoTry.exe").exists() and
          (bundle / "runtime" / "python.exe").exists())



def test_icons():
    print("[11] 文件类型图标")
    from libs import icons
    d = ROOT / "assets" / "icons"
    check("图标目录", d.is_dir())
    missing = [c for c in icons.CATEGORIES if not (d / f"{c}_20.png").exists()]
    check("20px 图标齐全", not missing, missing[:3])
    missing32 = [c for c in icons.CATEGORIES if not (d / f"{c}_32.png").exists()]
    check("32px 图标齐全", not missing32)
    check("目录->folder", icons.category_for("x", True, "C:/tmp") == "folder")
    check("盘符->drive", icons.category_for("C:\\", True, "C:\\") == "drive")
    check("py->code", icons.category_for("main.py") == "code")
    check("png->image", icons.category_for("a.PNG") == "image")
    check("未知->unknown", icons.category_for("a.zzz") == "unknown")

    import tkinter as tk
    root = tk.Tk()
    root.geometry("300x200+-3000+-3000")
    root.update()
    try:
        icon_set = icons.IconSet(scale=1.0)
        img = icon_set.photo("main.py")
        check("加载 PhotoImage", img is not None and img.width() > 0,
              img.width() if img is not None else 0)
        icon_set.set_scale(1.5)
        check("按比例选尺寸", icon_set.size >= 24, icon_set.size)
    finally:
        root.destroy()


def test_kb_guide():
    print("[13] 知识库目录 / 教程生成")
    from libs import guide, kb, pptx_writer
    try:
        n = kb.count()
        check("目录规模", n >= 10000, n)
        hit = kb.match("Photoshop.exe")
        check("目录匹配", bool(hit) and "photoshop" in str(hit.get("name", "")).lower(),
              hit and hit.get("name"))

        g = {"title": "测试软件", "kind": "software", "vendor": "测试厂商",
             "official": {"url": "https://example.com/", "confidence": "kb"},
             "usage_title": "安装与使用", "usage_bullets": ["双击安装", "在设置中调整"],
             "overview": ["名称：测试软件"], "tips": ["技巧一"], "refs": [],
             "query": "测试"}
        md = guide.to_markdown(g)
        check("Markdown 结构", "# 测试软件" in md and "## 官网" in md, len(md))

        from libs import videos
        check("视频平台入口", len(videos.platform_links("Photoshop")) == 3)
        check("视频检索词带关键词",
              "抠图" in videos.video_query("Photoshop", "software", "抠图"))
        from libs import winopen
        check("外部链接校验",
              winopen.is_http("https://www.bilibili.com/") and
              not winopen.is_http("file:///C:/x"))
        g2 = guide.collect(name="Photoshop", kind="software", online=False)
        check("离线教程含视频段", "## 视频教程" in guide.to_markdown(g2))

        ppt = ROOT / ".cache" / "smoke_guide.pptx"
        pptx_writer.write_deck(ppt, "测试软件", [("概览", ["a", "b"])], subtitle="指南")
        import zipfile
        with zipfile.ZipFile(ppt) as z:
            names = z.namelist()
        check("PPTX 可解压", "ppt/presentation.xml" in names and len(names) >= 10, len(names))
        try:
            ppt.unlink()
        except OSError:
            pass
    finally:
        pass


def test_extras():
    print("[14] 资源库 / 保险箱 / ZIP 恢复")
    from libs import extras
    links = extras.resource_links("原神", "游戏")
    check("资源平台入口", len(links) >= 5 and all(l["url"].startswith("http") for l in links))
    check("资源分类齐全", "音乐" in extras.CATEGORY_KEYS and "小说" in extras.CATEGORY_KEYS)
    import shutil
    import tempfile
    import zipfile
    from pathlib import Path
    base = Path(tempfile.mkdtemp(prefix="neotry_x_"))
    try:
        src = base / "d"
        src.mkdir()
        (src / "a.txt").write_text("hi", encoding="utf-8")
        out = extras.vault_pack(src, "pw")
        check("保险箱生成", out.exists() and out.suffix == ".neox"
              and out.read_bytes()[:4] == b"NEO1")
        dest = base / "o"
        extras.vault_unpack(out, "pw", dest)
        check("保险箱还原", (dest / "d" / "a.txt").read_text(encoding="utf-8") == "hi")
        bad = base / "p.zip"
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("x.txt", "x")
        raised = False
        try:
            extras.crack_zip(bad)
        except ValueError:
            raised = True
        check("无密码识别", raised)
    finally:
        shutil.rmtree(base, ignore_errors=True)

def main():
    for fn in (test_colors, test_tokens, test_widgets, test_animation, test_app,
               test_fluent, test_tutorial, test_intel, test_assets, test_packaging,
               test_icons, test_kb_guide, test_extras):
        try:
            fn()
        except Exception:
            global _fail
            _fail += 1
            print(f"  [FAIL] {fn.__name__} 抛出异常:")
            traceback.print_exc()
    print(f"\n结果：{_ok} 通过, {_fail} 失败")
    return 0 if _fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
