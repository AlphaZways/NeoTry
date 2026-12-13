# NeoTry 帮助教程

> 本文件由 `tools/gen_help.py` 从 `libs/tutorial_content.py` 生成，与程序内「帮助 / 教程」内容一致。

## 目录

- [1 · 快速开始](#start)
- [2 · 外观与动画](#appearance)
- [3 · 快捷键总表](#keys)
- [4 · mod 编程](#mods)
- [5 · .don 文件编程](#don)
- [6 · 动画指南](#motion)
- [7 · 文件情报（联网）](#intel)
- [8 · 排错 FAQ](#faq)

<a id="start"></a>

## 1 · 快速开始

*界面分区、导航、文件操作、搜索与预览*

NeoTry 是一个纯 Python + Tk 的双栏文件管理器：左边定位，中间操作，右边预览。整个程序不需要联网、不需要安装第三方库即可运行（压缩/7z/回收站等高级功能会在缺少依赖时自动降级）。

## 界面分区

| 区域 | 作用 |
|---|---|
| 标题栏 | Win11 原生边框：深色标题栏、圆角、主题色描边；贴边/最小化等系统行为不变 |
| 顶部品牌条 | 品牌、版本、当前方案；右侧 7 个色卡点一下即换肤 |
| 菜单与文件操作 | 文件/编辑/查看/工具/帮助（弹出菜单，颜色跟随主题）+ 新建、文件夹、复制、剪切、粘贴、删除、重命名 + 搜索、侧栏 |
| 左侧工具栏 | 所有特殊功能集中在这里：哈希、压缩、解压、加密、解密 ｜ 下载、情报、官网 ｜ 运行库、.don、更新 ｜ 主题、美化、帮助、捐助、设置 |
| 路径栏 | ↑ 上级、刷新、地址输入框、转到 |
| 中间文件表 | 名称（带类型图标）、大小、类型、修改时间；点表头排序，双击打开 |
| 右侧预览 / 情报 | 预览：文本、图片、十六进制、目录清单、媒体信息；情报：官网、运行库、用法（自动联网获取） |
| 底部 | 日志面板（按级别着色）、项目数、忙碌环 |

> **说明**：分发方式：dist/NeoTry-portable 可直接运行（内置 Python）；dist/NeoTry-setup-x.y.z.exe 是安装包，运行后会解压到目标目录并创建开始菜单/桌面快捷方式。

## 导航

1. 双击文件：用系统默认程序打开；双击文件夹：在程序内部进入（不会弹资源管理器）
2. 点「↑」回到上级目录，或直接在路径栏输入地址后点「转到」
3. 左侧树里点任意节点直接跳转；「* 主目录」「* 下载」等是固定快捷入口
4. 左侧工具栏点一下就是执行对应功能（哈希、压缩、情报……），不再是满屏按钮
5. Ctrl+B 收起/展开「位置」侧栏，窗口窄时腾出空间给文件表
6. 从资源管理器把文件拖进文件表＝复制到当前目录（需要 tkdnd 支持）

> **说明**：所有目录跳转都在程序内部完成，路径栏显示的永远是当前真实路径。

## 文件操作

| 快捷键 | 功能 |
|---|---|
| `Ctrl+N` | 新建文件 |
| `Ctrl+Shift+N` | 新建文件夹 |
| `F2` | 重命名 |
| `Delete` | 删除（默认进回收站，可在设置里改） |
| `Ctrl+C / Ctrl+X / Ctrl+V` | 复制 / 剪切 / 粘贴 |
| `Ctrl+Z` | 撤销上一步（本次会话内，最多 50 步） |
| `Enter` | 打开文件 / 进入目录 |
| `Ctrl+Enter` | 打开方式… |

> **注意**：删除默认走系统回收站；如果缺少 send2trash 依赖会退化为直接删除，请在设置里确认「删除前确认」已开启。

## 搜索与命令面板

- Ctrl+F 搜索：支持通配符 * ?，例如 *.log、*.do?，会递归搜索当前目录
- Ctrl+P 命令面板：输入关键字过滤，回车执行；插件注册的命令也会出现在这里
- F1 或菜单「帮助 / 教程」打开本教程

## 预览

- 单击选中即预览：文本（自动识别 UTF-8/GBK 等编码）、图片（需 Pillow）、十六进制、目录清单
- 媒体文件会尝试调用 ffprobe 读取时长/码率，没有 ffprobe 时只显示基础信息
- Ctrl+Q 重新预览当前选中项

## 工具菜单一览

| 工具 | 能做什么 |
|---|---|
| 哈希 / 官方值比对 | 计算 md5 / sha256，可与官方 JSON 比对并导出报告 |
| 压缩 / 解压 | zip、tar.*、7z（7z 需 py7zr），支持密码 |
| 加密 / 解密 | PBKDF2 派生密钥 + 认证加密，支持整目录 |
| 下载 / 爬取 | 单文件下载（可校验 sha256）、页面抓取、搜索引擎 |
| 运行库体检 | 检查 Python 模块与 DLL 依赖，可一键 pip 安装缺失模块 |
| 执行 .don 脚本 | 内置批处理语言，见第 5 节 |
| 更新管理 | 扫描 updates/ 下的更新包、安装、回滚、开发打包 |
| 设置 | 外观、打开方式、快捷键、更新、网络、安全、插件 |

## 日志与撤销

- 底部日志记录每个后台任务的开始（▶）、完成（✓）与失败（✗），失败时还会弹通知
- 撤销栈只覆盖本程序发起的操作，程序关闭后清空
- 「查看 → 日志面板」可以收起/展开日志，带高度动画

<a id="appearance"></a>

## 2 · 外观与动画

*七套配色、渐变、Windows 11 动效清单*

## 七套配色方案

| 方案 | 类型 | 特点 |
|---|---|---|
| 深空蓝 midnight | 深色 | 默认，海军蓝底 + 蓝紫渐变 |
| 石墨灰 graphite | 深色 | 中性灰，青蓝点缀 |
| 曜石金 obsidian | 深色 | 近黑暖调，香槟金 |
| 霓虹夜 neon | 深色 | 紫夜霓虹，洋红/青 |
| 瓷白 porcelain | 浅色 | 冷调白 + 科技蓝 |
| 拿铁米 latte | 浅色 | 暖米底 + 陶土橙 |
| 樱雾 sakura | 浅色 | 樱粉薄雾 + 玫紫 |

## 怎么切换

- 点主窗口右上角的 7 个色卡（悬停有描边，当前方案带外圈）
- Ctrl+T 深/浅互换；Ctrl+Shift+T 轮换下一套方案
- 菜单「查看 → 美化方案…」打开卡片画廊，可一次比较全部方案
- 设置 → 外观：色卡 + 强调色 + 字号 + 动画开关，改完点「立即应用样式」可先预览
- 命令行：python main.py --scheme sakura，或 --list-schemes 查看全部

## 强调色

强调色可以脱离方案单独设置：ui.accent 填 auto 表示跟随方案，填 #rrggbb 则全局生效。改完之后选中色、渐变、按钮、进度环、通知条都会一起重新计算，并自动保证文字对比度。

## 窗口边框

主窗口用 Windows 11 的 DWM 原生属性做边框美化：深色模式标题栏、圆角、主题色描边。因为保留的是系统原生边框，贴边、最大化、Win+方向键这些行为完全不变；切换深/浅色方案时标题栏会立刻跟着变。非 Windows 或不支持的系统自动跳过，不影响使用。

## 最小化悬浮球

在「查看 → 最小化到悬浮球」（默认开启）下，最小化窗口会收起主界面，在右下角出现一个圆形悬浮球：逐像素透明、带阴影、可拖动；单击它，主窗口会从球心放大并淡入恢复。任务栏与 Alt+Tab 始终使用 N+ 图标。

## Windows 11 动效清单

| 动画 | 时长 | 缓动 | 触发点 |
|---|---|---|---|
| 窗口进入 | 250ms | enter | 程序启动：淡入 + 上滑 24px |
| 窗口退出 | 167ms | exit | 关闭主窗口：快速淡出 |
| 对话框进入 | 250ms | enter | 设置/更新/工具面板/画廊：淡入 + 上滑 12px |
| 通知滑入 | 167ms | enter | 复制、删除、任务失败等：从右侧滑入 |
| 通知滑出 | 160ms | exit | 停留 2.6 秒后自动消失（悬停暂停） |
| 列表错落 | 18ms/批 | — | 切换目录刷新文件表：分 5 批出现 |
| 主题过渡 | 260ms | standard | 换配色方案：逐帧颜色插值 |
| 平滑滚动 | 167ms | standard | 文件表 / 日志 / 预览 / 教程滚轮 |
| 面板展开 | 167ms | standard | 日志面板展开与收起 |
| 按压反馈 | 120ms | exit | 胶囊按钮按下下沉 1px 并加深颜色 |

## 动画开关

- 设置 → 外观 → 取消「启用窗口动画」，或直接改 iconfig.con 里 ui.animations
- ui.anim_ms 控制主题过渡时长（80~800ms），其它动画沿用固定令牌
- 命令行 --no-anim 可临时关闭

> 动画演示：播放：换成下一套方案（260ms 颜色过渡）（请在程序内「帮助 / 教程」中点击播放）

> 动画演示：播放：打开一个带进入动画的小窗口（请在程序内「帮助 / 教程」中点击播放）

## 加一套自己的配色

在 libs/theme.py 的 SCHEMES 里加一项即可，色卡、画廊、命令行会自动收录：

```python
SCHEMES["forest"] = {
    "label": "松林绿", "kind": "dark", "hint": "苔绿底，青竹点缀",
    "bg": "#0f1512", "surface": "#161f1a", "surface2": "#1f2a23",
    "field": "#121a15", "border": "#2a3a30",
    "fg": "#e7f1ea", "sub": "#a6bcae", "muted": "#7d9487",
    "accent": "#4fbf8b", "accent2": "#8fd46a",
    "ok": "#4fbf8b", "warn": "#e8b24a", "err": "#f07178",
}
```

> **技巧**：文字色不需要自己算对比度：theme.tokens() 会自动把 fg/sub/muted 校正到 7:1 / 4.5:1 / 3.2:1。

<a id="keys"></a>

## 3 · 快捷键总表

*默认键位与可以改的位置*

下表是 iconfig.con 里的默认值，可以在「设置 → 快捷键」里双击条目重新录制（Esc 取消）。

| 快捷键 | 功能 |
|---|---|
| Ctrl+N | 新建文件 |
| Ctrl+Shift+N | 新建文件夹 |
| F2 | 重命名 |
| Delete | 删除 |
| Ctrl+C / Ctrl+X / Ctrl+V | 复制 / 剪切 / 粘贴 |
| Enter | 打开或进入 |
| Ctrl+Enter | 打开方式… |
| F5 | 刷新 |
| Ctrl+F | 搜索 |
| Ctrl+Z | 撤销 |
| Ctrl+H | 哈希 / 官方值比对 |
| Ctrl+Shift+C | 压缩 |
| Ctrl+Shift+E | 解压 |
| Ctrl+Shift+L | 加密 |
| Ctrl+Shift+U | 解密 |
| Ctrl+T | 深/浅色互换 |
| Ctrl+Shift+T | 下一套方案 |
| Ctrl+P | 命令面板 |
| Ctrl+Q | 重新预览选中项 |
| F1 | 本教程 |

> **说明**：全局热键默认关闭（security.allow_global_hotkey），开启后即使窗口在后台也能响应，需要系统授权。

<a id="mods"></a>

## 4 · mod 编程

*用 Python 插件扩展界面与命令*

## 加载机制

- 插件放在程序目录的 mods/ 下，扩展名 .py，启动时按文件名排序加载
- 以下划线开头的文件（如 _draft.py）会被跳过
- 每个插件必须提供 register(app)，app 是主窗口实例
- 加载失败不会影响程序启动：错误会写进日志「插件失败 xxx.py: ...」

## 最小插件

```python
# mods/hello.py
from tkinter import messagebox


def register(app):
    app.log.write("hello 插件已加载")

    def hello():
        messagebox.showinfo("Hello", "来自插件", parent=app)

    app.register_command("打个招呼", hello, hotkey="Ctrl+Alt+H")
    app.add_toolbar_button("打招呼", hello)
```

保存后重启程序：工具栏第二行多出「打招呼」按钮，Ctrl+P 里出现「打个招呼」，并且绑定了 Ctrl+Alt+H。

## register(app) 能拿到什么

| 属性 / 方法 | 说明 |
|---|---|
| app.cfg | 配置对象：app.cfg.get('ui.theme') / app.cfg.set(...) / app.cfg.save() |
| app.cwd | 当前目录（pathlib.Path） |
| app.sel() | 当前选中的路径列表（list[Path]） |
| app.refresh() | 刷新文件表 |
| app.cd(path) | 跳转到目录 |
| app.log.write(text) | 写日志面板（支持 ✓ ✗ ▶ ! 前缀着色） |
| app.notify(text, kind='ok') | 右下角通知：kind = info/ok/warn/error |
| app.queue.run(fn, on_done=..., name='任务') | 后台线程执行，完成后自动回主线程 |
| app.tokens | 当前主题颜色令牌，画自绘控件时用 |
| app.register_command(name, func, hotkey=None) | 注册命令（进命令面板，可选绑定快捷键） |
| app.add_toolbar_button(text, command) | 往工具栏第二行加按钮 |
| app.apply_scheme('sakura') | 切换配色方案 |
| app.gallery() / app.settings() / app.tutorial() | 打开画廊 / 设置 / 本教程 |

## libs 里可以直接用的能力

| 模块 | 主要函数 |
|---|---|
| fscore | create_file, create_folder, copy, move, rename, delete, list_dir, search, file_info |
| hasher | hash_file(path, algo), compare(path, expected), report(res) |
| archiver | compress(paths, out, fmt, password=None, level=6), extract(arc, out) |
| crypto | encrypt_path(path, password), decrypt_path(path, password) |
| crawler | download(url, dest, expected_sha256=None), search(query, engine), crawl_files(url, patterns, out) |
| opener | open_file(path, app=None), reveal_in_explorer(path), apps_for(ext) |
| runtime | resolve(exe), ensure_python_modules(auto_install=True) |
| updater | scan(dir), pack(version, released, dist), stage(pkg), rollback(dir) |
| theme / color | tokens(scheme), SCHEMES, mix/contrast/fit_contrast |
| motion / fluent | Tween、window_open、notify、BusyRing、smooth_scroll |

## 实例：一键备份当前目录

完整文件如下（保存为 mods/sample_backup.py 即可；本页底部还提供一键生成按钮）：

```python
# mods/sample_backup.py
# 示例插件：一键把当前目录打成 zip 备份，并注册工具栏按钮 + 快捷键。
from datetime import datetime
from pathlib import Path

from libs import archiver


def register(app):
    """NeoTry 启动时自动调用，app 是主窗口实例。"""

    def backup():
        src = Path(app.cwd)
        out = app.cfg and Path(app.cfg.path).parent / ".backup"
        out.mkdir(parents=True, exist_ok=True)
        zip_path = out / f"{src.name}-{datetime.now():%y%m%d-%H%M%S}.zip"
        # 压缩放在后台线程，避免卡住界面
        app.queue.run(
            lambda prog: archiver.compress([src], zip_path, "zip", level=6),
            on_done=lambda _: (app.notify(f"已备份 {zip_path.name}", kind="ok"),
                               app.log.write(f"备份完成 {zip_path}")),
            name="备份目录",
        )

    app.add_toolbar_button("备份", backup)
    app.register_command("备份当前目录", backup, hotkey="Ctrl+Shift+B")
    app.log.write("示例插件已加载：工具栏「备份」/ Ctrl+Shift+B")
```

## 实例：批量编号重命名

```python
# mods/batch_rename.py
def register(app):
    def run():
        sel = app.sel()
        if not sel:
            app.notify("先选中要重命名的文件", kind="warn")
            return
        for i, p in enumerate(sel, 1):
            target = p.with_name(f"{p.stem}_{i:02d}{p.suffix}")
            p.rename(target)
            app.journal.record("rename", old=str(p), new=str(target))
        app.refresh()
        app.notify(f"已重命名 {len(sel)} 个文件", kind="ok")

    app.register_command("批量编号重命名", run, hotkey="Ctrl+Alt+R")
```

> **注意**：重命名前请确认没有同名文件；fscore.rename() 会自动加 (1) 后缀，但批量脚本自己拼名字时不会。

## 实例：在状态栏旁边加一个只读统计

```python
# mods/stats.py
def register(app):
    def stats():
        rows = app.table._rows          # 当前文件表数据
        files = [r for r in rows if r.get("type") != "文件夹"]
        size = sum(int(str(r.get("size", "0")).replace(",", "") or 0) for r in files)
        app.notify(f"{len(rows)} 项，其中 {len(files)} 个文件，共 {size:,} 字节", kind="info")

    app.register_command("统计当前目录", stats)
```

## 调试与排错

- 先用 app.log.write() 打日志，看底部日志面板
- 插件在启动时加载，改完要重启程序才生效
- 耗时操作一定放进 app.queue.run()，否则界面会卡住
- 不要在插件里调用 sys.exit 或 mainloop

> 一键操作：生成示例插件到 mods/（请在程序内点击）

> 一键操作：打开 mods 目录（请在程序内点击）

<a id="don"></a>

## 5 · .don 文件编程

*内置批处理语言：语法、示例、运行方式*

.don 是 NeoTry 内置的批处理脚本：一行一条命令，用 # 或 // 注释，所有文件操作都走程序自己的安全层（删除进回收站、复制自动改名）。

## 指令总表

| 命令 | 用法 | 说明 |
|---|---|---|
| SET | SET k = v | 定义变量，后续用 {k} 引用 |
| UNSET | UNSET k | 删除变量 |
| COPY | COPY 源 [目标] | 复制，支持通配；目标是目录 |
| MOVE | MOVE 源 [目标] | 移动 |
| DELETE | DELETE 路径... | 删除（进回收站） |
| RENAME | RENAME 源 新名 | 重命名 |
| MKDIR | MKDIR 路径 | 新建目录 |
| TOUCH | TOUCH 路径 | 新建空文件 |
| HASH | HASH 路径 [md5|sha256] | 算哈希并写日志 |
| ENCRYPT / DECRYPT | ENCRYPT 路径 pass=密码 | 加密 / 解密 |
| COMPRESS | COMPRESS fmt 输出 源... | fmt = zip / tar.gz / tar.bz2 / tar.xz / 7z |
| EXTRACT | EXTRACT 包 [目录] | 解压 |
| OPEN | OPEN 路径 [程序] | 用默认/指定程序打开 |
| RUN | RUN exe [参数...] | 启动外部程序 |
| DOWNLOAD | DOWNLOAD url 保存路径 [sha256] | 下载，可校验 |
| LOG | LOG 文本 | 写一行日志 |
| FOR ... DO | FOR glob DO 命令 | 单行循环，循环内用 @item |
| FOR ... END | FOR glob / 多行 / END | 多行循环 |
| IF EXISTS | IF EXISTS 路径 DO 命令 | 存在则执行 |
| RUNTIME | RUNTIME [包名] | 运行库体检（隐藏命令） |

## 变量与展开

| 写法 | 含义 |
|---|---|
| {name} | 引用 SET 定义的变量 |
| %USERPROFILE% | Windows 环境变量 |
| @appdir | 程序所在目录 |
| @sel | GUI 里当前的第一个选中项 |
| @item | FOR 循环里的当前项 |
| @date | 今天的日期，如 2026-12-12 |
| @time | 当前时间，HHMMSS |
| ~ | 用户主目录 |
| * ? ** | 通配符，** 表示递归 |

## 实例 1：整理下载目录

```don
# 示例：整理下载目录（先预览，再执行）
SET src = ~/Downloads
SET dst = @appdir/.staging/files-@date

MKDIR {dst}
FOR {src}/*.zip DO COPY @item {dst}
FOR {src}/*.exe DO COPY @item {dst}
LOG 归档完成 @date @time
```

## 实例 2：打包备份并记录哈希

```don
# 示例：把当前目录打包备份并记录哈希
SET stamp = @date-@time
SET out = @appdir/.backup/project-{stamp}.zip

COMPRESS zip {out} @appdir/libs @appdir/main.py
HASH {out} sha256
LOG 备份完成 {out}
```

## 实例 3：按日期加密文档

```don
# 示例：按日期加密某个目录里的文档
SET src = @appdir/docs
FOR {src}/*.txt DO ENCRYPT @item pass=换成你的密码
FOR {src}/*.md  DO ENCRYPT @item pass=换成你的密码
LOG 加密完成 @date
```

## 实例 4：下载并校验

```don
# 示例：下载并校验 sha256
SET url = https://example.com/tool.zip
DOWNLOAD {url} ~/Downloads/tool.zip
HASH ~/Downloads/tool.zip sha256
```

## 怎么运行

- GUI：工具 → 执行 .don 脚本，粘贴内容或用「脚本文件」选择文件，点「执行」
- 命令行：python main.py --don 脚本.don
- 脚本执行是同步的；几十个文件以内很快，大量文件建议拆批或改用插件走后台线程

## 坑与注意事项

> **注意**：路径里有空格要用英文引号包起来，例如 COPY "D:/我的 文档/a.txt" ~/tmp。

- 命令大小写不敏感（内部统一转大写）
- 单条命令出错不会中断脚本，最后会统计 ok/fail 并列出 [ERR]
- 相对路径以进程当前目录为准，脚本里建议用 @appdir 或绝对路径
- DELETE 走回收站，误删可以从系统回收站恢复
- 加密命令的密码会出现在脚本文本里，注意不要把脚本提交到公开仓库

> 一键操作：在 GUI 中打开并预填示例（请在程序内点击）

> 一键操作：生成示例脚本到 helps/example.don（请在程序内点击）

<a id="motion"></a>

## 6 · 动画指南

*Windows 11 动效令牌与二次开发*

## 设计原则

- 短：120~333ms，超过 400ms 就会显得拖沓
- 克制：位移不超过 24px，不做弹跳式夸张曲线
- 方向一致：进入用 enter（先快后慢），退出用 exit（先慢后快）
- 可关闭：所有动画都受 ui.animations 控制，关掉后功能完全不受影响

## 令牌

| 令牌 | 时长 | 用途 |
|---|---|---|
| fluent.FAST | 120ms | 按压、悬停 |
| fluent.QUICK | 167ms | 滚动、列表、通知 |
| fluent.NORMAL | 250ms | 窗口/对话框进入、面板展开 |
| fluent.SLOW | 333ms | 大面积变化 |

缓动是三条三次贝塞尔曲线：fluent_enter(0.1,0.9,0.2,1)、fluent_exit(0.7,0,1,0.5)、fluent_standard(0.8,0,0.2,1)，已注册进 motion.EASINGS，任何 Tween 都能按名字引用。

## 现有实现位置

| 文件 | 内容 |
|---|---|
| libs/motion.py | 补间引擎 Tween、缓动函数、窗口淡入淡出、stop_all |
| libs/fluent.py | Win11 令牌、窗口进入/退出、通知、忙碌环、平滑滚动、展开收起 |
| libs/gradient.py | 渐变绘制、胶囊按钮、方案色卡 |
| libs/theme.py | 主题过渡（逐帧颜色插值） |

## 自己写一个动画

```python
from libs import motion, fluent

# 1) 最简单：把某个值从 0 补间到 1，共 250ms
motion.Tween(widget, fluent.NORMAL, lambda p: widget.configure(width=int(200 * p)),
             easing=fluent.EASE_ENTER).start()

# 2) 窗口进入 / 退出（自带 alpha + 位移）
fluent.window_open(win)                 # 淡入 + 上滑 24px
fluent.window_close(win, destroy=True)  # 快速淡出后销毁

# 3) 平滑滚动一个 Text / Treeview / Canvas
fluent.smooth_scroll(text_widget, units=3)

# 4) 右下角通知
fluent.notify(app, "导出完成", kind="ok", ms=2000)

# 5) 画布内元素滑入（页面切换）
fluent.slide_item(canvas, item_id, dy=24)
```

## 动画清单（与实现对应）

- 启动：fluent.window_open(self, NORMAL, SLIDE)
- 关闭：fluent.window_close(self, QUICK)
- 对话框：FormDialog / _top_window 里调用 window_open(…, SLIDE_DIALOG)
- 通知：fluent.ToastHost + fluent.notify
- 列表错落：widgets.Table.set_rows(rows, animate=True)
- 滚动：fluent.bind_smooth_wheel
- 面板：LogPanel.expand / collapse
- 按压：gradient.PillButton 下沉 1px + 颜色过渡
- 主题：theme.transition（逐帧刷新 ttk 样式）

> 动画演示：播放：右下角通知（滑入 → 停留 → 滑出）（请在程序内「帮助 / 教程」中点击播放）

> 动画演示：播放：列表分 5 批错落出现（请在程序内「帮助 / 教程」中点击播放）

## 性能注意

- 不要在主线程做 >50ms 的工作，否则动画会掉帧（用 app.queue.run）
- 渐变按 220 条色带封顶，逐像素绘制只用于小控件
- 主题过渡每帧会重建 ttk 样式，1280×820 窗口约 45ms/帧，属正常范围
- 动画回调里抛出的异常会被吞掉，但也不要依赖这一点做业务逻辑

<a id="intel"></a>

## 7 · 文件情报（联网）

*选中即查：官网、运行库、用法、在线结果*

右侧「情报」页会在选中文件后自动汇总三层信息：本地元数据、内置知识库、联网检索结果。不用手动搜索，也不会上传文件内容。

| 层 | 内容 | 需要网络 |
|---|---|---|
| 本地 | 大小、时间、sha256、PE 版本资源、DLL 依赖 | 否 |
| 知识库 | 常见运行库/软件的官方入口、下载地址、运行库、用法 | 否（内置） |
| 联网 | 搜索引擎结果、候选官网、摘要（补充知识库没有的软件） | 是 |

## 怎么用

- 选中文件后右侧切到「情报」，自动开始，一般 1~3 秒
- 左侧工具栏点「情报」：切到情报页并刷新
- 左侧工具栏点「官网」：直接打开识别到的官方页面（知识库优先）
- 「重新获取」忽略缓存再查一次；「复制摘要」把关键信息复制到剪贴板
- 结果里的链接可以点开；运行库区块带「运行库体检」按钮

## 内置知识库覆盖

| 文件特征 | 识别为 |
|---|---|
| vc_redist / vcredist | Visual C++ 运行库（官方下载 + 安装说明） |
| dotnet-runtime / windowsdesktop-runtime | .NET 运行时 |
| python-3.x | Python 解释器 |
| 7z / 7zip | 7-Zip |
| git / node / jdk / jre | Git / Node.js / Java |
| directx / dxwebsetup | DirectX 9.0c 组件 |
| chrome / firefox / edge | 浏览器安装包 |

> **说明**：知识库在 libs/webinfo.py 的 KB 里，加一条就是一个 dict，离线也能命中。

## 离线与缓存

- 断网时只显示本地信息 + 知识库，并明确标注「离线」
- 联网结果按 sha256 缓存 7 天，同一文件第二次打开是秒开
- 缓存在 .cache/webinfo/ 下，断网时回退旧缓存并标记「可能过期」

> **注意**：联网检索只发送文件名（例如“vc_redist.x64.exe 官网 下载 使用方法”），不会上传文件内容或哈希；哈希只在本地做缓存键。

## 和运行库体检的分工

情报页回答「这个文件要什么运行库、去哪装」；运行库体检回答「本机缺什么、DLL 能不能加载」。先用情报找官方入口，再用体检确认缺哪些组件。

> 一键操作：打开运行库体检（请在程序内点击）

> 一键操作：对当前选中文件取情报（请在程序内点击）

<a id="faq"></a>

## 8 · 排错 FAQ

*常见问题与定位方法*

### 双击 main.py 一闪而过

用 neotry.bat 启动，或在命令行运行 python main.py，看完整 traceback。常见原因：缺少 tkinter（安装时未勾选 tcl/tk）或 Python 版本低于 3.10。

### 界面是空白的 / 文字看不清

打开「设置 → 外观」切一次方案，再点「立即应用样式」。如果自定义了 ui.accent，请填 auto 或合法的 #rrggbb。

### 插件没生效

确认文件在 mods/ 下、扩展名 .py、没有以下划线开头、def register(app) 拼写正确。重启程序后在日志里搜「插件失败」。

### .don 脚本报 [ERR]

看方括号后的原始行和异常信息：多半是路径含空格没加引号、通配符没匹配到文件、或者目标目录不存在。先用 LOG 打印关键变量确认展开结果。

### 删除的文件去哪了

默认进系统回收站（需要 send2trash）。如果没有该依赖，删除是永久的——请务必保留「删除前确认」。

### 更新包不被识别

更新包必须是合法的 zip，且元数据版本号高于当前版本。在「工具 → 更新管理 → 扫描」里能看到识别结果与「可更新/不高于当前」状态。

### 中文乱码

程序内部统一 UTF-8。如果外部打开的 .md/.txt 是 GBK，预览会自动尝试多种编码；命令行里运行 main.py 建议设置 PYTHONIOENCODING=utf-8。

### 情报页一直显示离线

先确认系统能访问 bing.com；企业网络或代理环境可在「设置 → 网络」里填代理。离线时情报页仍显示本地信息与内置知识库，不影响其他功能。

### 情报识别不出我的文件

把文件名改成包含厂商/产品关键词（如 vcredist、python-3.12），或在 libs/webinfo.py 的 KB 里加一条；联网模式下还会用搜索结果兜底。

### 标题栏没有变深色 / 没有圆角

需要 Windows 11；Win10 只支持深色标题栏。若仍无变化，检查系统「设置 → 个性化 → 颜色」里的透明效果是否开启。

---

还有问题？用「帮助 → 关于」查看版本与插件列表，把日志面板里 ✗ 开头的行一起贴出来。
