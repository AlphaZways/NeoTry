# -*- coding: utf-8 -*-
"""构建安装包：把便携版压缩进一个自解压式安装程序 NeoTry-setup-x.y.z.exe。

安装包内嵌 payload.zip（压缩后的便携版），运行时用 .NET 的 ZipArchive 解压到
用户选择的目录，并创建开始菜单/桌面快捷方式与卸载项。

用法：
    python tools/build_installer.py --pack-only   # 只生成 payload.zip
    python tools/build_installer.py               # 打包 + 编译安装程序
"""
from __future__ import annotations

import re

import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "dist" / "NeoTry-portable"
BUILD = ROOT / ".cache" / "build"
CSC = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")


def version():
    try:
        d = json.loads((ROOT / "iconfig.con").read_text(encoding="utf-8"))
        return d.get("version", "0.0.0.0")
    except Exception:
        return "0.0.0.0"


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} GB"


def build_payload():
    if not (BUNDLE / "NeoTry.exe").exists():
        raise SystemExit("先运行 python tools/build_portable.py 生成便携版")
    BUILD.mkdir(parents=True, exist_ok=True)
    payload = BUILD / "payload.zip"
    if payload.exists():
        payload.unlink()
    n = 0
    exclude = {".cache", "logs", ".backup", ".staging", "dist"}
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(BUNDLE.rglob("*")):
            rel = p.relative_to(BUNDLE)
            if p.is_dir() or (rel.parts and rel.parts[0] in exclude):
                continue
            z.write(p, rel.as_posix())
            n += 1
    print(f"payload: {n} files, {human(payload.stat().st_size)} -> {payload}")
    return payload


def csc_command(payload, exe):
    ico = BUILD / "NeoTry.ico"
    ico.parent.mkdir(parents=True, exist_ok=True)
    ico.write_bytes((ROOT / "neo.icon").read_bytes())
    return [
        str(CSC), "/nologo", "/target:winexe", "/optimize+",
        f"/out:{exe}",
        f"/win32icon:{ico}",
        f"/resource:{payload},payload.zip",
        "/reference:System.Windows.Forms.dll",
        "/reference:System.Drawing.dll",
        "/reference:System.IO.Compression.dll",
        "/reference:System.IO.Compression.FileSystem.dll",
        "/reference:Microsoft.CSharp.dll",
        str(ROOT / "tools" / "installer.cs"),
    ]


def sync_version():
    """把 libs/config.py 的版本号写进 installer.cs，避免安装器界面/日志版本漂移。"""
    src = ROOT / "tools" / "installer.cs"
    text = src.read_text(encoding="utf-8")
    new, n = re.subn(r'(public const string Version = ")[^"]+(";)',
                     lambda m: m.group(1) + version() + m.group(2), text)
    if n:
        src.write_text(new, encoding="utf-8")
    return n


def main():
    args = sys.argv[1:]
    payload = build_payload()
    if "--pack-only" in args:
        return 0

    sync_version()
    exe = ROOT / "dist" / f"NeoTry-setup-{version()}.exe"
    cmd = csc_command(payload, exe)
    print("编译安装程序 …")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not exe.exists():
        print(r.stdout.tail if hasattr(r.stdout, "tail") else r.stdout)
        print(r.stderr)
        print("\n[!] csc 无法写入输出（受限沙箱常见）。请在普通命令行执行：")
        print(" ".join(f'"{c}"' if " " in c else c for c in cmd))
        return 2
    print(f"\n完成：{exe}  ({human(exe.stat().st_size)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
