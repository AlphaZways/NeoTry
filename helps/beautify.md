# NeoTry 界面美化说明（v1.9.1.0）

本次改造只动界面层，业务逻辑（文件操作、更新、加密、下载、插件）保持原样。

## 1. 七套美化方案

| key | 名称 | 类型 | 说明 |
|-----|------|------|------|
| `midnight` | 深空蓝 | 深色 | 默认方案，深邃海军蓝 + 蓝紫渐变 |
| `graphite` | 石墨灰 | 深色 | 中性灰调，青蓝点缀 |
| `obsidian` | 曜石金 | 深色 | 近黑暖调，香槟金 |
| `neon` | 霓虹夜 | 深色 | 紫夜霓虹，洋红 / 青 |
| `porcelain` | 瓷白 | 浅色 | 冷调纯白，科技蓝 |
| `latte` | 拿铁米 | 浅色 | 暖米底色，陶土橙 |
| `sakura` | 樱雾 | 浅色 | 樱粉薄雾，玫紫渐变 |

兼容旧配置：`ui.theme` 的 `dark` → `midnight`，`light` → `porcelain`。

## 2. 三种切换方式

- **顶部色卡**：主窗口右上角 7 个小色块，点一下立即切换（带颜色过渡）；
- **快捷键**：`Ctrl+T` 深/浅互换；`Ctrl+Shift+T` 轮换到下一套方案；
- **菜单**：查看 → 美化方案…（卡片式画廊）/ 切换深浅色 / 下一个方案。

强调色可以脱离方案单独设置：设置 → 外观 → 强调色，或 `ui.accent` 填 `auto`（跟随方案）
或任意 `#rrggbb`。改强调色后，选中色、渐变、按钮、进度条会一起重算。

## 3. 色度优化（自动对比度校正）

`libs/color.py` 提供颜色运算与 WCAG 对比度工具；`libs/theme.py` 生成令牌时做了三件事：

1. 文字色自动校正：正文 ≥ 7:1、次级 ≥ 4.5:1、弱化 ≥ 3.2:1（`color.fit_contrast`）；
2. 选中行文字按实际选中底色重新取色，不会出现"深字压深蓝"；
3. 过渡动画每一帧都重新校正文字色，深色↔浅色切换过程中不会出现灰字压灰底。

`python -c "from libs import theme; import json; print(json.dumps(theme.audit(), indent=2))"`
可以打印全部方案的实测对比度。

## 4. 渐变色彩

Tk Canvas 没有 alpha、也不支持渐变填充，`libs/gradient.py` 的做法是逐行（或逐列）画色带：

- 小控件逐像素填充，圆角用逐行内缩量精确裁出真实圆角（胶囊按钮、方案色卡、卡片头图）；
- 超长区域（状态条、窗口背景）自动合并色带（最多 220 条），避免上千图元拖慢动画。

用武之地：顶部英雄区背景、底部状态条、胶囊按钮、方案色卡、画廊卡片头图、
命令面板顶部细线、设置页色卡。

## 5. 窗口动画

`libs/motion.py` 是手写补间（`after()` 驱动，无第三方依赖）：

- 主窗口启动淡入 + 16px 上浮；关闭时淡出；
- 对话框（设置、更新、工具面板、命令面板）淡入 + 轻微滑动；
- 主题切换是逐帧颜色插值（默认 260ms），而非常见的"硬切"；
- 胶囊按钮悬停 120ms 颜色渐变。

全部动画异常都会被吞掉，不会影响功能；`ui.animations=false` 可整套关闭，
`ui.anim_ms` 可调过渡时长（设置 → 外观 可改）。

## 6. 代码结构

```
libs/color.py     颜色运算 / 对比度 / 渐变取色（纯计算，可在无显示环境导入）
libs/theme.py     7 套方案 + 令牌生成 + ttk 深度定制 + 过渡动画
libs/motion.py    补间 / 缓动 / 窗口淡入淡出
libs/gradient.py  圆角渐变绘制 / 渐变背景 / 胶囊按钮 / 方案色卡
libs/gallery.py   方案画廊（卡片预览 + 强调色预设）
libs/theme.py     另外提供 audit() 自检对比度
tools/ui_smoke.py 无人工介入的 UI 冒烟测试（全量冒烟测试）
tools/ui_shot.py  截图工具（主窗口 / 画廊 / 任意对话框）
```

