# -*- coding: utf-8 -*-
"""文件情报：本地元数据 + 内置知识库 + 联网检索（官网 / 运行库 / 用法）。

2026-12 重做准确性：
  * 查询会结合 PE 版本资源（ProductName / CompanyName）并清洗文件名中的版本号、setup、x64 等噪声；
  * 官网判定分三级：内置知识库 > 厂商域名映射 > 已知官方域名/搜索结果，并给出置信来源；
  * 找不到可信官网时明确返回“未确认”，不再把下载站/聚合页当成官网；
  * 用法：知识库 > 本地识别（产品名 + 类型说明）> 网络摘要，并标注来源；
  * 搜索结果解析带摘要，过滤下载站与搜索引擎自身。
"""
from __future__ import annotations

import html
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import config as C, hasher, runtime

ALGO_VERSION = "2026-12-13.2"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) NeoTry/1.7")
CACHE_TTL = 7 * 24 * 3600
MAX_HASH_SIZE = 64 * 1024 * 1024

# ------------------------------------------------------------------ 知识库
KB = [
    {
        "keys": ["vc_redist", "vcredist", "visual c++", "msvcp140", "vcruntime"],
        "name": "Microsoft Visual C++ Redistributable", "vendor": "Microsoft",
        "official": "https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist",
        "download": "https://aka.ms/vs/17/release/vc_redist.x64.exe",
        "runtime": "Visual C++ 2015–2022 运行库（x64 / x86 各装一次）",
        "usage": "运行依赖 msvcp140.dll、vcruntime140.dll 的程序。安装前关闭目标程序，装完重启即可；32 位程序需要 x86 版本，两者可共存。",
    },
    {
        "keys": ["windowsdesktop-runtime", "dotnet-runtime", "dotnet-sdk", "netfx", ".net runtime"],
        "name": ".NET Desktop Runtime", "vendor": "Microsoft",
        "official": "https://dotnet.microsoft.com/download/dotnet",
        "download": "https://dotnet.microsoft.com/download/dotnet",
        "runtime": ".NET 运行时（注意 x64/x86 与主版本号）",
        "usage": "运行 C# / WPF / WinForms 程序。程序提示需要 .NET 时，按提示的主版本号安装对应 Runtime；开发可用 SDK。",
    },
    {
        "keys": ["python-3", "python3", "python-2", "python.exe"],
        "name": "Python", "vendor": "Python Software Foundation",
        "official": "https://www.python.org/downloads/windows/",
        "download": "https://www.python.org/downloads/windows/",
        "runtime": "Python 解释器（安装时勾选 Add python.exe to PATH）",
        "usage": "运行 .py 脚本或依赖 python3xx.dll 的程序。安装时勾选 PATH，之后 python -V 验证。",
    },
    {
        "keys": ["7z", "7zip", "7-zip"],
        "name": "7-Zip", "vendor": "Igor Pavlov",
        "official": "https://www.7-zip.org/",
        "download": "https://www.7-zip.org/download.html",
        "runtime": "无额外运行库",
        "usage": "解压 .7z / .rar / .zip 的常用工具；命令行：7z x 文件.7z -o目录。",
    },
    {
        "keys": ["winrar", "rar.exe"],
        "name": "WinRAR", "vendor": "RARLAB",
        "official": "https://www.rarlab.com/",
        "download": "https://www.rarlab.com/download.htm",
        "runtime": "无额外运行库",
        "usage": "压缩/解压 .rar 等格式；未授权可长期试用，建议购买授权。",
    },
    {
        "keys": ["git-", "git_", "gitforwindows", "git setup"],
        "name": "Git for Windows", "vendor": "Git",
        "official": "https://git-scm.com/download/win",
        "download": "https://git-scm.com/download/win",
        "runtime": "自带所需依赖",
        "usage": "版本控制与 Git Bash；安装后在目录右键可打开 Git Bash。",
    },
    {
        "keys": ["node-v", "nodejs", "node.msi"],
        "name": "Node.js", "vendor": "OpenJS Foundation",
        "official": "https://nodejs.org/zh-cn/download",
        "download": "https://nodejs.org/zh-cn/download",
        "runtime": "自带 Node 运行时，npm 随装",
        "usage": "运行 .js 服务端项目；node -v / npm -v 验证。",
    },
    {
        "keys": ["jdk", "jre", "openjdk", "temurin"],
        "name": "Java Runtime / JDK", "vendor": "Eclipse Temurin / Oracle",
        "official": "https://adoptium.net/zh-CN/temurin/releases/",
        "download": "https://adoptium.net/zh-CN/temurin/releases/",
        "runtime": "Java 运行时（按程序要求的主版本）",
        "usage": "运行 .jar 或依赖 java.exe 的程序；java -version 验证，java -jar 启动。",
    },
    {
        "keys": ["directx", "dxwebsetup", "d3dx9"],
        "name": "DirectX 运行库", "vendor": "Microsoft",
        "official": "https://www.microsoft.com/download/details.aspx?id=35",
        "download": "https://www.microsoft.com/download/details.aspx?id=35",
        "runtime": "DirectX 9.0c 组件（d3dx9_*.dll 等）",
        "usage": "老游戏提示缺少 d3dx9 / xinput 时安装；Win10/11 已内置 DirectX 12，但仍缺 9.0c 旧组件。",
    },
    {
        "keys": ["vscode", "visual studio code", "code.exe"],
        "name": "Visual Studio Code", "vendor": "Microsoft",
        "official": "https://code.visualstudio.com/",
        "download": "https://code.visualstudio.com/Download",
        "runtime": "自带 Electron 运行时",
        "usage": "代码编辑器；安装时可选“添加到 PATH”，之后命令行 code . 打开当前目录。",
    },
    {
        "keys": ["chrome", "google chrome"],
        "name": "Google Chrome", "vendor": "Google",
        "official": "https://www.google.com/chrome/",
        "download": "https://www.google.com/chrome/",
        "runtime": "自带",
        "usage": "安装前关闭旧版本浏览器；企业环境可用离线安装包。",
    },
    {
        "keys": ["firefox", "mozilla"],
        "name": "Mozilla Firefox", "vendor": "Mozilla",
        "official": "https://www.mozilla.org/firefox/new/",
        "download": "https://www.mozilla.org/firefox/new/",
        "runtime": "自带",
        "usage": "安装前关闭旧版本；支持从其他浏览器导入数据。",
    },
    {
        "keys": ["vlc", "videolan"],
        "name": "VLC media player", "vendor": "VideoLAN",
        "official": "https://www.videolan.org/vlc/",
        "download": "https://www.videolan.org/vlc/download-windows.html",
        "runtime": "自带解码器",
        "usage": "几乎什么格式都能播；安装时可取消关联不需要的格式。",
    },
    {
        "keys": ["obs", "obs-studio", "obs64"],
        "name": "OBS Studio", "vendor": "OBS Project",
        "official": "https://obsproject.com/",
        "download": "https://obsproject.com/download",
        "runtime": "自带，需要显卡驱动支持",
        "usage": "录屏/直播；首次启动用自动配置向导，选择录制或串流。",
    },
    {
        "keys": ["notepad++", "notepadpp"],
        "name": "Notepad++", "vendor": "Don Ho",
        "official": "https://notepad-plus-plus.org/",
        "download": "https://notepad-plus-plus.org/downloads/",
        "runtime": "无额外运行库",
        "usage": "轻量文本/代码编辑器；安装时可选简体中文语言包。",
    },
    {
        "keys": ["wps", "kingsoft"],
        "name": "WPS Office", "vendor": "金山办公",
        "official": "https://www.wps.cn/",
        "download": "https://www.wps.cn/",
        "runtime": "自带",
        "usage": "处理 doc/xls/ppt 等文档；安装后可用 WPS 打开 Office 文件。",
    },
    {
        "keys": ["office", "microsoft 365", "winword", "excel.exe"],
        "name": "Microsoft Office", "vendor": "Microsoft",
        "official": "https://www.microsoft.com/microsoft-365",
        "download": "https://www.microsoft.com/microsoft-365",
        "runtime": "自带",
        "usage": "Office 套件；订阅版用账号登录激活，买断版输入产品密钥。",
    },
    {
        "keys": ["adobe", "acrobat", "reader"],
        "name": "Adobe Acrobat Reader", "vendor": "Adobe",
        "official": "https://get.adobe.com/reader/",
        "download": "https://get.adobe.com/reader/",
        "runtime": "自带",
        "usage": "阅读/批注 PDF；安装时注意取消捆绑的可选软件。",
    },
    {
        "keys": ["wechat", "微信"],
        "name": "微信", "vendor": "腾讯",
        "official": "https://weixin.qq.com/",
        "download": "https://weixin.qq.com/",
        "runtime": "自带",
        "usage": "登录后扫码确认；文件默认保存在“文档\\WeChat Files”。",
    },
    {
        "keys": ["qq", "tim"],
        "name": "QQ / TIM", "vendor": "腾讯",
        "official": "https://im.qq.com/",
        "download": "https://im.qq.com/",
        "runtime": "自带",
        "usage": "登录后扫码或密码验证；TIM 为办公版。",
    },
    {
        "keys": ["dingtalk", "钉钉"],
        "name": "钉钉", "vendor": "阿里巴巴",
        "official": "https://www.dingtalk.com/",
        "download": "https://www.dingtalk.com/download",
        "runtime": "自带",
        "usage": "企业办公：扫码登录后由管理员分配组织；会议/审批在左侧栏。",
    },
    {
        "keys": ["alipay", "支付宝"],
        "name": "支付宝", "vendor": "蚂蚁集团",
        "official": "https://www.alipay.com/",
        "download": "https://www.alipay.com/",
        "runtime": "自带",
        "usage": "个人/企业收付款；商家可申请收款码。",
    },
    {
        "keys": ["baidunetdisk", "百度网盘", "baidu netdisk"],
        "name": "百度网盘", "vendor": "百度",
        "official": "https://pan.baidu.com/",
        "download": "https://pan.baidu.com/download",
        "runtime": "自带",
        "usage": "登录后下载/同步文件；非会员有速度限制。",
    },
    {
        "keys": ["xunlei", "迅雷"],
        "name": "迅雷", "vendor": "迅雷网络",
        "official": "https://www.xunlei.com/",
        "download": "https://www.xunlei.com/",
        "runtime": "自带",
        "usage": "下载工具；支持 BT/磁力，注意版权与安全。",
    },
    {
        "keys": ["cloudmusic", "netease", "网易云音乐"],
        "name": "网易云音乐", "vendor": "网易",
        "official": "https://music.163.com/",
        "download": "https://music.163.com/#/download",
        "runtime": "自带",
        "usage": "登录后播放/下载；客户端支持本地音乐管理。",
    },
    {
        "keys": ["bilibili", "哔哩哔哩", "b站"],
        "name": "哔哩哔哩", "vendor": "哔哩哔哩",
        "official": "https://www.bilibili.com/",
        "download": "https://app.bilibili.com/",
        "runtime": "自带",
        "usage": "视频客户端；登录后可看高清与收藏。",
    },
    {
        "keys": ["steam", "steamsetup"],
        "name": "Steam", "vendor": "Valve",
        "official": "https://store.steampowered.com/",
        "download": "https://store.steampowered.com/about/",
        "runtime": "自带",
        "usage": "游戏平台；安装后登录账号，库中下载已购游戏。",
    },
]

