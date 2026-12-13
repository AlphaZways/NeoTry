# -*- coding: utf-8 -*-
"""压缩/解压：zip, tar, tar.gz/bz2/xz, gz/bz2/xz, 7z(可选), rar(可选)"""
import bz2, gzip, lzma, os, shutil, tarfile, zipfile
from pathlib import Path

try:
    import py7zr; HAS_7Z = True
except Exception:
    HAS_7Z = False
try:
    import rarfile; HAS_RAR = True
except Exception:
    HAS_RAR = False

FORMATS = {".zip": "zip", ".tar": "tar", ".gz": "gz", ".tgz": "tar.gz", ".bz2": "bz2",
           ".xz": "xz", ".7z": "7z", ".rar": "rar"}

def _safe_out(out: Path, name: str):
    """防目录穿越"""
    out = Path(out).resolve()
    dst = (out / name).resolve()
    if not str(dst).startswith(str(out)):
        raise ValueError(f"非法压缩包路径: {name}")
    return dst

def compress(paths, out: Path, fmt="zip", password=None, level=6, progress=None):
    paths = [Path(p) for p in paths]
    out = Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    if fmt in ("zip",):
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=level) as z:
            for p in paths:
                if p.is_dir():
                    for f in p.rglob("*"):
                        if f.is_file():
                            z.write(f, f.relative_to(p.parent)); 
                else:
                    z.write(p, p.name)
                if progress:
                    progress(str(p))
        return out
    if fmt.startswith("tar"):
        mode = {"tar": "w", "tar.gz": "w:gz", "tar.bz2": "w:bz2", "tar.xz": "w:xz"}[fmt]
        with tarfile.open(out, mode) as t:
            for p in paths:
                t.add(p, p.name)
        return out
    if fmt in ("gz", "bz2", "xz"):
        opener = {"gz": gzip.open, "bz2": bz2.open, "xz": lzma.open}[fmt]
        with opener(out, "wb") as f:
            f.write(paths[0].read_bytes())
        return out
    if fmt == "7z":
        if not HAS_7Z:
            raise RuntimeError("需要 py7zr：pip install py7zr")
        with py7zr.SevenZipFile(out, "w", password=password) as z:
            for p in paths:
                z.write(p, p.name)
        return out
    if fmt == "rar":
        raise RuntimeError("rar 压缩需商业工具；本程序仅支持解压 rar")
    raise ValueError(f"不支持的格式 {fmt}")

def extract(archive: Path, out: Path = None, password=None, progress=None):
    archive = Path(archive)
    out = Path(out) if out else archive.with_suffix("")
    out.mkdir(parents=True, exist_ok=True)
    suf = archive.suffix.lower()
    fmt = FORMATS.get(suf, "zip")
    if suf == ".gz" and archive.name.endswith(".tar.gz"):
        fmt = "tar.gz"
    if fmt == "zip":
        with zipfile.ZipFile(archive, "r", metadata_encoding="utf-8") as z:
            for m in z.namelist():
                dst = _safe_out(out, m)
                if m.endswith("/"):
                    dst.mkdir(parents=True, exist_ok=True)
                else:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(z.read(m))
                if progress:
                    progress(m)
        return out
    if fmt.startswith("tar") or suf in (".tar", ".tgz"):
        mode = "r:*" if fmt == "tar" else {"tar.gz": "r:gz", "tar.bz2": "r:bz2", "tar.xz": "r:xz"}[fmt]
        with tarfile.open(archive, mode) as t:
            for m in t.getmembers():
                dst = _safe_out(out, m.name)
                if m.isdir():
                    dst.mkdir(parents=True, exist_ok=True)
                else:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    with t.extractfile(m) as src, open(dst, "wb") as fh:
                        shutil.copyfileobj(src, fh)
        return out
    if fmt in ("gz", "bz2", "xz"):
        opener = {"gz": gzip.open, "bz2": bz2.open, "xz": lzma.open}[fmt]
        with opener(archive, "rb") as f:
            (out / archive.stem).write_bytes(f.read())
        return out
    if fmt == "7z":
        if not HAS_7Z:
            raise RuntimeError("需要 py7zr")
        with py7zr.SevenZipFile(archive, "r", password=password) as z:
            z.extractall(out)
        return out
    if fmt == "rar":
        if not HAS_RAR:
            raise RuntimeError("需要 rarfile（并安装 UnRAR 工具）")
        with rarfile.RarFile(archive) as r:
            r.extractall(out)
        return out
    raise ValueError(f"无法解压 {suf}")

def detect_format(path: Path):
    return FORMATS.get(Path(path).suffix.lower(), "zip")