## 7. 新增 / 变更的配置项（iconfig.con → ui）

```json
"ui": {
  "theme": "dark",        // 兼容旧字段，始终同步为方案类型
  "scheme": "midnight",   // 当前方案
  "accent": "auto",       // auto = 跟随方案，或 #rrggbb
  "animations": true,     // 窗口动画总开关
  "anim_ms": 260,         // 主题过渡时长
  "font_family": "Microsoft YaHei UI",
  "font_size": 10
}
```

## 8. 自测

```
python -m compileall -q main.py libs
python tools/ui_smoke.py          # 全量冒烟测试：配色可读性 / 渐变 / 表格 / 动画 / 主窗口
python main.py --list-schemes     # 命令行列出方案
python main.py --scheme sakura    # 以指定方案启动
python main.py --no-anim          # 关闭动画启动
python tools/ui_shot.py sakura .cache/x.png --gallery
```

## 9. Windows 11 动效与帮助教程（v1.2）

- `libs/fluent.py`：Fluent 2 动效令牌（120/167/250/333ms 与三条贝塞尔）、窗口进入退出、右下角通知、忙碌环、平滑滚动、展开收起；
- 帮助教程：`F1` 或菜单「帮助 / 教程」打开，7 章图文 + 可播放的动画演示 + 一键生成 mod/.don 示例，内容源在 `libs/tutorial_content.py`，`python tools/gen_help.py` 生成 `helps/help.md`。

## 10. 布局重构 / 窗口边框 / 文件情报（v1.3）

- 布局：左侧竖排工具栏（工具 / 获取 / 系统 / 更多 四组），工具栏不再堆两行按钮；
  原生菜单栏改为工具栏左侧的弹出菜单（`Menu.TButton`），颜色跟随主题，避免 Win11 上白色系统菜单条；
- 边框：`libs/winfx.py` 用 DWM 属性设置深色标题栏、圆角、主题色描边，保留系统贴边/最大化行为；
- 情报：`libs/webinfo.py`（本地元数据 + 内置 KB + 联网检索 + 7 天缓存）与 `libs/infopanel.py`
  （右侧「预览 / 情报」双页），选中文件自动获取官网、运行库与用法；
- 按钮宽度：ttk clam 主题的 `-width -11` 会把按钮撑到 95px，主题里统一设成 `width=0` 用自然宽度。

## 11. 图标 / 捐赠页 / 便携版（v1.4）

- 图标：`python tools/make_icon.py` 生成 `neo.icon`（16~256 多尺寸 ICO，圆角渐变 + 几何 N + 加号徽标）
  与 `helps/icon.png`；窗口用 `iconbitmap` 应用，便携版 exe 用 `/win32icon` 嵌入。
- 捐赠页：`donate.html`，¥1 / ¥10 两档、微信/支付宝切换、复制金额，纯静态零外链；
  收款码图片 `donate-wechat.png` / `donate-alipay.png` 放进同目录即自动显示，否则显示占位提示。
- 便携版：`python tools/build_portable.py` 把 Python 运行时（含 tkinter/Tcl、Pillow 等）
  复制进 `dist/NeoTry-portable/runtime`，应用文件平铺，并用系统 `csc` 编译约 50KB 的启动器
  `NeoTry.exe`（只调用 `runtime\pythonw.exe main.py`，不编译主程序源码）。

## 12. 安装包 / 性能 / DPI（v1.5）

- **安装包**：`tools/installer.cs`（WinForms + 内嵌 `payload.zip`）+ `tools/build_installer.py`。
  支持 `/S /D=路径 /NOLAUNCH` 静默安装；安装后写卸载项、创建开始菜单与桌面快捷方式。
- **性能**：预览不再在每次选中时计算 sha256（隐藏的大头）；表格悬停/选中改为增量打标签
  （O(1)，原来每次悬停全表重刷）；大目录跳过错落动画；情报面板按（路径, 大小, 时间）内存缓存，
  目录不再发起联网请求。实测：连续选中 50 次 643ms → 257ms，悬停 100 次 0.8ms。