# 厂商关键词 -> 官方站点（用于知识库未收录但能识别厂商的情况）
VENDOR_DOMAINS = [
    ("tencent", "https://www.tencent.com/"), ("腾讯", "https://www.tencent.com/"),
    ("microsoft", "https://www.microsoft.com/"), ("微软", "https://www.microsoft.com/"),
    ("google", "https://www.google.com/"), ("mozilla", "https://www.mozilla.org/"),
    ("adobe", "https://www.adobe.com/"), ("valve", "https://www.valvesoftware.com/"),
    ("netease", "https://www.163.com/"), ("网易", "https://www.163.com/"),
    ("alibaba", "https://www.alibaba.com/"), ("阿里巴巴", "https://www.alibaba.com/"),
    ("baidu", "https://www.baidu.com/"), ("百度", "https://www.baidu.com/"),
    ("xiaomi", "https://www.mi.com/"), ("小米", "https://www.mi.com/"),
    ("huawei", "https://www.huawei.com/"), ("华为", "https://www.huawei.com/"),
    ("jetbrains", "https://www.jetbrains.com/"), ("unity", "https://unity.com/"),
    ("autodesk", "https://www.autodesk.com/"), ("nvidia", "https://www.nvidia.com/"),
    ("amd", "https://www.amd.com/"), ("intel", "https://www.intel.com/"),
]

