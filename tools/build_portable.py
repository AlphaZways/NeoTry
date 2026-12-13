# -*- coding: utf-8 -*-
"""构建便携版：内置 Python 运行环境 + 应用文件 + 启动器 exe。

不编译主程序源码，只把解释器与库放进 runtime/，再用一个极小的 C# 启动器
（tools/launcher.cs，用系统自带 csc 编译）调用 runtime\\pythonw.exe main.py。

用法：
    python tools/build_portable.py            # 输出到 dist/NeoTry-portable
    python tools/build_portable.py --keep     # 保留旧目录（增量覆盖）
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "dist" / "NeoTry-portable"
CSC = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")

APP_ITEMS = ["main.py", "libs", "assets", "helps", "mods", "updates", "iconfig.con",
             "neo.icon", "readme.md", "donate.html"]

SKIP_DIRS = {"__pycache__", "test", "tests", "idlelib", "pydoc_data",
             "site-packages", "dist-packages"}


def ignore_runtime(dirname, names):
    """跳过测试/缓存目录；site-packages 需要保留（Pillow 等依赖）。"""
    base = os.path.basename(dirname).lower()
    out = []
    if base == "lib":
        # Lib/ 下只跳过标准库测试目录
        out += [n for n in names if n in ("test", "idlelib", "pydoc_data", "tkinter.test")]
    out += [n for n in names if n == "__pycache__"]
    return set(out)


def ignore_app(dirname, names):
    return {n for n in names if n == "__pycache__" or n.endswith(".pyc")}


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} GB"


def dir_size(p: Path):
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.exists() else 0


def copy_app():
    for item in APP_ITEMS:
        src = ROOT / item
        dst = TARGET / item
        if not src.exists():
            print("  skip missing", item)
            continue
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst, ignore=ignore_app)
        else:
            shutil.copy2(src, dst)


def compile_launcher():
    if not CSC.exists():
        raise SystemExit(f"找不到 csc.exe：{CSC}")
    build = ROOT / ".cache" / "build"
    build.mkdir(parents=True, exist_ok=True)
    ico = build / "NeoTry.ico"
    shutil.copy2(ROOT / "neo.icon", ico)
    exe = TARGET / "NeoTry.exe"
    cmd = [str(CSC), "/nologo", "/target:winexe", "/optimize+",
           f"/out:{exe}", f"/win32icon:{ico}",
           "/reference:System.Windows.Forms.dll",
           str(ROOT / "tools" / "launcher.cs")]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not exe.exists():
        print(r.stdout)
        print(r.stderr)
        raise SystemExit("启动器编译失败")
    return exe


def write_readme():
    (TARGET / "便携版说明.txt").write_text(
        "NeoTry 便携版\n"
        "================\n"
        "1. 双击 NeoTry.exe 启动，无需安装 Python，也不需要联网。\n"
        "2. 整个文件夹可以复制到 U 盘或任意目录；删除文件夹即卸载。\n"
        "3. runtime\\ 是内置的 Python 解释器与第三方库，请勿删除或改名。\n"
        "4. 需要命令行输出时，双击 NeoTry.bat，或执行：\n"
        "     runtime\\python.exe main.py --list-schemes\n"
        "5. 配置、缓存、日志都在本文件夹内（iconfig.con / .cache / logs）。\n"
        "6. 捐赠页：donate.html；教程：F1 或 helps\\help.md。\n",
        "utf-8")
    (TARGET / "NeoTry.bat").write_text(
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "cd /d \"%~dp0\"\r\n"
        "runtime\\python.exe main.py %*\r\n",
        "utf-8")


def main():
    args = sys.argv[1:]
    base = Path(sys.base_prefix)
    free = shutil.disk_usage(ROOT).free
    need = dir_size(base) + dir_size(ROOT / "libs") + 50 * 1024 * 1024
    print(f"内置运行时: {base}  ({human(dir_size(base))})")
    print(f"可用空间: {human(free)}，预计需要: {human(need)}")
    if free < need:
        raise SystemExit("磁盘空间不足")

    if TARGET.exists() and "--keep" not in args:
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True, exist_ok=True)

    print("复制 Python 运行时 …")
    runtime_dst = TARGET / "runtime"
    if runtime_dst.exists():
        shutil.rmtree(runtime_dst)
    shutil.copytree(base, runtime_dst, ignore=ignore_runtime, symlinks=False)

    print("复制应用文件 …")
    copy_app()
    write_readme()

    print("编译启动器 …")
    try:
        exe = compile_launcher()
    except SystemExit as e:
        print(f"\n[!] {e}")
        print("[!] csc 在受限沙箱里可能无法写文件；请在普通命令行里执行：")
        print('    "C:\\Windows\\Microsoft.NET\\Framework64\\v4.0.30319\\csc.exe" '
              '/target:winexe /out:dist\\NeoTry-portable\\NeoTry.exe '
              f'/win32icon:{ROOT / ".cache" / "build" / "NeoTry.ico"} '
              '/reference:System.Windows.Forms.dll tools\\launcher.cs')
        return 2

    size = dir_size(TARGET)
    print("\n完成：", TARGET)
    print("  可执行:", exe.name, human(exe.stat().st_size))
    print("  总体积:", human(size))
    return 0


if __name__ == "__main__":
    sys.exit(main())