- **DPI**：`libs/dpi.py` 开启 Per-Monitor V2，按真实 DPI 缩放 ttk 间距、行高、滚动条与窗口尺寸；
  `NEOTRY_UI_SCALE` 可手动覆盖（例如 `1.5`）。窗口尺寸会按屏幕自动收敛，避免小屏溢出。
- **像素**：统一 8/12 间距、表格行高 30、滚动条 12px、分隔线 1px；捐赠入口加入左侧工具栏与命令面板。

## 13. 文件类型图标（v1.6）

- `tools/make_fileicons.py` 生成 20 类图标（folder / drive / text / code / config / image /
  archive / exe / binary / audio / video / pdf / doc / sheet / slide / font / script / link /
  unknown），每类 8 个尺寸（16~128），输出到 `assets/icons/`。
- 风格与主图标一致：圆角渐变方块 + 白色几何字形，母版 256px 缩放，16px 下仍可辨认。
- `libs/icons.py`：扩展名 → 类别映射 + PhotoImage 缓存 + 按 DPI 选尺寸（100% 用 20px，150% 用 32px）；
  表格行与左侧位置栏都带图标，目录用文件夹、盘符用磁盘图标；文件名前的 `[+]` 前缀已移除。

## 14. 任务栏图标与夸克式悬浮球（v1.7）

- **任务栏图标**：`main.py` 启动前设置 AppUserModelID（`NeoTry.FileManager`），
  `winfx.set_window_icon()` 用 `LoadImageW + WM_SETICON` 同时设置 32/16 大小图标，
  任务栏、Alt+Tab、窗口标题栏统一为 N+ 图标。
- **悬浮球**（`libs/ball.py`）：`overrideredirect + WS_EX_LAYERED + UpdateLayeredWindow`
  实现逐像素透明的圆形小窗（含阴影、高光描边），可拖动、悬停放大、按下缩小；
  单击触发恢复动画。非 Windows 或分层失败时退回 `-transparentcolor` 方案。
- **动画**：球出现 0.55→1 倍 + 淡入（out_back，240ms）、消失缩到 0.6 + 淡出（150ms）、
  悬停 1.07 倍（140ms）、按下 0.94（90ms）；恢复时主窗口从球心 6 倍小窗放大到原尺寸并淡入（260ms）。
- 注意：分层窗口不能用 Tk 的 `-alpha`（会与 UpdateLayeredWindow 冲突），淡入淡出通过
  `BLENDFUNCTION.SourceConstantAlpha` 实现。

## 15. 动画流畅性修复（v1.7.1）

- **换肤改为交叉淡入**：先抓一张当前窗口画面，瞬间应用新主题，再用无边框覆盖层
  把旧画面淡出（只改透明度）。原来逐帧重建全部 ttk 样式，1280×820 约 45ms/帧（≈22fps）；
  现在全程 60fps，主窗口只重绘两次。`theme.transition()` 仍保留给脚本/测试使用。
- **表格换肤不再全表重打标签**：标签颜色由 `tag_configure` 自动生效，行上的 tag 名字没变，
  大目录换肤不再 O(n) 卡顿。
- **恢复动画不再逐帧改窗口尺寸**：Tk 每次 resize 都会整窗重排，是恢复动画卡顿的根源；
  改为固定尺寸 + 位置滑入 + 透明度淡入（220ms）。
- **悬浮球按尺寸缓存 DIB**：原来每帧新建 DC/位图并逐像素转换，现在按尺寸复用 GDI 位图、
  缩放图也缓存；实测单帧 1.5ms（最大 2.5ms），可稳定 60fps。

## 16. 安装器加固与代码签名（v1.7.2）

- **路径处理**：不使用 `\\?\` 前缀（旧版 .NET 的 Path 归一化会报“非法字符”），目标路径超过 130 字符时直接提示「路径过长，请换更短目录」；其余情况走普通路径，极端深路径由 PathTooLongException 分支给出同样提示。
- **可选步骤不致命**：开始菜单/桌面快捷方式、卸载注册表项任一失败只记警告，安装仍算成功并写 `install.log`。
- **友好错误**：权限不足 / 路径过长 / 文件被占用分别给出可操作提示，日志位置固定为 `<安装目录>\install.log`。
- **签名**：`certs/NeoTry-CodeSigning.pfx`（密码 neotry）与 `.cer`；用 PowerShell
  `Set-AuthenticodeSignature -TimestampServer http://timestamp.digicert.com -HashAlgorithm SHA256`
  对 `NeoTry.exe` 与安装包签名。自签名证书需要在客户端手动信任根证书，否则链验证为 UnknownError。