# 已知官方域名：搜索结果命中这些域名时可以直接当作官网候选
KNOWN_OFFICIAL = {
    "python.org", "git-scm.com", "nodejs.org", "adoptium.net", "7-zip.org",
    "rarlab.com", "videolan.org", "obsproject.com", "notepad-plus-plus.org",
    "code.visualstudio.com", "steampowered.com", "wps.cn", "jetbrains.com",
    "unity.com", "autodesk.com", "nvidia.com", "amd.com", "intel.com",
    "weixin.qq.com", "dingtalk.com", "xunlei.com", "bilibili.com",
}

# 下载站/聚合页/搜索页：不能当官网
DOWNLOAD_SITES = (
    "bing.com", "baidu.com", "google.com", "zhihu.com", "csdn.net", "so.com",
    "sogou.com", "360.cn", "bilibili.com", "youtube.com", "wikipedia.org",
    "quark.cn", "douban.com", "taobao.com", "jd.com", "pc6.com", "cr173.com",
    "onlinedown.net", "xiazaiba.com", "ddooo.com", "3dmgame.com", "gamersky.com",
    "ali213.net", "downkuai.com", "huajun.com", "zol.com.cn", "skycn.com",
    "52pojie.cn", "ithome.com", "pconline.com.cn", "mydrivers.com",
)

