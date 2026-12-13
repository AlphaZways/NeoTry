# -*- coding: utf-8 -*-
"""运行库补全：① Python 依赖模块  ② PE 可执行文件的 DLL 依赖"""
import ctypes, importlib.util, os, shutil, subprocess, sys, urllib.request
from pathlib import Path

PY_MODULES = {  # 导入名 -> pip 包名（可选功能）
    "PIL": "pillow", "cryptography": "cryptography", "py7zr": "py7zr", "rarfile": "rarfile",
    "pefile": "pefile", "send2trash": "send2trash", "requests": "requests", "bs4": "beautifulsoup4",
}

def missing_py_modules():
    return [pkg for mod, pkg in PY_MODULES.items() if importlib.util.find_spec(mod) is None]

def ensure_python_modules(auto_install=False, include_optional=True):
    """检测缺失模块；auto_install=True 时 pip 安装（需网络与用户同意）"""
    miss = missing_py_modules()
    if not miss:
        return {"missing": [], "installed": []}
    if auto_install:
        r = subprocess.call([sys.executable, "-m", "pip", "install", *miss])
        return {"missing": miss, "installed": miss if r == 0 else []}
    print("缺少可选模块（相关功能会降级）:", ", ".join(miss))
    return {"missing": miss, "installed": []}

def dll_available(name: str) -> bool:
    if os.name != "nt":
        return True
    try:
        ctypes.WinDLL(name, mode=ctypes.RTLD_GLOBAL); return True
    except Exception:
        return False

def pe_imports(exe_path: str):
    """用 pefile 提取导入 DLL 列表（无 pefile 时返回空）"""
    try:
        import pefile
        pe = pefile.PE(exe_path)
        return sorted({imp.dll.decode("utf-8", "replace").lower() for imp in pe.DIRECTORY_ENTRY_IMPORT})
    except Exception:
        return []

RUNTIME_CATALOG = {   # DLL -> 所属运行库（示例，可按需扩充/从 iconfig.runtime.catalog 合并）
    "msvcp140.dll": {"pkg": "Microsoft Visual C++ Redistributable (x64)", "kind": "msvc"},
    "msvcr120.dll": {"pkg": "Microsoft Visual C++ 2013 Redistributable", "kind": "msvc"},
    "vcruntime140.dll": {"pkg": "Microsoft Visual C++ Redistributable (x64)", "kind": "msvc"},
    "concrt140.dll": {"pkg": "Microsoft Visual C++ Redistributable (x64)", "kind": "msvc"},
    "coreclr.dll": {"pkg": ".NET Desktop Runtime", "kind": "dotnet"},
    "hostfxr.dll": {"pkg": ".NET Host", "kind": "dotnet"},
    "python311.dll": {"pkg": "Python 3.11 Runtime", "kind": "python"},
    "qt6core.dll": {"pkg": "Qt 6 Runtime", "kind": "qt"},
    "libssl-3.dll": {"pkg": "OpenSSL Runtime", "kind": "openssl"},
}

def resolve(exe_path=None, cfg=None):
    """返回缺失运行库清单与建议"""
    catalog = dict(RUNTIME_CATALOG)
    if cfg:
        catalog.update(cfg.get("runtime.catalog", {}) or {})
    dlls = pe_imports(exe_path) if exe_path else []
    missing = []
    for d in dlls:
        if not dll_available(d):
            info = catalog.get(d, {"pkg": "未知运行库", "kind": "unknown"})
            missing.append({"dll": d, **info})
    pefile_ok = importlib.util.find_spec("pefile") is not None
    return {
        "exe": exe_path,
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "imports": dlls,
        "missing": missing,
        "python_missing": missing_py_modules(),
        "pefile": pefile_ok,
        "note": "" if pefile_ok else "未安装 pefile，无法分析 DLL 依赖；可先「自动补全」安装。",
    }

def install(item, dest_dir="runtime", proxy=None):
    """安装建议：MSVC/.NET 类给出官方安装提示；可下载类落盘到 runtime/"""
    dest = Path(dest_dir); dest.mkdir(parents=True, exist_ok=True)
    kind = item.get("kind")
    if kind in ("msvc", "dotnet", "python", "qt"):
        return {"mode": "guide", "message": f"请安装 {item['pkg']} 后重试（涉及系统安装，需管理员确认）"}
    url = item.get("url")
    if not url:
        return {"mode": "skip", "message": "无可用下载地址"}
    from . import crawler
    return {"mode": "download", "path": str(crawler.download(url, dest / os.path.basename(url), proxy=proxy))}

def self_repair(cfg=None):
    """程序自身运行环境体检"""
    return {"python": sys.version.split()[0], "platform": os.name,
            "missing_modules": missing_py_modules(),
            "optional": {m: importlib.util.find_spec(m) is not None for m in PY_MODULES}}