## 17. 运行库体检与情报准确性（v1.7.3）

- **体检报错根因**：`runtime.resolve()` 只返回 `exe/imports/missing/python_missing`，
  而对话框读取 `info["python"]` → KeyError。现在 `resolve()` 增加 `python/platform/pefile/note`
  字段，对话框用 `.get()` 兜底；未安装 pefile 时提示“无法分析 DLL 依赖”，而不是静默空结果。
- **情报查询**：`_clean_name()` 去掉版本号、setup、x64、portable 等噪声；优先用 PE 版本资源的
  ProductName 作为检索词；`detect_kb()` 同时匹配文件名、产品名、公司名（覆盖简称/中文名）。
- **官网判定**（`_pick_official`）：
  1. 知识库有官方地址 → confidence = kb；
  2. 厂商关键词按单词边界命中 → vendor（修复 amd64 误命中 amd 的问题）；
  3. 搜索结果按可注册域名匹配产品词 → known/search；匹配不到返回 None，
     面板显示“未确认官网”，文档/图片/音视频类型不判定官网。
- **用法兜底**：知识库用法 > PE 产品名 + 类型说明 > 网络摘要（标注未核实），
  并记录 `usage_source` 供面板展示来源。
- **缓存**：缓存键带算法版本（`ALGO_VERSION`），规则升级后旧结果自动失效。

## 18. 万条官网目录与教程生成（v1.8）

- **目录构建**：`tools/build_kb_catalog.py`（Wikidata）与 `assets/kb/_builder3.py`（DBpedia），
  产物 `assets/kb/catalog.json.gz`（约 1 万条，含中英文名、厂商、官网、软件/游戏类别）。
  DBpedia 有 6.9 万软件、2.9 万游戏带官网，可按需扩大 TARGET。
- **匹配**（`libs/kb.py`）：规范化（去空格/符号/大小写）→ 去 setup/x64 等噪声 → 完全匹配 →
  前缀匹配 → 包含匹配；命中优先级低于内置精编知识库，高于纯搜索。
- **教程**（`libs/guide.py` + `libs/guidedialog.py`）：汇总官网、用法/玩法、在线技巧与参考链接；
  `to_markdown()` 输出结构化 Markdown，`to_pptx()` 调用 `libs/pptx_writer.py` 生成标准 OOXML 演示文稿。
- **PPTX 生成器**：纯标准库（zipfile + XML），15 个部件，PowerPoint/WPS/LibreOffice 可打开；
  无需安装 python-pptx，便携版开箱即用。

## 19. 视频教程与检索关键词（v1.8.1）

- `libs/videos.py`：B 站搜索 API（`x/web-interface/search/type`）解析标题/UP 主/时长/播放量，
  遇限流自动重试 3 次；始终附带 B 站/抖音/YouTube 平台搜索入口。
- `libs/videodialog.py`：视频列表 + 「在线观看 / 下载视频 / 复制链接」；下载优先 yt-dlp
  （`shutil.which` 或 `python -m yt_dlp`），否则保存 `.url` 并打开浏览器。
- `libs/guidedialog.py`：新增「教程关键词」；生成完成后若有视频，自动弹出视频选择框。
- `libs/guide.py`：`collect(..., keywords=)` 把关键词拼入网页与视频检索；Markdown/PPTX 增加视频章节。

## 20. 浏览器唤起修复（v1.8.2）

- 新增 `libs/winopen.py`：Windows 下优先 `os.startfile(url)`（ShellExecute），
  非 Windows 或失败时退回 `webbrowser.open`，并返回 `(ok, err)`。
