# -*- coding: utf-8 -*-
"""主窗口：菜单+工具栏+侧栏+表格+预览+日志+命令面板+拖拽+撤销，集成全部功能对话框

界面层（本次美化改造）：
  * 顶部渐变「英雄区」：品牌标题、当前方案、7 个方案色卡（点击即切换，带过渡动画）；
  * 工具栏分两行：主操作走强调色，其余走低干扰的工具按钮；
  * 表格斑马纹 + 悬停高亮 + 柔和选中色；日志按级别着色；
  * 窗口开合淡入淡出、面板滑入；主题切换是逐帧颜色插值的平滑过渡。

业务逻辑未改动：目录/快捷方式仍在程序内部跳转，refresh 对 fscore.list_dir 结果容错，
右键"在资源管理器显示"仍保留为显式外部操作。
"""
import os
import time
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

from . import (config as C, theme, color, gradient, motion, fluent, fscore, opener, preview,
               hotkey, runtime, hasher, donscript, updater, winfx, icons as fileicons)
from .widgets import TaskQueue, Table, LogPanel
from . import dialogs as D


class App(tk.Tk):
    def __init__(self, cfg):
        super().__init__()
        self.cfg, self.clip, self.journal = cfg, {"op": None, "paths": []}, fscore.Journal()
        self.animations = bool(cfg.get("ui.animations", True))
        self.anim_ms = int(cfg.get("ui.anim_ms", 260) or 0)
        self.scheme = theme.resolve(cfg.get("ui.scheme") or cfg.get("ui.theme"))
        self._theme_tween = None
        self._closing = False
        self._last_kind = {"dark": self.scheme if theme.kind_of(self.scheme) == "dark" else "midnight",
                           "light": self.scheme if theme.kind_of(self.scheme) == "light" else "porcelain"}
        # 按真实 DPI 缩放：96dpi -> 1.0，150% -> 1.5；非 Windows 保持 1.0
        try:
            from . import dpi as _dpi_mod
            dpi_value = _dpi_mod.window_dpi(self)
        except Exception:
            dpi_value = 96
        self.ui_scale = theme.set_scale(dpi_value / 96.0)
        env_scale = os.environ.get("NEOTRY_UI_SCALE")
        if env_scale:
            try:
                self.ui_scale = theme.set_scale(float(env_scale))
            except ValueError:
                pass
        try:
            self.tk.call("tk", "scaling", dpi_value / 72.0)
        except tk.TclError:
            pass
        if self.animations:
            try:
                self.attributes("-alpha", 0.0)
            except tk.TclError:
                pass
        self.tokens = self._prepare(theme.apply(self, self.scheme, cfg.get("ui.accent"),
                                                cfg.get("ui.font_family"), cfg.get("ui.font_size")))
        self.file_icons = fileicons.IconSet(scale=self.ui_scale)
        self.title(f"{C.APP}  {cfg.version}")
        try:
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            w = min(theme.px(1280), int(sw * 0.94))
            h = min(theme.px(820), int(sh * 0.90))
        except tk.TclError:
            w, h = theme.px(1280), theme.px(820)
        self.geometry(f"{w}x{h}")
        self.minsize(min(theme.px(940), max(720, w // 2)), min(theme.px(620), max(480, h // 2)))
        if C.Paths.icon.exists():
            try:
                self.iconbitmap(str(C.Paths.icon))
            except Exception:
                pass
        self.queue = TaskQueue(self, on_log=self._on_log)
        self.mod_commands = {}
        self._menu()
        self._body()
        self.toasts = fluent.ToastHost(self, self.tokens)
        self._frame = winfx.FrameThemer(self, self.tokens)
        self.after(120, self._apply_frame)
        self._ball = None
        self._ball_mode = bool(cfg.get("ui.minimize_ball", True))
        self._mini_rect = None
        self._ball_xy = None
        self._balling = False
        self._restoring = False
        self.bind("<Unmap>", self._on_unmap)
        self.after(180, self._apply_window_icon)
        self.hot = hotkey.HotkeyManager(self, cfg.get("security.allow_global_hotkey"))
        self._hotkeys()
        self.mods = []
        self.cd(Path.home())
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(30, self._intro)
        self.after(2400, self._alpha_guard)
        self.after(600, self._poll_busy)
        self.after(500, self._load_plugin_mods)

    def _load_plugin_mods(self):
        """加载 mods/<id>/mod.json 声明的模组。"""
        try:
            from . import mods
            self.mods = mods.load_all(self)
            if self.mods:
                try:
                    self.log.write(f"已加载 {len(self.mods)} 个模组")
                except Exception:
                    pass
        except Exception as e:
            self.mods = []
            try:
                self.log.write(f"! 模组系统不可用: {e}")
            except Exception:
                pass

    def _apply_window_icon(self):
        """显式设置 WM_SETICON，保证任务栏/Alt+Tab 用 NeoTry 图标。"""
        try:
            if C.Paths.icon.exists():
                winfx.set_window_icon(self, C.Paths.icon)
        except Exception:
            pass

    # ------------------------------------------------------------ 悬浮球
    def _ball_enabled(self):
        return bool(getattr(self, "_ball_mode", True))

    def _ensure_ball(self):
        if self._ball is None:
            try:
                from .ball import MiniBall
                self._ball = MiniBall(self, C.Paths.icon, on_click=self.restore_from_ball)
            except Exception as e:
                try:
                    self.log.write(f"! 悬浮球不可用: {e}")
                except Exception:
                    pass
                self._ball = None
        return self._ball

    def _ball_pos(self):
        ball = self._ball
        if self._ball_xy and ball is not None:
            return self._ball_xy
        try:
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        except tk.TclError:
            sw, sh = 1280, 800
        size = ball.base if ball is not None else theme.px(46)
        return sw - size - theme.px(26), sh - size - theme.px(90)

    def _on_unmap(self, event=None):
        if event is not None and getattr(event, "widget", None) is not self:
            return
        if self._balling or self._restoring or not self._ball_enabled():
            return
        # 最小化事件到达时 state 可能还没切到 iconic，稍后再判定一次
        self.after(30, self._check_minimized)

    def _check_minimized(self):
        if self._balling or self._restoring or not self._ball_enabled():
            return
        try:
            if self.state() != "iconic":
                return
        except tk.TclError:
            return
        self._balling = True
        self.minimize_to_ball()

    def minimize_to_ball(self):
        """最小化：收起主窗口，在右下角弹出圆形悬浮球（带弹出动画）。"""
        if not self._ball_enabled():
            self._balling = False
            return
        ball = self._ensure_ball()
        if ball is None:
            self._balling = False
            return
        try:
            self._mini_rect = (self.winfo_x(), self.winfo_y(),
                               self.winfo_width(), self.winfo_height())
        except tk.TclError:
            self._mini_rect = None
        self.withdraw()
        x, y = self._ball_pos()
        ball.show(x, y, animate=True)
        self._balling = False

    def restore_from_ball(self):
        """点击悬浮球：球缩小消失，主窗口从球心放大并淡入。"""
        if self._restoring:
            return
        self._restoring = True
        ball = self._ball
        if ball is not None:
            try:
                self._ball_xy = (ball._x, ball._y)
                cx, cy = ball.center()
            except Exception:
                cx, cy = 200, 200
            ball.hide(animate=True)
        else:
            cx, cy = 200, 200

        rect = self._mini_rect
        try:
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        except tk.TclError:
            sw, sh = 1280, 800
        if rect is None:
            w0, h0 = min(theme.px(1280), int(sw * 0.94)), min(theme.px(820), int(sh * 0.90))
            x0, y0 = (sw - w0) // 2, (sh - h0) // 2
        else:
            x0, y0, w0, h0 = rect
            w0, h0 = max(640, w0), max(480, h0)

        self.deiconify()
        try:
            self.state("normal")
        except tk.TclError:
            pass
        self.lift()
        try:
            self.focus_force()
        except tk.TclError:
            pass

        # 只移动位置 + 淡入：逐帧改窗口尺寸会让 Tk 不断重排，是恢复动画卡顿的根源
        off_x = max(-60, min(60, (cx - x0 - w0 // 2) // 6))
        off_y = max(-60, min(60, (cy - y0 - h0 // 2) // 6))
        try:
            self.geometry(f"{w0}x{h0}+{x0 + off_x}+{y0 + off_y}")
            self.attributes("-alpha", 0.18)
        except tk.TclError:
            pass

        def step(p):
            x = int(x0 + off_x * (1 - p))
            y = int(y0 + off_y * (1 - p))
            try:
                self.geometry(f"{w0}x{h0}+{x}+{y}")
                self.attributes("-alpha", 0.18 + 0.82 * p)
            except tk.TclError:
                pass

        def done():
            try:
                self.geometry(f"{w0}x{h0}+{x0}+{y0}")
                self.attributes("-alpha", 1.0)
            except tk.TclError:
                pass
            self._restoring = False

        motion.Tween(self, 220, step, done=done, easing="out_cubic").start()

    def toggle_ball_mode(self):
        self._ball_mode = not self._ball_enabled()
        self.cfg.set("ui.minimize_ball", self._ball_mode)
        self.cfg.save()
        if not self._ball_mode and self._ball is not None:
            self._ball.destroy()
            self._ball = None
        self.notify("最小化到悬浮球已" + ("开启" if self._ball_mode else "关闭"),
                    kind="info", ms=1800)

    def _poll_busy(self):
        """后台任务运行时显示忙碌环，空闲时隐藏。"""
        if not self._alive():
            return
        try:
            busy = bool(getattr(self.queue, "busy", False))
            shown = bool(self.spinner.winfo_ismapped())
            if busy and not shown:
                self.spinner.pack(side="right", padx=(10, 0), before=self.count)
                self.spinner.start()
            elif not busy and shown:
                self.spinner.stop()
                self.spinner.pack_forget()
        except tk.TclError:
            pass
        try:
            self.after(400, self._poll_busy)
        except tk.TclError:
            pass

    def _alive(self):
        """窗口是否还在（销毁后 after 回调可能仍被触发，必须自行判断）。"""
        if getattr(self, "_closing", False):
            return False
        try:
            return bool(self.winfo_exists())
        except Exception:
            return False

    # ------------------------------------------------------------ 主题
    def _prepare(self, t):
        t["animations"] = self.animations
        t["anim_ms"] = self.anim_ms
        return t

    def _intro(self):
        if not self.animations:
            return
        try:
            fluent.window_open(self, fluent.NORMAL, fluent.SLIDE)
        except Exception:
            try:
                self.attributes("-alpha", 1.0)
            except tk.TclError:
                pass

    def _on_log(self, s):
        """后台任务日志：写入日志面板，失败同时弹通知。"""
        try:
            self.log.write(s)
        except Exception:
            pass
        if s.startswith("✗"):
            fluent.notify(self, s[1:].strip() or "任务失败", kind="error")

    def notify(self, text, kind="info", ms=2600):
        return fluent.notify(self, text, kind=kind, ms=ms)

    def _alpha_guard(self):
        """兜底：动画若因异常中断，2.4 秒后强制恢复不透明，避免窗口看不见。"""
        if not self._alive():
            return
        try:
            if float(self.attributes("-alpha")) < 0.9 and not self._closing:
                self.attributes("-alpha", 1.0)
        except Exception:
            pass

    def _apply_frame(self):
        """Win11 原生边框：圆角 + 主题色标题栏/描边（失败静默，不影响功能）。"""
        try:
            if getattr(self, "_frame", None) is None:
                self._frame = winfx.FrameThemer(self, self.tokens)
            self._frame.apply(self.tokens)
        except Exception:
            pass

    def apply_scheme(self, key, animate=None, persist=True, force=False):
        key = theme.resolve(key)
        if key == self.scheme and not force:
            return
        old = self.tokens
        new = self._prepare(theme.tokens(key, self.cfg.get("ui.accent"),
                                         self.cfg.get("ui.font_family"), self.cfg.get("ui.font_size")))
        self.scheme = key
        self._last_kind[theme.kind_of(key)] = key
        if persist:
            self.cfg.set("ui.scheme", key)
            self.cfg.set("ui.theme", theme.kind_of(key))
            self.cfg.save()
        if animate is None:
            animate = self.animations
        if self._theme_tween:
            try:
                self._theme_tween.stop()
            except Exception:
                pass
            self._theme_tween = None
        if animate and self.anim_ms >= 120 and self.winfo_ismapped():
            self._crossfade_scheme(new)
        else:
            theme.apply_tokens(self, new)
            self._retint(new, final=True)

    def _crossfade_scheme(self, new):
        """换肤：先截一张当前画面，瞬间应用新主题，再用覆盖层淡出露出新界面。

        相比逐帧重建全部 ttk 样式（1280×820 约 45ms/帧），这样只有两次重绘，
        覆盖层只改透明度，稳定 60fps。
        """
        shot = None
        try:
            from PIL import ImageGrab
            self.update_idletasks()
            x, y = self.winfo_rootx(), self.winfo_rooty()
            w, h = self.winfo_width(), self.winfo_height()
            if w > 10 and h > 10:
                shot = ImageGrab.grab((x, y, x + w, y + h))
        except Exception:
            shot = None

        theme.apply_tokens(self, new)
        self._retint(new, final=True)
        if shot is None:
            return
        try:
            self._show_crossfade(shot, max(160, min(320, int(self.anim_ms))))
        except Exception:
            pass

    def _show_crossfade(self, shot, ms):
        from PIL import ImageTk
        x, y = self.winfo_rootx(), self.winfo_rooty()
        w, h = self.winfo_width(), self.winfo_height()
        overlay = tk.Toplevel(self)
        overlay.overrideredirect(True)
        overlay.attributes("-topmost", True)
        overlay.geometry(f"{w}x{h}+{x}+{y}")
        overlay.configure(bg=self.tokens["bg"])
        photo = ImageTk.PhotoImage(shot)
        label = tk.Label(overlay, image=photo, bd=0, highlightthickness=0)
        label.pack()
        overlay._photo = photo          # 保持引用，避免被回收
        overlay.attributes("-alpha", 1.0)
        overlay.lift()

        def step(p):
            try:
                overlay.attributes("-alpha", max(0.0, 1.0 - p))
            except tk.TclError:
                pass

        def done():
            try:
                overlay.destroy()
            except tk.TclError:
                pass

        motion.Tween(overlay, ms, step, done=done, easing="in_out_quad").start()

    def _retint(self, t, final=True):
        """令牌变化后刷新自绘控件（过渡动画每帧调用）。"""
        self.tokens = t
        try:
            self.hero.set_colors(t["hero_a"], t["hero_b"])
            self.stripe.set_colors(t["stripe_a"], t["stripe_b"])
            self.log.set_tokens(t)
            self.table.set_tokens(t)
            self.preview.set_tokens(t)
            self.spinner.set_tokens(t)
            if getattr(self, "info", None) is not None:
                self.info.set_tokens(t)
            if getattr(self, "toasts", None) is not None:
                self.toasts.set_tokens(t)
        except Exception:
            pass
        try:
            self._draw_hero()
        except Exception:
            pass
        if final:
            try:
                self._rebuild_menu()
            except Exception:
                pass
            self._apply_frame()

    def toggle_theme(self):
        other = "light" if theme.kind_of(self.scheme) == "dark" else "dark"
        self.apply_scheme(self._last_kind.get(other) or theme.KIND_DEFAULT[other])

    def cycle_scheme(self):
        keys = theme.scheme_keys()
        idx = keys.index(self.scheme) if self.scheme in keys else 0
        self.apply_scheme(keys[(idx + 1) % len(keys)])

    def apply_accent(self, value):
        """换强调色（"auto" = 跟随方案）。所有渐变、选中色随之重算。"""
        self.cfg.set("ui.accent", value)
        self.cfg.save()
        self.apply_scheme(self.scheme, force=True)

    def toggle_animations(self):
        self.animations = not self.animations
        self.cfg.set("ui.animations", self.animations)
        self.cfg.save()
        self.tokens = self._prepare(dict(self.tokens))
        try:
            self.table.animations = self.animations
        except Exception:
            pass
        self.log.write(f"窗口动画已{'开启' if self.animations else '关闭'}")
        self.notify(f"动画已{'开启' if self.animations else '关闭'}", kind="info")

    def gallery(self):
        try:
            from .gallery import SchemeGallery
            SchemeGallery(self)
        except Exception as e:
            messagebox.showerror("美化方案", f"无法打开方案面板：{e}", parent=self)

    # ------------------------------------------------------------ 菜单
    def _menu_opts(self):
        t = self.tokens
        return dict(bg=t["panel"], fg=t["fg"], activebackground=t["sel"],
                    activeforeground=t["sel_fg"], bd=0, relief="flat",
                    selectcolor=t["accent"], tearoff=0)

    def _menu(self):
        """菜单不再挂到原生菜单栏（Windows 上是白色系统条，和深色界面冲突），
        改为工具栏左侧的弹出按钮，颜色完全跟着主题走。"""
        opts = self._menu_opts()
        self.menus = {}
        f = tk.Menu(self, **opts)
        for t, c in (("新建文件\tCtrl+N", self.new_file), ("新建文件夹\tCtrl+Shift+N", self.new_folder),
                     ("打开/进入\tEnter", self.open_sel), ("打开方式…\tCtrl+Enter", self.open_with),
                     ("在资源管理器显示", self.reveal), ("退出", self.on_close)):
            f.add_command(label=t, command=c)
        self.menus["文件"] = f
        e = tk.Menu(self, **opts)
        for t, c in (("复制\tCtrl+C", self.copy), ("剪切\tCtrl+X", self.cut), ("粘贴\tCtrl+V", self.paste),
                     ("重命名\tF2", self.rename), ("删除\tDelete", self.delete), ("撤销\tCtrl+Z", self.undo),
                     ("全选", lambda: self.table.select_all())):
            e.add_command(label=t, command=c)
        self.menus["编辑"] = e
        v = tk.Menu(self, **opts)
        for t, c in (("刷新\tF5", self.refresh), ("搜索\tCtrl+F", self.search),
                     ("美化方案…", self.gallery),
                     ("切换深/浅色\tCtrl+T", self.toggle_theme),
                     ("下一个方案\tCtrl+Shift+T", self.cycle_scheme),
                     ("窗口动画", self.toggle_animations),
                     ("最小化到悬浮球", self.toggle_ball_mode),
                     ("命令面板\tCtrl+P", self.palette),
                     ("显示隐藏文件", self.toggle_hidden), ("日志面板", self.toggle_log)):
            v.add_command(label=t, command=c)
        self.menus["查看"] = v
        t = tk.Menu(self, **opts)
        for label, cmd in (("压缩\tCtrl+Shift+C", self.compress), ("解压\tCtrl+Shift+E", self.extract),
                           ("加密\tCtrl+Shift+L", self.encrypt), ("解密\tCtrl+Shift+U", self.decrypt),
                           ("哈希 / 官方值比对\tCtrl+H", self.hash), ("下载 / 爬取", self.download),
                           ("文件情报", self.show_info), ("官网", self.open_official),
                           ("运行库体检", self.runtime), ("生成软件/游戏教程", self.open_guide),
                           ("资源库（游戏/小说/漫画/动画/电影/音乐）", self.resources),
                           ("加密文件夹为未知文件", self.vault),
                           ("恢复 .neox 保险箱", self.vault_restore),
                           ("压缩包密码恢复", self.zip_crack),
                           ("模组管理", self.mods_manager),
                           ("执行 .don 脚本", self.don),
                           ("更新管理", self.updater), ("设置", self.settings)):
            t.add_command(label=label, command=cmd)
        self.menus["工具"] = t
        h = tk.Menu(self, **opts)
        h.add_command(label="帮助 / 教程\tF1", command=self.tutorial)
        h.add_command(label="教程 Markdown", command=self.help)
        h.add_command(label="美化说明", command=self.beautify_doc)
        h.add_command(label="捐赠支持", command=self.donate)
        h.add_command(label="关于", command=self.about)
        self.menus["帮助"] = h

    def _build_menu_buttons(self):
        row = getattr(self, "menu_row", None)
        if row is None:
            return
        for w in row.winfo_children():
            try:
                w.destroy()
            except tk.TclError:
                pass
        for name in self.menus:
            btn = ttk.Button(row, text=name, style="Menu.TButton")
            btn.configure(command=lambda n=name, w=btn: self._popup_menu(n, w))
            btn.pack(side="left", padx=1)

    def _popup_menu(self, name, widget):
        menu = self.menus.get(name)
        if menu is None:
            return
        try:
            x = widget.winfo_rootx()
            y = widget.winfo_rooty() + widget.winfo_height()
            menu.tk_popup(x, y)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    def _rebuild_menu(self):
        for m in getattr(self, "menus", {}).values():
            try:
                m.destroy()
            except tk.TclError:
                pass
        self._menu()
        self._build_menu_buttons()

    # ------------------------------------------------------------ 布局
    RAIL_GROUPS = (
        ("工具", (("哈希", "hash"), ("压缩", "compress"), ("解压", "extract"),
                  ("加密", "encrypt"), ("解密", "decrypt"))),
        ("获取", (("下载", "download"), ("情报", "show_info"), ("官网", "open_official"))),
        ("系统", (("运行库", "runtime"), (".don", "don"), ("更新", "updater"))),
        ("更多", (("主题", "toggle_theme"), ("美化", "gallery"), ("帮助", "tutorial"),
                  ("捐助", "donate"), ("设置", "settings"))),
    )

    def _body(self):
        t = self.tokens

        # 底部状态栏
        self.footer = ttk.Frame(self)
        self.footer.pack(side="bottom", fill="x")
        self.stripe = gradient.GradientCanvas(self.footer, colors=(t["stripe_a"], t["stripe_b"]),
                                              orient="horizontal", height=theme.px(3))
        self.stripe.pack(fill="x")
        bar = ttk.Frame(self.footer)
        bar.pack(fill="x", padx=theme.px(14), pady=theme.pair(5, 5))
        self.status = ttk.Label(bar, text="就绪", style="Sub.TLabel")
        self.status.pack(side="left")
        self.count = ttk.Label(bar, text="", style="Muted.TLabel")
        self.count.pack(side="right")
        self.spinner = fluent.BusyRing(bar, size=16, tokens=t)

        # 顶部品牌条（窄，含方案色卡）
        self.hero = gradient.GradientCanvas(self, colors=(t["hero_a"], t["hero_b"]), height=theme.px(56))
        self.hero.pack(fill="x")
        self.hero.bind("<Configure>", self._draw_hero)

        # 文件操作条
        tools = ttk.Frame(self)
        tools.pack(fill="x", padx=theme.px(12), pady=(theme.px(8), 0))
        row1 = ttk.Frame(tools)
        row1.pack(fill="x")
        self.toolbar_row = row1
        self.menu_row = ttk.Frame(row1)
        self.menu_row.pack(side="left")
        self._build_menu_buttons()
        ttk.Separator(row1, orient="vertical").pack(side="left", fill="y", padx=8)
        for txt, cmd, style in (("＋ 新建", self.new_file, "CompactAccent.TButton"),
                                ("文件夹", self.new_folder, "Tool.TButton"),
                                ("复制", self.copy, "Tool.TButton"),
                                ("剪切", self.cut, "Tool.TButton"),
                                ("粘贴", self.paste, "Tool.TButton"),
                                ("删除", self.delete, "Tool.TButton"),
                                ("重命名", self.rename, "Tool.TButton")):
            ttk.Button(row1, text=txt, style=style, command=cmd).pack(side="left", padx=2)
        ttk.Button(row1, text="✦ 教程", style="Tool.TButton",
                   command=self.open_guide).pack(side="left", padx=(10, 2))
        ttk.Button(row1, text="⌕ 搜索", style="Accent.TButton",
                   command=self.search).pack(side="right", padx=3)
        ttk.Button(row1, text="侧栏", style="Ghost.TButton",
                   command=self.toggle_sidebar).pack(side="right", padx=3)

        pathbar = ttk.Frame(tools)
        pathbar.pack(fill="x", pady=(6, 0))
        ttk.Button(pathbar, text="↑", width=3, style="Ghost.TButton",
                   command=lambda: self.cd(Path(self.cwd).parent)).pack(side="left")
        ttk.Button(pathbar, text="刷新", style="Ghost.TButton",
                   command=self.refresh).pack(side="left", padx=(4, 6))
        self.path_var = tk.StringVar()
        ttk.Entry(pathbar, textvariable=self.path_var).pack(side="left", fill="x", expand=True)
        ttk.Button(pathbar, text="转到", style="Accent.TButton",
                   command=lambda: self.cd(Path(self.path_var.get()))).pack(side="left", padx=(6, 0))

        # 主体：左侧工具条 + 三栏
        main = ttk.Frame(self)
        main.pack(fill="both", expand=True, padx=theme.px(12), pady=(theme.px(8), theme.px(6)))
        self._rail(main)
        self.pane = ttk.PanedWindow(main, orient="horizontal")
        self.pane.pack(side="left", fill="both", expand=True)
        self._side()
        self._middle()
        self._right_pane()
        self.cwd = Path.home()
        self._dnd()
        self.after(160, self._layout_sashes)

    # ------------------------------------------------------------ 左侧工具条
    def _rail(self, parent):
        rail = ttk.Frame(parent, width=theme.px(76), style="Card.TFrame")
        rail.pack(side="left", fill="y", padx=(0, theme.px(8)))
        rail.pack_propagate(False)
        self.rail = rail
        for title, items in self.RAIL_GROUPS:
            ttk.Label(rail, text=title, style="RailHead.TLabel").pack(
                fill="x", padx=theme.px(6), pady=(theme.px(8), theme.px(1)))
            for text, action in items:
                handler = getattr(self, action, self.settings)
                btn = ttk.Button(rail, text=text, style="Rail.TButton", command=handler)
                btn.pack(fill="x", padx=theme.px(4), pady=0)
                self._tooltip(btn, text)

    def _tooltip(self, widget, text):
        """轻量提示：悬停 500ms 后在按钮右侧弹出。"""
        state = {"after": None, "win": None}

        def show():
            state["after"] = None
            if state["win"] is not None:
                return
            try:
                x = widget.winfo_rootx() + widget.winfo_width() + theme.px(6)
                y = widget.winfo_rooty() + 2
            except tk.TclError:
                return
            try:
                win = tk.Toplevel(self)
                win.wm_overrideredirect(True)
                win.wm_geometry(f"+{x}+{y}")
                tk.Label(win, text=text, bg=self.tokens["panel"], fg=self.tokens["fg"],
                         bd=0, padx=8, pady=3,
                         font=(self.tokens["font_family"], 8)).pack()
                state["win"] = win
            except tk.TclError:
                state["win"] = None

        def hide(_=None):
            if state["after"] is not None:
                try:
                    self.after_cancel(state["after"])
                except Exception:
                    pass
                state["after"] = None
            win = state["win"]
            state["win"] = None
            if win is not None:
                try:
                    win.destroy()
                except tk.TclError:
                    pass

        def enter(_=None):
            hide()
            state["after"] = self.after(500, show)

        widget.bind("<Enter>", enter, add="+")
        widget.bind("<Leave>", hide, add="+")
        widget.bind("<ButtonPress>", hide, add="+")

    # ------------------------------------------------------------ 情报入口
    def show_info(self):
        if not self.sel():
            self.notify("先选中一个文件，再看情报", kind="info", ms=1600)
            return
        try:
            self.right_nb.select(1)
        except tk.TclError:
            return
        self.info.refresh()

    def open_official(self):
        if not self.sel():
            self.notify("先选中一个文件", kind="info", ms=1500)
            return
        self.show_info()
        panel = getattr(self, "info", None)
        if panel is None:
            return
        if not panel.data:
            panel.refresh()
            self.notify("正在联网获取官网，1~3 秒后再点「官网」", kind="info", ms=2600)
        else:
            panel.open_official()

    # ------------------------------------------------------------ 三栏
    def _layout_sashes(self):
        """初始比例：侧栏 200，右侧预览/情报 380，中间吃掉剩余。"""
        try:
            total = self.pane.winfo_width()
            if total < 600:
                return
            self.pane.sashpos(0, theme.px(200))
            self.pane.sashpos(1, max(theme.px(430), total - theme.px(380)))
        except tk.TclError:
            pass

    def toggle_sidebar(self):
        frame = getattr(self, "side_frame", None)
        if frame is None:
            return
        try:
            if frame.winfo_ismapped():
                self.pane.forget(frame)
            else:
                self.pane.insert(0, frame, weight=1)
                self.after(80, self._layout_sashes)
        except tk.TclError:
            pass

    def _draw_hero(self, event=None):
        c = self.hero
        t = self.tokens
        try:
            w, h = c.winfo_width(), c.winfo_height()
        except tk.TclError:
            return
        if w <= 1:
            w = 900
        if h <= 1:
            h = theme.px(56)
        c.delete("ui")
        fam = t["font_family"]
        size = int(t["font_size"])
        dim = color.fit_contrast(t["muted"], t["hero_a"], 3.2)
        title = c.create_text(theme.px(20), h / 2, text="NeoTry", anchor="w",
                              font=(fam, size + 7, "bold"), fill=t["hero_fg"], tags="ui")
        try:
            bbox = c.bbox(title)
            x = bbox[2] + theme.px(12) if bbox else theme.px(110)
        except tk.TclError:
            x = 110
        c.create_text(x, h / 2 + 1, anchor="w", tags="ui", fill=dim,
                      font=(fam, max(7, size - 1)),
                      text=f"v{self.cfg.version}  ·  {t['label']}  ·  {t['hint']}")

        # 方案色卡
        keys = theme.scheme_keys()
        cw, ch, gap = theme.px(22), theme.px(14), theme.px(6)
        total = len(keys) * (cw + gap)
        x0 = max(theme.px(300), w - theme.px(18) - total + gap)
        y0 = h / 2 - ch / 2
        c.create_text(x0 - theme.px(12), h / 2, text="方案", anchor="e", tags="ui",
                      font=(fam, max(7, size - 1)), fill=dim)
        for i, key in enumerate(keys):
            s = theme.SCHEMES[key]
            bx0 = x0 + i * (cw + gap)
            gradient.paint_rounded_gradient(c, (bx0, y0, bx0 + cw, y0 + ch), theme.px(4),
                                            (s["accent"], s["accent2"]), tags=(f"chip:{key}", "ui"))
            if key == self.scheme:
                c.create_polygon(gradient.round_points(bx0 - 2, y0 - 2, bx0 + cw + 2, y0 + ch + 2, 6),
                                 smooth=True, splinesteps=16, fill="", outline=s["accent"], width=2,
                                 tags=("ui",))
            c.tag_bind(f"chip:{key}", "<Button-1>", lambda e, k=key: self.apply_scheme(k))
            try:
                c.tag_bind(f"chip:{key}", "<Enter>", lambda e: c.configure(cursor="hand2"))
                c.tag_bind(f"chip:{key}", "<Leave>", lambda e: c.configure(cursor=""))
            except tk.TclError:
                pass
        gradient.paint_rounded_gradient(c, (0, h - 2, w, h), 0, (t["stripe_a"], t["stripe_b"]),
                                        tags=("ui",), orient="horizontal")
        try:
            c.tag_lower("grad")
        except tk.TclError:
            pass

    def _side(self):
        t = self.tokens
        side = ttk.Frame(self.pane)
        self.side_frame = side
        head = ttk.Frame(side)
        head.pack(fill="x", pady=(2, 6))
        ttk.Label(head, text="位置", style="H3.TLabel").pack(side="left")
        gradient.Divider(side, t).pack(fill="x", pady=(0, 6))
        box = ttk.Frame(side)
        box.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(box, columns=("path",), show="tree")
        vsb = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._tree_goto())
        self._sidebar()
        self.pane.add(side, weight=1)

    def _middle(self):
        mid = ttk.Frame(self.pane)
        self.table = Table(mid, on_open=lambda s: self.open_sel(s), on_select=self.on_select,
                           on_menu=self.ctx_menu, tokens=self.tokens, animations=self.animations,
                           icons=self.file_icons)
        self.table.pack(fill="both", expand=True)
        self.log = LogPanel(mid, self.tokens, height=6)
        self.log.pack(fill="x", pady=(6, 0))
        self.pane.add(mid, weight=4)

    def _right_pane(self):
        pv = ttk.Frame(self.pane)
        self.right_nb = ttk.Notebook(pv)
        self.right_nb.pack(fill="both", expand=True)
        prev_tab = ttk.Frame(self.right_nb)
        self.preview = preview.PreviewView(prev_tab, self.tokens)
        self.preview.frame.pack(fill="both", expand=True, padx=6, pady=6)
        self.right_nb.add(prev_tab, text="预览")
        info_tab = ttk.Frame(self.right_nb)
        try:
            from .infopanel import InfoPanel
            self.info = InfoPanel(info_tab, self.tokens, app=self)
            self.info.pack(fill="both", expand=True)
        except Exception as e:
            self.info = None
            ttk.Label(info_tab, text=f"情报面板不可用：{e}", style="Muted.TLabel").pack(padx=10, pady=10)
        self.right_nb.add(info_tab, text="情报")
        self.right_nb.bind("<<NotebookTabChanged>>", self._on_right_tab)
        self.pane.add(pv, weight=2)

    def _on_right_tab(self, _=None):
        if getattr(self, "info", None) is None:
            return
        try:
            idx = self.right_nb.index(self.right_nb.select())
        except tk.TclError:
            return
        if idx == 1 and self.sel():
            self.info.refresh()

    def _tree_goto(self):
        sel = self.tree.selection()
        if sel:
            try:
                values = self.tree.item(sel[0])["values"]
                if values and values[0] in ("__mods__", "__mod__"):
                    self.mods_manager()
                    return
                self.cd(Path(values[0]))
            except (IndexError, KeyError, TypeError):
                pass

    def _sidebar(self):
        tree = self.tree
        tree.delete(*tree.get_children())
        tree.tag_configure("hover", background=self.tokens.get("sel", "#22304f"))
        try:
            from . import mods as modlib
            installed = modlib.discover(include_disabled=True)
        except Exception:
            installed = []
        node = tree.insert("", "end", text=f" 模组（{len(installed)}）",
                           values=("__mods__",), open=False)
        for path, meta in installed:
            tree.insert(node, "end", text=" " + str(meta.get("name") or path.name),
                        values=("__mod__", str(path)))
        mapping = {"主目录": Path.home(), "下载": Path.home() / "Downloads",
                   "桌面": Path.home() / "Desktop", "程序目录": C.Paths.root,
                   "更新包": C.Paths.root / "updates"}
        order = self.cfg.get("ui.sidebar_order") or list(mapping)
        order = [n for n in order if n in mapping] + [n for n in mapping if n not in order]
        for name in order:
            p = mapping[name]
            if p.exists():
                tree.insert("", "end", text=" * " + name,
                            values=(str(p), "__shortcut__", name),
                            image=self.file_icons.photo(name, True, str(p)))
        roots = [Path(d) for d in ("C:\\", "D:\\", "E:\\") if Path(d).exists()] if os.name == "nt" \
            else [Path("/"), Path.home()]
        for r in roots:
            nid = tree.insert("", "end", text=" " + str(r), values=(str(r),), open=False,
                              image=self.file_icons.photo(str(r), True, str(r)))
            try:
                for c in sorted(r.iterdir())[:30]:
                    if c.is_dir():
                        tree.insert(nid, "end", text=" " + c.name, values=(str(c),),
                                    image=self.file_icons.photo(c.name, True, str(c)))
            except OSError:
                pass
        if not getattr(self, "_side_bind", False):
            tree.bind("<Motion>", self._side_hover, add="+")
            tree.bind("<Leave>", lambda e: self._side_hover(None), add="+")
            tree.bind("<Button-3>", self._side_menu, add="+")
            self._side_bind = True

    def _side_hover(self, event):
        iid = self.tree.identify_row(event.y) if event is not None else ""
        old = getattr(self, "_hover_iid", "")
        if iid == old:
            return
        if old:
            tags = [t for t in self.tree.item(old, "tags") if t != "hover"]
            self.tree.item(old, tags=tags)
        self._hover_iid = iid
        if iid:
            tags = list(self.tree.item(iid, "tags"))
            tags.append("hover")
            self.tree.item(iid, tags=tags)

    def _side_menu(self, event):
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        values = self.tree.item(iid, "values")
        if len(values) < 3 or values[1] != "__shortcut__":
            return
        name = values[2]
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="上移", command=lambda: self._move_shortcut(name, -1))
        menu.add_command(label="下移", command=lambda: self._move_shortcut(name, 1))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _move_shortcut(self, name, delta):
        mapping = ["主目录", "下载", "桌面", "程序目录", "更新包"]
        order = self.cfg.get("ui.sidebar_order") or list(mapping)
        order = [n for n in order if n in mapping]
        order += [n for n in mapping if n not in order]
        if name not in order:
            return
        i = order.index(name)
        j = max(0, min(len(order) - 1, i + delta))
        if i == j:
            return
        order.insert(j, order.pop(i))
        self.cfg.set("ui.sidebar_order", order)
        self.cfg.save()
        self._sidebar()
        self.notify("侧栏顺序已更新", kind="ok", ms=1200)

    def _dnd(self):
        try:
            self.table.tv.drop_target_register("DND_Files")
            self.table.tv.dnd_bind("<<Drop>>", self._drop)
        except Exception:
            pass

    def _drop(self, event):
        paths = [Path(p.strip("{}")) for p in event.data.split("\n") if p.strip()]
        self.queue.run(lambda _: fscore.copy(paths, self.cwd), on_done=lambda _: self.refresh(), name="拖拽复制")

    # ---------- 导航 ----------
    def cd(self, path):
        path = Path(path)
        try:
            if not path.is_dir():
                return
        except OSError:
            return
        shot = None
        box = None
        if self.animations:
            try:
                self.update_idletasks()
                if self.table.winfo_ismapped() and self.table.winfo_width() > 50:
                    from PIL import ImageGrab
                    x, y = self.table.winfo_rootx(), self.table.winfo_rooty()
                    w, h = self.table.winfo_width(), self.table.winfo_height()
                    shot = ImageGrab.grab((x, y, x + w, y + h))
                    box = (x, y, w, h)
            except Exception:
                shot = None
        self.cwd = path
        self.path_var.set(str(path))
        self.refresh()
        if shot is not None and box:
            try:
                self._fade_region(shot, *box)
            except Exception:
                pass

    def _fade_region(self, img, x, y, w, h, ms=180):
        """目录切换：旧表格截图淡出，盖住刷新瞬间。"""
        from PIL import ImageTk
        overlay = tk.Toplevel(self)
        overlay.overrideredirect(True)
        overlay.attributes("-topmost", True)
        overlay.geometry(f"{w}x{h}+{x}+{y}")
        photo = ImageTk.PhotoImage(img)
        label = tk.Label(overlay, image=photo, bd=0, highlightthickness=0)
        label.pack()
        overlay._photo = photo
        overlay.attributes("-alpha", 1.0)

        def step(p):
            try:
                overlay.attributes("-alpha", max(0.0, 1.0 - p))
            except tk.TclError:
                pass

        motion.Tween(overlay, ms, step, done=overlay.destroy, easing="in_out_quad").start()

    def refresh(self):
        rows = []
        for it in fscore.list_dir(self.cwd, self.cfg.get("ui.show_hidden")):
            if not isinstance(it, dict):
                it = {"path": it, "name": Path(str(it)).name}
            is_dir = it.get("is_dir")
            if is_dir is None:
                is_dir = not it.get("is_file", True)
            name = it.get("name") or Path(str(it.get("path", ""))).name
            size = it.get("size")
            if size is None:
                size = "-" if is_dir else 0
            rows.append({
                "path": str(it.get("path", "")),
                "name": name,
                "is_dir": is_dir,
                "size": f"{size:,}" if isinstance(size, int) and not is_dir else str(size),
                "type": "文件夹" if is_dir else (Path(name).suffix or "文件"),
                "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(it.get("mtime", 0))),
                "raw": it,
            })
        self.table.set_rows(rows, animate=self.animations)
        self.status.config(text=f"{self.cwd}")
        try:
            self.count.config(text=f"{len(rows)} 项")
        except tk.TclError:
            pass

    def sel(self, paths=None):
        return paths or self.table.selected()

    def on_select(self, paths):
        if len(paths) == 1:
            self.preview.show(paths[0])
            self.status.config(text=f"选中: {paths[0].name}")
            if getattr(self, "info", None) is not None:
                self.info.show(paths[0])

    # ---------- 打开/进入（目录本地跳转） ----------
    def open_sel(self, paths=None):
        """打开文件=外部程序；进入目录=程序内部跳转(cd)，绝不调用资源管理器。"""
        s = self.sel(paths)
        if not s:
            return
        target = s[0]
        if opener.is_dir(target):
            self.cd(target)
            return
        ok = opener.open_file(target, cfg=self.cfg)
        if not ok:
            self.status.config(text=f"无法打开: {target.name}")

    # ---------- 文件操作 ----------
    def new_file(self):
        n = simpledialog.askstring("新建文件", "文件名:", parent=self)
        if n:
            p = fscore.create_file(self.cwd / n)
            self.journal.record("create", path=str(p))
            self.refresh()

    def new_folder(self):
        n = simpledialog.askstring("新建文件夹", "文件夹名:", parent=self)
        if n:
            p = fscore.create_folder(self.cwd / n)
            self.journal.record("create", path=str(p))
            self.refresh()

    def copy(self):
        self.clip = {"op": "copy", "paths": self.sel()}
        self.status.config(text=f"已复制 {len(self.clip['paths'])} 项")
        if self.clip["paths"]:
            self.notify(f"已复制 {len(self.clip['paths'])} 项", kind="ok", ms=1600)

    def cut(self):
        self.clip = {"op": "cut", "paths": self.sel()}
        self.status.config(text=f"已剪切 {len(self.clip['paths'])} 项")
        if self.clip["paths"]:
            self.notify(f"已剪切 {len(self.clip['paths'])} 项", kind="info", ms=1600)

    def paste(self):
        if not self.clip["paths"]:
            return
        if self.clip["op"] == "copy":
            self.queue.run(lambda p: fscore.copy(self.clip["paths"], self.cwd),
                           on_done=lambda _: (self.refresh(),
                                              self.notify("粘贴完成", kind="ok", ms=1500)), name="复制")
        else:
            def job(_):
                m = [(str(p), str(fscore.move([p], self.cwd)[0])) for p in self.clip["paths"]]
                self.journal.record("move", map=m)
                self.clip = {"op": None, "paths": []}
            self.queue.run(job, on_done=lambda _: (self.refresh(),
                                                   self.notify("移动完成", kind="ok", ms=1500)), name="移动")

    def delete(self, paths=None):
        paths = self.sel(paths)
        if not paths:
            return
        if self.cfg.get("ui.confirm_delete") and not messagebox.askyesno(
                "删除", f"删除 {len(paths)} 项？", parent=self):
            return

        def job(_):
            gone = fscore.delete(paths, self.cfg.get("ui.use_recycle_bin"))
            self.journal.record("delete", map=[(str(p), str(p)) for p in gone])
            return gone

        self.queue.run(job, on_done=lambda _: (self.refresh(),
                                               self.notify(f"已删除 {len(paths)} 项", kind="ok", ms=1500)),
                       name="删除")

    def rename(self):
        s = self.sel()
        if not s:
            return
        n = simpledialog.askstring("重命名", "新名称:", initialvalue=s[0].name, parent=self)
        if n:
            tgt = fscore.rename(s[0], n)
            self.journal.record("rename", old=str(s[0]), new=str(tgt))
            self.refresh()

    def open_with(self):
        s = self.sel()
        if s:
            opener.open_with_dialog(self, s[0], self.cfg)

    def reveal(self):
        s = self.sel()
        if s:
            opener.reveal_in_explorer(s[0])

    def undo(self):
        op = self.journal.undo()
        self.refresh()
        self.status.config(text=f"撤销: {op}" if op else "无可撤销操作")

    def toggle_hidden(self):
        self.cfg.set("ui.show_hidden", not self.cfg.get("ui.show_hidden"))
        self.cfg.save()
        self.refresh()

    def toggle_log(self):
        self.log.toggle()

    # ---------- 工具（全部走对话框） ----------
    def _files_for(self):
        return self.sel() or [self.cwd]

    def hash(self):
        D.HashDialog(self, self.tokens, self._files_for(), self.queue)

    def compress(self):
        D.CompressDialog(self, self.tokens, self._files_for(), self.queue)

    def extract(self):
        D.ExtractDialog(self, self.tokens, self._files_for(), self.queue)

    def encrypt(self):
        D.CryptoDialog(self, self.tokens, self._files_for(), "encrypt", self.queue)

    def decrypt(self):
        D.CryptoDialog(self, self.tokens, self._files_for(), "decrypt", self.queue)

    def download(self):
        D.DownloadDialog(self, self.tokens, self.queue)

    def runtime(self):
        D.RuntimeDialog(self, self.tokens, self.queue)

    def don(self):
        D.DonDialog(self, self.tokens, self.sel(), self.queue)

    def _top_window(self, title, size):
        win = tk.Toplevel(self)
        win.title(title)
        try:
            w, h = str(size).lower().split("x")
            size = f"{theme.px(int(w))}x{theme.px(int(h))}"
        except Exception:
            pass
        win.geometry(size)
        win.transient(self)
        win.animations = self.animations
        try:
            win.configure(bg=self.tokens["bg"])
        except tk.TclError:
            pass
        try:
            fluent.window_open(win, fluent.NORMAL, fluent.SLIDE_DIALOG)
        except Exception:
            pass
        win.bind("<Destroy>", lambda e: motion.stop_all(win))
        return win

    def updater(self):
        win = self._top_window("更新管理", "780x540")
        D.UpdaterDialog(win, self.cfg, self.tokens, self.queue).pack(fill="both", expand=True)

    def settings(self):
        win = self._top_window("设置", "740x600")
        D.SettingsDialog(win, self.cfg, self.tokens, self.queue, on_saved=self._after_settings,
                         app=self).pack(fill="both", expand=True)

    def _after_settings(self):
        self.animations = bool(self.cfg.get("ui.animations", True))
        self.anim_ms = int(self.cfg.get("ui.anim_ms", 260) or 0)
        self.tokens = self._prepare(dict(self.tokens))
        self.scheme = theme.resolve(self.cfg.get("ui.scheme") or self.cfg.get("ui.theme"))
        self.apply_scheme(self.scheme, force=True)
        self.refresh()

    def auto_check_update(self):
        pkgs = [p for p in updater.scan(C.Paths.root / self.cfg.get("update.package_dir", "updates"))
                if C.is_newer(f"{p.version};[{p.released}]", f"{self.cfg.version};[{self.cfg.released}]")]
        if pkgs:
            best = max(pkgs, key=lambda p: C.version_key(f"{p.version};[{p.released}]"))
            if messagebox.askyesno("发现更新",
                                   f"NeoTry {best.version} 可用（当前 {self.cfg.version}），打开更新面板？",
                                   parent=self):
                self.updater()

    # ---------- 搜索 / 帮助 ----------
    def search(self):
        q = simpledialog.askstring("搜索", "文件名通配（如 *.log）:", parent=self)
        if not q:
            return

        def job(prog):
            return fscore.search(self.cwd, q)

        def done(hits):
            self.table.set_rows([{"path": str(h), "name": h.name,
                                  "is_dir": h.is_dir(),
                                  "size": "", "type": "文件夹" if h.is_dir() else "", "mtime": ""}
                                 for h in hits])
            self.status.config(text=f"搜索 {q!r}: {len(hits)} 项")

        self.queue.run(job, on_done=done, name="搜索")

    def help(self):
        p = C.Paths.helps / "help.md"
        if p.exists():
            opener.open_file(p, cfg=self.cfg)
        else:
            self.tutorial()

    def open_guide(self):
        """打开「软件/游戏教程」窗口：联网汇总用法/玩法，可导出 md / pptx。"""
        try:
            from .guidedialog import GuideDialog
            GuideDialog(self)
        except Exception as e:
            try:
                self.notify(f"教程窗口不可用：{e}", kind="err", ms=3000)
            except Exception:
                messagebox.showerror("教程", str(e), parent=self)

    def resources(self):
        """资源库：游戏、小说、漫画、动画、电影、音乐与地图/攻略。"""
        try:
            from .extradialogs import ResourceDialog
            name = self.sel()[0].stem if self.sel() else ""
            ResourceDialog(self, query=name)
        except Exception as e:
            self.notify(f"资源库不可用：{e}", kind="err", ms=3000)

    def vault(self):
        try:
            from .extradialogs import VaultDialog
            VaultDialog(self)
        except Exception as e:
            self.notify(f"保险箱不可用：{e}", kind="err", ms=3000)

    def vault_restore(self):
        self.vault()

    def zip_crack(self):
        try:
            from .extradialogs import ZipCrackDialog
            ZipCrackDialog(self)
        except Exception as e:
            self.notify(f"密码恢复不可用：{e}", kind="err", ms=3000)

    def mods_manager(self):
        try:
            from .extradialogs import ModManagerDialog
            ModManagerDialog(self)
        except Exception as e:
            self.notify(f"模组管理不可用：{e}", kind="err", ms=3000)

    def tutorial(self, section=None):
        """打开帮助教程（文字 + 实例 + 动画演示）。"""
        try:
            from .tutorial import TutorialWindow
            TutorialWindow(self, section=section)
        except Exception as e:
            messagebox.showerror("帮助", f"无法打开教程：{e}", parent=self)

    # ------------------------------------------------------------ 插件扩展点
    def register_command(self, name, func, hotkey=None):
        """插件注册命名命令：进命令面板（Ctrl+P），可选绑定快捷键。"""
        self.mod_commands[str(name)] = func
        if hotkey:
            try:
                self.hot.bind_local(f"mod:{name}", hotkey, func)
            except Exception as e:
                self.log.write(f"! 插件快捷键注册失败 {hotkey}: {e}")
        return func

    def add_toolbar_button(self, text, command):
        """插件往工具条第二行追加按钮。"""
        row = getattr(self, "toolbar_row", None)
        if row is None:
            return None
        try:
            btn = ttk.Button(row, text=text, style="Tool.TButton", command=command)
            btn.pack(side="left", padx=2)
            return btn
        except tk.TclError:
            return None

    def don_with(self, script=None, sel=None):
        """.don 面板：可预填脚本内容（教程的"试一试"用）。"""
        D.DonDialog(self, self.tokens, sel or self.sel(), self.queue, script=script)

    def beautify_doc(self):
        """打开美化说明；没有文档时退回方案画廊。"""
        p = C.Paths.helps / "beautify.md"
        if p.exists():
            opener.open_file(p, cfg=self.cfg)
        else:
            self.gallery()

    def donate(self):
        if C.Paths.donate.exists():
            opener.open_file(C.Paths.donate, cfg=self.cfg)

    def about(self):
        info = runtime.self_repair()
        messagebox.showinfo("关于", f"{C.APP} {self.cfg.version} [{self.cfg.released}]\n"
                                    f"方案: {self.tokens['label']}\n"
                                    f"Python {info['python']}\n插件: {', '.join(self.mods) or '无'}", parent=self)

    # ---------- 右键 / 快捷键 / 命令面板 ----------
    def ctx_menu(self, event):
        m = tk.Menu(self, **self._menu_opts())
        for t, c in (("打开/进入", self.open_sel), ("打开方式…", self.open_with), ("重命名", self.rename),
                     ("复制", self.copy), ("剪切", self.cut), ("粘贴", self.paste),
                     ("删除", self.delete), ("哈希/比对", self.hash), ("压缩", self.compress),
                     ("解压", self.extract), ("加密", self.encrypt), ("解密", self.decrypt),
                     ("在资源管理器显示", self.reveal)):
            m.add_command(label=t, command=c)
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                m.grab_release()
            except tk.TclError:
                pass

    def _hotkeys(self):
        self.hot.bind_all(self.cfg.get("hotkeys", {}), {
            "new_file": self.new_file, "new_folder": self.new_folder, "rename": self.rename,
            "delete": self.delete, "copy": self.copy, "cut": self.cut, "paste": self.paste,
            "open": self.open_sel, "open_with": self.open_with, "refresh": self.refresh,
            "search": self.search, "hash": self.hash, "compress": self.compress,
            "extract": self.extract, "encrypt": self.encrypt, "decrypt": self.decrypt,
            "toggle_theme": self.toggle_theme, "palette": self.palette,
            "preview": lambda: self.preview.show(self.sel()[0]) if self.sel() else None})
        self.bind("<Control-Z>", lambda e: self.undo())
        self.bind("<Control-P>", lambda e: self.palette())
        self.bind("<Control-Shift-T>", lambda e: self.cycle_scheme())
        self.bind("<F1>", lambda e: self.tutorial())
        self.bind("<Control-b>", lambda e: self.toggle_sidebar())

    def palette(self):
        t = self.tokens
        win = tk.Toplevel(self)
        win.title("命令面板 (Ctrl+P)")
        win.transient(self)
        win.animations = self.animations
        try:
            win.configure(bg=t["bg"])
        except tk.TclError:
            pass
        try:
            fluent.window_open(win, fluent.QUICK, 8)
        except Exception:
            pass
        gradient.GradientCanvas(win, colors=(t["accent"], t["accent2"]),
                                orient="horizontal", height=3).pack(fill="x")
        e = ttk.Entry(win, width=64)
        e.pack(padx=12, pady=10, fill="x")
        lb = tk.Listbox(win, width=64, height=14, relief="flat", bd=0,
                        bg=t["panel"], fg=t["fg"], selectbackground=t["sel"],
                        selectforeground=t["sel_fg"], highlightthickness=0,
                        activestyle="none")
        lb.pack(padx=12, pady=(0, 12), fill="both", expand=True)
        cmds = [("新建文件", self.new_file), ("新建文件夹", self.new_folder), ("刷新", self.refresh),
                ("复制", self.copy), ("粘贴", self.paste), ("删除", self.delete), ("重命名", self.rename),
                ("哈希比对", self.hash), ("压缩", self.compress), ("解压", self.extract),
                ("加密", self.encrypt), ("解密", self.decrypt), ("下载/爬取", self.download),
                ("运行库体检", self.runtime), ("执行 .don", self.don), ("更新管理", self.updater),
                ("设置", self.settings), ("美化方案", self.gallery), ("切换主题", self.toggle_theme),
                ("下一个方案", self.cycle_scheme), ("帮助教程", self.tutorial), ("帮助", self.help),
                ("捐助支持", self.donate)]
        cmds += [(name, func) for name, func in getattr(self, "mod_commands", {}).items()]

        def fill(f=""):
            lb.delete(0, "end")
            for n, _ in cmds:
                if f.lower() in n.lower():
                    lb.insert("end", n)

        e.bind("<KeyRelease>", lambda ev: fill(e.get()))

        def run(_=None):
            if lb.curselection():
                name = lb.get(lb.curselection()[0])
                win.destroy()
                next(c for n, c in cmds if n == name)()

        lb.bind("<Double-1>", run)
        e.bind("<Return>", run)
        fill()
        e.focus_set()

    def _load_mods(self):
        loaded = []
        if C.Paths.mods.exists():
            for f in sorted(C.Paths.mods.glob("*.py")):
                if f.name.startswith("_"):
                    continue
                try:
                    mod = __import__(f"mods.{f.stem}", fromlist=["register"])
                    mod.register(self)
                    loaded.append(f.stem)
                except Exception as e:
                    self.log.write(f"插件失败 {f.name}: {e}")
        return loaded

    def on_close(self):
        if getattr(self, "_closing", False):
            return
        self._closing = True
        try:
            self.hot.unbind_all()
        except Exception:
            pass
        self.cfg.save()
        if getattr(self, "_ball", None) is not None:
            try:
                self._ball.destroy()
            except Exception:
                pass
            self._ball = None
        motion.stop_all(self)
        if self.animations:
            try:
                fluent.window_close(self, fluent.QUICK, destroy=True)
                return
            except Exception:
                pass
        self.destroy()
