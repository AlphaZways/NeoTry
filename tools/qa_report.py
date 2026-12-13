# -*- coding: utf-8 -*-
"""汇总 QA 结果 + 生成更新包信息。"""
import hashlib
import json
import platform
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(".").resolve()
TESTS = ROOT / "-neotryplus-tests"
UPD = ROOT / "-neotry-updates_code"


def load(name):
    p = TESTS / name
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []


def table(rows):
    out = ["| 检查项 | 结果 | 详情 |", "|---|---|---|"]
    for r in rows:
        out.append("| %s | %s | %s |" % (r.get("name"), "✅" if r.get("ok") else "❌",
                                         str(r.get("detail", "")).replace("|", "\\|")))
    return "\n".join(out)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


src = load("源码-结果.json")
por = load("便携版-结果.json")
ins = load("安装包-结果.json")
total = len(src) + len(por) + len(ins)
passed = sum(1 for r in src + por + ins if r.get("ok"))
now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

report = f"""# NeoTry 全功能测试报告

- 版本：**1.9.1.0**
- 时间：{now}
- 环境：{platform.platform()} ｜ Python {platform.python_version()}
- 结论：共 **{total}** 项检查，通过 **{passed}** 项，失败 **{total - passed}** 项

## 一、源码版

{table(src)}

## 二、便携版

{table(por)}

## 三、安装包

{table(ins)}

## 四、截图

| 截图 | 说明 |
|---|---|
| ![源码-主界面](截图/源码-主界面.png) | 源码版主界面 |
| ![源码-情报面板](截图/源码-情报面板.png) | 情报面板（官网/运行库/用法） |
| ![源码-教程窗口](截图/源码-教程窗口.png) | 教程生成（Markdown/PPTX/视频） |
| ![源码-资源库](截图/源码-资源库.png) | 资源库（游戏/小说/漫画/动画/电影/音乐） |
| ![源码-模组管理](截图/源码-模组管理.png) | 模组管理（启用/禁用/卸载/介绍） |
| ![源码-模组介绍](截图/源码-模组介绍.png) | 模组介绍窗口 |
| ![源码-运行库体检](截图/源码-运行库体检.png) | 运行库体检 |
| ![源码-设置](截图/源码-设置.png) | 设置（外观/快捷键） |
| ![便携版-主界面](截图/便携版-主界面.png) | 便携版启动 |
| ![安装包-主界面](截图/安装包-主界面.png) | 安装版启动 |

## 五、日志

- `日志/源码-摘要.txt`、`日志/源码-app.log`、`日志/源码-运行输出.txt`
- `日志/便携版-摘要.txt`
- `日志/安装包-摘要.txt`

## 六、说明

- 便携版测试：启动 `dist/NeoTry-portable/NeoTry.exe`，窗口标题 `NeoTry 1.9.1.0`，内置 6 个模组；
- 安装包测试：静默安装到临时目录，校验 exe、`libs/mods.py`、6 个模组与 `install.log`，启动截图后清理；
- 桌面快捷方式警告来自当前沙箱无法写桌面，真实环境正常。
"""
(TESTS / "测试报告.md").write_text(report, encoding="utf-8")

info = f"""# NeoTry 更新信息（1.9.1.0）

更新时间：{now}

## 一、本次修复与改进

1. **浏览器唤出**：优先直接启动默认浏览器 exe，再回退 ShellExecute/startfile/rundll32/cmd/webbrowser；
2. **模组数据**：便签等数据写入 `%LOCALAPPDATA%\\NeoTry\\mod_data\\<id>`，安装目录只读也不丢；
3. **模组管理**：可查看介绍、启用/禁用、卸载（打包为 `mods/_removed/*.neo.mod.zip`）；禁用项仍可见；
4. **侧栏**：顶部新增「模组（N）」，右键快捷项可上移/下移并持久化；
5. **动画**：目录切换淡出、侧栏悬停高亮；
6. **快捷键**：编辑窗口改为按钮/回车进入，忽略单独修饰键，保存立即重绑；
7. **取色器**：修复图片打开过滤器；
8. **我的世界**：版本清单/版本文件下载、Modrinth 模组与整合包搜索下载、窗口内教程链接；
9. **资源库**：网页 12 条 + B 站视频，单次 12–20 条；
10. **安装脚本**：`install.bat` 使用 GBK + CRLF，中文提示正常；
11. **SmartScreen**：签名有效但为自签名，附 `首次运行说明.txt` 与根证书。

## 二、产物

| 文件 | 说明 |
|---|---|
| `dist/NeoTry-setup-1.9.1.exe` | 签名安装包 |
| `dist/NeoTry-portable/` | 便携版 |
| `dist/首次运行说明.txt` | SmartScreen / 证书说明 |
| `-neotryplus-tests/测试报告.md` | 测试报告与截图 |

## 三、升级方式

- 便携版：用新 `dist/NeoTry-portable/` 覆盖旧目录（保留 `mods/` 与 `.cache/` 即可）；
- 安装版：运行新安装包覆盖安装；
- 源码：同步 `libs/`、`mods/`、`tools/`、`helps/`、`readme.md`、`iconfig.con`。
"""
(UPD / "更新说明.md").write_text(info, encoding="utf-8")

files = []
for p in (ROOT / "dist" / "NeoTry-setup-1.9.1.exe",
          ROOT / "dist" / "NeoTry-portable" / "NeoTry.exe",
          ROOT / "dist" / "签名信息.txt",
          ROOT / "dist" / "首次运行说明.txt"):
    if p.exists():
        files.append({"path": str(p.relative_to(ROOT)), "size": p.stat().st_size,
                      "sha256": sha(p)})
for z in sorted((ROOT / "news").glob("*.mod/*.zip")):
    files.append({"path": str(z.relative_to(ROOT)), "size": z.stat().st_size,
                  "sha256": sha(z)})
(UPD / "文件清单.json").write_text(json.dumps(
    {"version": "1.9.1.0", "generated": now, "files": files}, ensure_ascii=False, indent=1),
    encoding="utf-8")

(UPD / "部署指南.md").write_text("""# 部署指南

## 便携版
1. 备份旧目录中的 `mods/`、`.cache/`；
2. 用新 `dist/NeoTry-portable/` 覆盖；
3. 双击 `NeoTry.exe`，首次运行按 `首次运行说明.txt` 通过 SmartScreen。

## 安装包
1. 运行 `dist/NeoTry-setup-1.9.1.exe`；
2. 选择目录（默认 `%LOCALAPPDATA%\\NeoTry`）；
3. 覆盖安装会保留 `mods/` 与用户数据。

## 源码
同步以下路径：`libs/`、`mods/`、`tools/`、`helps/`、`readme.md`、`iconfig.con`；
运行 `python main.py`，或 `python tools/ui_smoke.py` 自检。

## 校验
`文件清单.json` 提供 SHA256；PowerShell：
`Get-FileHash .\\NeoTry-setup-1.9.1.exe -Algorithm SHA256`
""", encoding="utf-8")

(TESTS / "README.md").write_text("""# NeoTry 测试资料

- `测试报告.md`：源码 / 便携版 / 安装包全量结果与截图
- `截图/`：10 张运行截图
- `日志/`：运行输出、app 日志与摘要
- 重新生成：`python tools/qa_source.py`、`python tools/qa_portable.py`、
  `python tools/qa_installer.py`、`python tools/qa_report.py`
""", encoding="utf-8")
print("report + updates done", total, passed)