SOFTWARE_EXTS = {".exe", ".msi", ".msix", ".appx", ".zip", ".7z", ".rar",
                   ".iso", ".apk", ".dmg", ".pkg", ".tar", ".gz", ".dll"}

GENERIC_TOKENS = {
    "setup", "install", "installer", "installer64", "portable", "green", "win",
    "win32", "win64", "x86", "x64", "amd64", "arm64", "v", "ver", "version",
    "exe", "msi", "app", "application", "full", "free", "beta", "alpha", "rc",
    "update", "patch", "client", "launcher", "bin", "release", "official",
    "manual", "readme", "license", "sample", "demo", "test", "main",
    "file", "temp", "new", "copy", "download",
}

USAGE_BY_EXT = {
    "exe": "双击运行；安装类程序按向导下一步即可，若提示缺少 DLL，用「运行库体检」检查依赖。",
    "msi": "双击按 Windows 安装向导安装；卸载可在「设置 → 应用」里找到。",
    "dll": "动态链接库，不能直接运行。缺少它时通常需要安装对应运行库，或把 DLL 放回程序目录。",
    "zip": "压缩包：右键「全部解压」，或用 NeoTry 工具菜单的「解压」。",
    "7z": "压缩包：用 7-Zip 或 NeoTry 的「解压」打开。",
    "rar": "压缩包：用 WinRAR/7-Zip 或 NeoTry 的「解压」打开。",
    "tar": "归档文件：用 7-Zip 或 NeoTry 的「解压」打开。",
    "gz": "压缩文件：用 7-Zip 或 NeoTry 的「解压」打开。",
    "pdf": "PDF 文档：用浏览器、WPS 或 Adobe Reader 打开；右侧预览面板也可直接看。",
    "doc": "Word 文档：用 Office/WPS 打开。",
    "docx": "Word 文档：用 Office/WPS 打开。",
    "xls": "Excel 表格：用 Office/WPS 打开。",
    "xlsx": "Excel 表格：用 Office/WPS 打开。",
    "ppt": "PowerPoint 演示文稿：用 Office/WPS 打开。",
    "pptx": "PowerPoint 演示文稿：用 Office/WPS 打开。",
    "png": "图片：双击用默认看图工具打开，右侧可预览。",
    "jpg": "图片：双击用默认看图工具打开，右侧可预览。",
    "jpeg": "图片：双击用默认看图工具打开，右侧可预览。",
    "gif": "动图：双击用看图工具或浏览器打开。",
    "mp3": "音频：双击用默认播放器播放，右侧可看媒体信息。",
    "flac": "无损音频：双击用默认播放器播放。",
    "mp4": "视频：双击用默认播放器播放。",
    "mkv": "视频：双击用默认播放器（如 VLC）播放。",
    "py": "Python 脚本：python 文件名.py 运行；注意先安装依赖。",
    "pyw": "Python 窗口脚本：双击用 pythonw 运行。",
    "don": "NeoTry 批处理脚本：工具 → 执行 .don 脚本，或 python main.py --don 文件.don。",
    "bat": "批处理：双击运行；不确定内容时先右键编辑查看。",
    "ps1": "PowerShell 脚本：右键「使用 PowerShell 运行」，或先看执行策略。",
    "txt": "文本文件：双击用记事本打开，右侧可预览。",
    "md": "Markdown 文档：用编辑器或支持 Markdown 的阅读器打开。",
    "json": "JSON 数据：用编辑器查看；可用命令面板的工具格式化。",
    "iso": "光盘镜像：双击挂载（Win10/11 原生支持），或写入 U 盘。",
}