- 视频教程「▶ 在线观看」「下载失败后打开页面」、情报面板「打开官网」与在线结果链接统一走该入口；
- 仅允许 `http/https`，`javascript:`、`file:` 等一律拒绝；
- 之前 `webbrowser.open` 在 pythonw / 便携版里可能静默失败，现在失败会弹窗提示「复制链接」；
- 冒烟测试新增「外部链接校验」。

## 21. 资源库、保险箱与密码恢复（v1.9）

- `libs/extras.py`：资源分类与平台链接（8 类、30+ 入口），网页结果来自 `webinfo.search_web`；
  `vault_pack/vault_unpack` 用临时 zip + `crypto.encrypt_file` 生成 `.neox`（头部 magic `NEO1`）；
  `crack_zip` 支持字典/暴力枚举 ZipCrypto，AES 加密 ZIP 会明确拒绝。
- `libs/extradialogs.py`：资源库、保险箱、ZIP 密码恢复三个对话框，均复用主线程安全的 `TaskQueue`。
- `libs/winopen.py` 升级：ShellExecuteW → startfile → 注册表默认浏览器 → rundll32 → cmd start → webbrowser，
  任一步成功即返回，失败给出原因。
- 菜单：工具 → 资源库 / 加密文件夹为未知文件 / 恢复 .neox / 压缩包密码恢复；教程窗口加「资源库」。

## 22. 模组框架与六款模组（v1.9.1）

- `libs/mods.py`：discover → importlib 加载 `main.py` → `install(api)`；`ModAPI` 暴露
  add_menu / add_toolbar / notify / open_url / selected / data_dir / resource_dialog。
- 主窗口在 `after(500)` 调用 `_load_plugin_mods()`；失败只写日志。
- `mods/` 内置六款：office（LibreOffice/PPT 素材）、minecraft（版本/教程/整合包/MC 百科）、
  pixel（像素画板）、pomodoro（番茄钟）、colorpick（取色器）、notes（便签墙）。
- 分发：`tools/build_news_mods.py` 生成 `news/<id>.mod/`（zip + install.bat）；
  bat 逐目录调用 `:do_install`，支持带空格路径，覆盖便携版、源码、安装版。
- 教程视频 `news/make_mod_tutorial.py` 复用介绍视频的字幕/配音/渲染管线。

## 23. 模组与浏览器修复（v1.9.1 补丁）

- `winopen.open_url`：注册表默认浏览器 exe 优先，解决部分机器 ShellExecute 静默无窗口；
  记录 LAST_METHOD 便于诊断。
- `ModAPI.data_dir`：改用 `%LOCALAPPDATA%\NeoTry\mod_data`，失败回落临时目录。
- 取色器 filetypes 元组化，图片打开异常弹窗；便签保存失败提示并在关闭窗口时落盘。
- MC 模组：BMCLAPI/Mojang 双清单；版本下载（`<id>.json` + `client.jar`）；
  Modrinth `/v2/search` 与 `/v2/project/<id>/version` 下载最新文件。
- 资源库：`extras.search_resources` 提升到 12 条网页 + B 站视频，按 URL 去重。
- `ModManagerDialog`：列表、启用/禁用、卸载打包到 `mods/_removed/`。
- `build_news_mods.py`：bat 使用 GBK + CRLF（兼容中文 cmd）。
- SmartScreen：签名有效但证书自签名，需用户确认；附首次运行说明与证书。

## 24. 模组管理与界面动画（v1.9.1 补丁 2）

- **侧栏模组条目**：位置栏顶部新增「模组（N）」，展开列出已安装模组，点击打开模组管理。
- **模组管理修复**：`discover(include_disabled=True)` 可看到禁用项；卸载先把目录改名移出扫描范围，
  再打包到 `mods/_removed/`，最后删除；失败会提示目录被占用。
- **查看介绍**：模组管理新增「查看介绍」，展示 mod.json 字段与 README/介绍.md。
- **侧栏排序**：右键快捷项（主目录/下载/桌面/程序目录/更新包）可上移/下移，顺序存入 `ui.sidebar_order`。
- **动画**：目录切换时抓取表格截图并淡出（`_fade_region`）；侧栏条目悬停高亮。
- **快捷键**：编辑窗口支持「编辑选中」按钮与回车；忽略单独按下的修饰键；保存后立即重绑并提示。
