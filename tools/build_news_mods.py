# -*- coding: utf-8 -*-
"""打包 news/<id>.mod/：install.bat + __<id>__.neo.mod.zip。"""
from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / "mods"
NEWS = ROOT / "news"

BAT = r"""@echo off
setlocal enabledelayedexpansion
set "MODID={id}"
set "ZIP=%~dp0__{id}__.neo.mod.zip"
echo ============================================
echo  NeoTry 模组安装器：{name}
echo  自动查找：便携版 / 源码目录 / 安装版
echo ============================================
if not exist "%ZIP%" (
  echo [错误] 缺少模组包：%ZIP%
  pause
  exit /b 1
)
set "OK="
call :scan "%~dp0."
call :scan "%~dp0.."
call :scan "%~dp0..\.."
call :scan "%~dp0..\..\.."
for /d %%D in ("%~dp0*") do call :scan "%%~fD"
for /d %%D in ("%~dp0..\*") do call :scan "%%~fD"
for /d %%D in ("%~dp0..\..\*") do call :scan "%%~fD"
for %%P in ("%LOCALAPPDATA%\NeoTry" "%LOCALAPPDATA%\Programs\NeoTry" "%ProgramFiles%\NeoTry" "%USERPROFILE%\NeoTry") do call :scan "%%~fP"
if not defined OK (
  echo [错误] 未找到 NeoTry.exe 或源码目录。
  echo        请把本文件夹放到 NeoTry 旁边后重试。
  pause
  exit /b 1
)
echo.
echo [完成] 重启 NeoTry，在「工具」菜单与工具栏即可看到模组入口。
pause
exit /b 0

:scan
if exist "%~1\NeoTry.exe" call :do_install "%~1"
if exist "%~1\main.py" if exist "%~1\libs\ui.py" call :do_install "%~1"
exit /b 0

:do_install
if not exist "%~1\mods" exit /b 0
echo [安装] {name}  ->  %~1\mods
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%ZIP%' -DestinationPath '%~1\mods' -Force"
if not errorlevel 1 set "OK=1"
exit /b 0
"""


def main():
    NEWS.mkdir(exist_ok=True)
    count = 0
    for src in sorted(MODS.iterdir()):
        meta = src / "mod.json"
        if not src.is_dir() or not meta.exists():
            continue
        info = json.loads(meta.read_text(encoding="utf-8"))
        mid = info.get("id", src.name)
        pkg = NEWS / f"{mid}.mod"
        if pkg.exists():
            shutil.rmtree(pkg)
        pkg.mkdir(parents=True)
        zip_path = pkg / f"__{mid}__.neo.mod.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(src.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts:
                    z.write(f, (Path(mid) / f.relative_to(src)).as_posix())
        text = (BAT.replace("{id}", mid).replace("{name}", info.get("name", mid))
                .replace("\n", "\r\n"))
        (pkg / "install.bat").write_bytes(text.encode("gbk", errors="replace"))
        count += 1
        print(f"  {mid}.mod  {info.get('name')}  {zip_path.stat().st_size} bytes")
    print("built", count)


if __name__ == "__main__":
    main()