# ------------------------------------------------------------------ 本地信息
def _file_version(path: Path):
    if os.name != "nt":
        return {}
    try:
        import ctypes
        from ctypes import wintypes
        ver = ctypes.windll.version
        size = ver.GetFileVersionInfoSizeW(str(path), None)
        if not size:
            return {}
        buf = ctypes.create_string_buffer(size)
        if not ver.GetFileVersionInfoW(str(path), 0, size, buf):
            return {}
        langs = []
        ptr, ln = ctypes.c_void_p(), wintypes.UINT()
        if ver.VerQueryValueW(buf, "\\VarFileInfo\\Translation",
                              ctypes.byref(ptr), ctypes.byref(ln)) and ln.value >= 4:
            raw = ctypes.string_at(ptr.value, ln.value)
            for i in range(0, len(raw) - 3, 4):
                lang, cp = raw[i] | (raw[i + 1] << 8), raw[i + 2] | (raw[i + 3] << 8)
                langs.append(f"{lang:04x}{cp:04x}")
        if not langs:
            langs = ["040904b0", "080404b0", "040704b0"]
        info = {}
        for key in ("ProductName", "FileDescription", "CompanyName", "FileVersion",
                    "ProductVersion", "OriginalFilename", "LegalCopyright"):
            for code in langs:
                sub = f"\\StringFileInfo\\{code}\\{key}"
                ptr, ln = ctypes.c_void_p(), wintypes.UINT()
                if ver.VerQueryValueW(buf, sub, ctypes.byref(ptr), ctypes.byref(ln)) and ln.value:
                    text = ctypes.wstring_at(ptr.value, ln.value).rstrip("\x00").strip()
                    if text and text not in info.values():
                        info[key] = text
                        break
        return info
    except Exception:
        return {}


def local_info(path):
    p = Path(path)
    info = {"path": str(p), "name": p.name, "ext": p.suffix.lower(),
            "is_dir": False, "size": 0, "mtime": "", "sha256": "", "version": {},
            "imports": [], "runtime_hints": []}
    try:
        st = p.stat()
        info.update(size=st.st_size, is_dir=p.is_dir(),
                    mtime=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime)))
    except OSError as e:
        info["error"] = str(e)
        return info
    if not info["is_dir"] and info["size"] <= MAX_HASH_SIZE:
        try:
            info["sha256"] = hasher.hash_file(p, "sha256")
        except Exception:
            pass
    if not info["is_dir"] and info["ext"] in (".exe", ".dll", ".msi", ".sys"):
        info["version"] = _file_version(p)
        try:
            imports = runtime.pe_imports(str(p))
        except Exception:
            imports = []
        info["imports"] = imports
        hints = []
        for dll in imports:
            meta = runtime.RUNTIME_CATALOG.get(dll.lower())
            if meta and meta["pkg"] not in hints:
                hints.append(meta["pkg"])
        info["runtime_hints"] = hints
    return info


# ------------------------------------------------------------------ 识别
def _looks_like_text(text, needles):
    return any(n and n.lower() in text for n in needles)


def detect_kb(name, product="", company=""):
    """按文件名 + 产品名 + 公司名匹配知识库。"""
    hay = " ".join(str(x or "") for x in (name, product, company)).lower()
    if not hay.strip():
        return None
    for entry in KB:
        if any(key in hay for key in entry["keys"]):
            return dict(entry)
    try:
        from . import kb as _catalog
        hit = _catalog.match(name, product, company)
        if hit:
            return hit
    except Exception:
        pass
    return None


def _clean_name(name, product=""):
    """去掉版本号/架构/安装包噪声，得到适合检索的产品名。"""
    base = str(product or "").strip()
    if not base:
        base = Path(str(name)).stem
        base = re.sub(r"(?i)(v|ver|version)?\s*\d+(\.\d+){1,4}", " ", base)
        base = re.sub(r"(?i)[_\-\.]?(setup|installer|install|portable|green|"
                      r"x64|x86|win64|win32|amd64|arm64|full|free|beta|rc\d*)\b", " ", base)
        base = re.sub(r"[_\-\.\+]+", " ", base)
        base = re.sub(r"\s{2,}", " ", base).strip(" _-.")
    return base or Path(str(name)).stem


def _tokens(text):
    return [t for t in re.split(r"[^a-z0-9\u4e00-\u9fff]+", str(text).lower())
            if len(t) >= 3 and t not in GENERIC_TOKENS]


def _query(path, kb=None, local=None):
    local = local or {}
    product = (local.get("version") or {}).get("ProductName") or ""
    name = Path(str(path)).name
    target = (kb or {}).get("name") or _clean_name(name, product)
    return f"{target} 官网 下载 使用方法"


# ------------------------------------------------------------------ 联网
def _fetch(url, timeout=5.0):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def _strip_html(text):
    return html.unescape(re.sub(r"<.*?>", "", text or "")).strip()


def _bing(query, timeout):
    page = _fetch("https://www.bing.com/search?q=" + urllib.parse.quote_plus(query)
                  + "&setlang=zh-CN&count=10", timeout)
    out = []
    for block in re.findall(r'<li class="b_algo".*?</li>', page, re.S):
        m = re.search(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not m:
            continue
        url = html.unescape(m.group(1))
        title = _strip_html(m.group(2))
        snip = ""
        sm = re.search(r'<p[^>]*>(.*?)</p>', block, re.S)
        if sm:
            snip = _strip_html(sm.group(1))
        if url.startswith("http") and title:
            out.append({"title": title[:160], "url": url, "snippet": snip[:300]})
    if not out:  # 兼容旧版页面结构
        for m in re.finditer(r'<h2[^>]*><a[^>]*href="([^"]+)"[^>]*>(.*?)</a></h2>', page, re.S):
            url = html.unescape(m.group(1))
            if url.startswith("http"):
                out.append({"title": _strip_html(m.group(2))[:160], "url": url, "snippet": ""})
    return out


def _ddg(query, timeout):
    page = _fetch("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote_plus(query), timeout)
    out = []
    for m in re.finditer(r'<a[^>]+class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                         page, re.S):
        href = html.unescape(m.group(1))
        if "uddg=" in href:
            try:
                href = urllib.parse.unquote(
                    urllib.parse.parse_qs(urllib.parse.urlparse(href).query)["uddg"][0])
            except Exception:
                continue
        title = _strip_html(m.group(2))
        if href.startswith("http") and title:
            out.append({"title": title[:160], "url": href, "snippet": ""})
    snippets = [_strip_html(s) for s in
                re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', page, re.S)]
    for i, snip in enumerate(snippets):
        if i < len(out):
            out[i]["snippet"] = snip[:300]
    return out


def search_web(query, limit=6, timeout=5.0):
    """联网检索；Bing 优先，失败退回 DuckDuckGo；去重后截断。"""
    hits = []
    for fn in (_bing, _ddg):
        try:
            hits = fn(query, timeout)
        except Exception:
            hits = []
        if hits:
            break
    out, seen = [], set()
    for hit in hits:
        host = urllib.parse.urlparse(hit.get("url", "")).netloc.lower()
        if not host or host in seen:
            continue
        if any(host == b or host.endswith("." + b) for b in DOWNLOAD_SITES):
            continue
        seen.add(host)
        out.append(hit)
        if len(out) >= limit:
            break
    return out


def _host(url):
    try:
        return urllib.parse.urlparse(url).netloc.lower()
    except Exception:
        return ""


def _registered(host):
    """粗略取可注册域名：a.b.python.org -> python.org；x.com.cn -> x.com.cn。"""
    host = (host or "").lower().strip(".")
    parts = host.split(".")
    if len(parts) <= 2:
        return host
    second = parts[-2]
    if second in ("com", "co", "net", "org", "gov", "edu") and parts[-1] in (
            "cn", "uk", "au", "jp", "hk", "tw", "sg", "kr"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def _pick_official(web, filename, kb=None, product="", company=""):
    """返回 {title,url,confidence}；无法确认时返回 None。

    confidence: kb / vendor / known / search
    """
    if kb and kb.get("official"):
        return {"title": kb.get("name", filename), "url": kb["official"], "confidence": "kb"}

    hay = " ".join([str(filename or ""), str(product or ""), str(company or "")]).lower()
    for keyword, url in VENDOR_DOMAINS:
        if not keyword:
            continue
        if re.search(r"[a-z]", keyword):
            # 英文关键词按单词边界匹配：amd64 不应命中 amd
            if re.search(r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])", hay):
                return {"title": keyword, "url": url, "confidence": "vendor"}
        elif keyword in hay:
            return {"title": keyword, "url": url, "confidence": "vendor"}

    ext = Path(str(filename)).suffix.lower()
    if ext and ext not in SOFTWARE_EXTS:
        return None                      # 文档/图片/音视频不判定“官网”

    tokens = _tokens(_clean_name(filename, product))
    if not tokens:
        return None

    best, best_score, best_conf = None, 0, None
    for hit in web or []:
        host = _host(hit.get("url", ""))
        if not host or any(host == b or host.endswith("." + b) for b in DOWNLOAD_SITES):
            continue
        reg = _registered(host)
        matched = sum(1 for token in tokens if token in reg)
        if matched == 0:
            continue                     # 可注册域名与产品名无关，不能当官网
        score = matched * 3
        known = reg in KNOWN_OFFICIAL
        if known:
            score += 2
        if score > best_score:
            best, best_score = hit, score
            best_conf = "known" if known else "search"
    if best is None or best_score < 3:
        return None
    return {"title": best.get("title", ""), "url": best["url"], "confidence": best_conf}


def _summarize(web, limit=3):
    parts = []
    for hit in (web or [])[:limit]:
        text = (hit.get("snippet") or "").strip()
        if text and text not in parts:
            parts.append(text)
    return " / ".join(parts)[:600]


def _generic_usage(local, kb=None):
    """返回 (用法文本, 来源)。"""
    if kb and kb.get("usage"):
        return kb["usage"], "kb"
    ver = local.get("version") or {}
    product = ver.get("ProductName") or ver.get("FileDescription")
    vendor = ver.get("CompanyName")
    ext = (local.get("ext") or "").lstrip(".")
    if local.get("is_dir"):
        return "文件夹：双击进入；可右键或工具栏进行复制、移动、删除等操作。", "local"
    tip = USAGE_BY_EXT.get(ext)
    if product:
        head = f"识别为 {product}" + (f"（{vendor}）" if vendor else "") + "。"
        if tip:
            return head + tip, "local"
        return head + "未收录该软件的说明，可参考下方在线结果。", "local"
    if tip:
        return tip, "local"
    return "暂无内置说明；可参考下方在线结果，或用「打开方式」选择程序打开。", "none"


def _runtime_hints(local, kb):
    hints = []
    if kb and kb.get("runtime") and kb["runtime"] != "无额外运行库":
        hints.append(kb["runtime"])
    for h in local.get("runtime_hints", []):
        if h not in hints:
            hints.append(h)
    if local.get("ext") in (".exe", ".msi") and not hints:
        hints.append("未检测到特殊依赖；若提示缺少 DLL，可用「运行库体检」进一步分析")
    return hints


TOPIC_QUERIES = {
    "software": "{name} 使用教程 入门 技巧 常见问题",
    "game": "{name} 玩法 攻略 新手教程 技巧",
}


def search_topic(name, kind="software", timeout=6.0, keywords=""):
    """按主题联网搜索：软件用法 / 游戏玩法（可带用户关键词）。返回 (结果, 查询串)。"""
    kind = "game" if kind in ("game", "游戏") else "software"
    if keywords:
        try:
            from . import videos
            query = videos.tutorial_query(name, kind, keywords)
        except Exception:
            query = TOPIC_QUERIES[kind].format(name=str(name or "").strip())
    else:
        query = TOPIC_QUERIES[kind].format(name=str(name or "").strip())
    try:
        hits = search_web(query, limit=6, timeout=timeout)
    except Exception:
        hits = []
    return hits, query


def lookup_name(name, kind="auto", online=True, timeout=5.0):
    """按名称查询（不依赖文件）：目录/知识库 → 官网 → 用法。"""
    name = str(name or "").strip()
    kb_entry = detect_kb(name)
    if kind == "auto":
        kind = (kb_entry or {}).get("kind") or "software"
    kind = "game" if kind in ("game", "游戏") else "software"
    official = None
    if kb_entry and kb_entry.get("official"):
        official = {"title": kb_entry.get("name", name),
                    "url": kb_entry["official"],
                    "confidence": "catalog" if kb_entry.get("catalog") else "kb"}
    usage, usage_src = _generic_usage({"ext": "", "is_dir": False, "version": {}}, kb_entry)
    query = f"{(kb_entry or {}).get('name', name)} 官网 下载 使用方法"
    web = []
    if online:
        try:
            web = search_web(query, limit=6, timeout=timeout)
        except Exception:
            web = []
        official = official or _pick_official(web, name, kb_entry)
    return {
        "status": "ok" if online else "local",
        "kb": kb_entry,
        "official": official,
        "usage": usage,
        "usage_source": usage_src,
        "web": web,
        "query": query,
        "local": {"name": name, "ext": "", "is_dir": False, "size": 0,
                  "version": {}, "sha256": "", "mtime": ""},
        "cached": False,
    }


# ------------------------------------------------------------------ 缓存
def _cache_dir():
    d = C.Paths.cache / "webinfo"
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return d


def _safe_key(text):
    return re.sub(r"[^a-zA-Z0-9_.-]", "_", str(text))[:120] or "unknown"


def _cache_path(key):
    return _cache_dir() / f"{_safe_key(key)}.json"


def _load_cache(key):
    p = _cache_path(key)
    try:
        if not p.exists():
            return None
        data = json.loads(p.read_text("utf-8"))
        if data.get("algo") != ALGO_VERSION:      # 旧算法结果直接作废
            return None
        return data
    except Exception:
        return None


def _save_cache(key, data):
    try:
        payload = {"algo": ALGO_VERSION, "ts": time.time(), "data": data}
        _cache_path(key).write_text(json.dumps(payload, ensure_ascii=False, indent=1), "utf-8")
    except Exception:
        pass


# ------------------------------------------------------------------ 入口
def lookup(path, online=True, timeout=5.0, use_cache=True, local=None):
    p = Path(path)
    local = local or local_info(p)
    product = (local.get("version") or {}).get("ProductName", "")
    company = (local.get("version") or {}).get("CompanyName", "")
    kb = detect_kb(p.name, product, company)
    key = f"{ALGO_VERSION}:{local.get('sha256') or (p.name + '-' + str(local.get('size', 0)))}"

    cached = _load_cache(key) if (use_cache and online) else None
    if cached and cached.get("data"):
        age = time.time() - float(cached.get("ts", 0))
        if age < CACHE_TTL:
            data = dict(cached["data"])
            data["local"] = local
            if kb:
                data["kb"] = kb
            data["cached"] = True
            data["cache_age"] = int(age)
            data["status"] = "cached"
            return data

    usage, usage_src = _generic_usage(local, kb)
    data = {
        "status": "local",
        "local": local,
        "kb": kb,
        "web": [],
        "official": ({"title": kb.get("name", p.name), "url": kb["official"],
                      "confidence": "kb"} if kb and kb.get("official") else None),
        "usage": usage,
        "usage_source": usage_src,
        "runtime": _runtime_hints(local, kb),
        "query": _query(p, kb, local),
        "fetched_at": time.time(),
        "cached": False,
        "algo": ALGO_VERSION,
    }
    if not online:
        data["status"] = "local"
        return data

    try:
        web = search_web(data["query"], limit=6, timeout=timeout)
        data["web"] = web
        official = data["official"] or _pick_official(web, p.name, kb, product, company)
        data["official"] = official
        if not official:
            data["official_note"] = "未能确认官网，以下为搜索结果，请自行判断。"
        elif official.get("confidence") == "search":
            data["official_note"] = "官网来自搜索结果匹配，建议核对域名后再下载。"
        if usage_src == "none" and not kb:
            summary = _summarize(web)
            if summary:
                data["usage"] = summary + "（来自网络摘要，未经核实）"
                data["usage_source"] = "web"
        data["status"] = "ok" if web else "offline"
        if web:
            _save_cache(key, data)
    except Exception as e:
        data["status"] = "offline"
        data["error"] = str(e)

    if data["status"] == "offline" and cached and cached.get("data"):
        old = dict(cached["data"])
        old["local"] = local
        old["cached"] = True
        old["stale"] = True
        old["status"] = "offline-cache"
        return old
    return data


def summary(data):
    """把情报压成一段可复制的文本。"""
    local = data.get("local") or {}
    kb = data.get("kb") or {}
    lines = [f"文件：{local.get('name', '')}",
             f"大小：{local.get('size', 0):,} 字节",
             f"类型：{local.get('ext', '') or '无扩展名'}"]
    if local.get("sha256"):
        lines.append(f"sha256：{local['sha256']}")
    ver = local.get("version") or {}
    for key in ("ProductName", "CompanyName", "FileVersion"):
        if ver.get(key):
            lines.append(f"{key}：{ver[key]}")
    if kb:
        lines.append(f"识别：{kb.get('name')}（{kb.get('vendor')}）")
    official = data.get("official") or {}
    if official.get("url"):
        lines.append(f"官网：{official['url']}")
    if data.get("runtime"):
        lines.append("运行库：" + "；".join(data["runtime"]))
    if data.get("usage"):
        lines.append("用法：" + data["usage"])
    return "\n".join(lines)
