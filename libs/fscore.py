# -*- coding: utf-8 -*-
"""文件核心操作：新建/删除/移动/复制/剪切/重命名/搜索/撤销"""
import os, re, shutil, time, fnmatch, stat
from pathlib import Path

def unique(path: Path):
    if not path.exists():
        return path
    stem, suf, i = path.stem, path.suffix, 1
    while path.exists():
        path = path.with_name(f"{stem} ({i}){suf}"); i += 1
    return path

def safe_name(name: str):
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "untitled"

def create_file(path: Path, text=""):
    path = unique(Path(path)); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8"); return path

def create_folder(path: Path):
    path = unique(Path(path)); path.mkdir(parents=True, exist_ok=True); return path

def delete(paths, use_recycle=True, confirm_cb=None):
    paths = [Path(p) for p in paths]
    if confirm_cb and not confirm_cb(paths):
        return []
    gone = []
    for p in paths:
        if not p.exists():
            continue
        try:
            if use_recycle and os.name == "nt":
                from send2trash import send2trash; send2trash(str(p))
            elif p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
            gone.append(p)
        except Exception as e:
            print("删除失败", p, e)
    return gone

def copy(paths, dst_dir: Path, progress=None):
    dst_dir = Path(dst_dir); dst_dir.mkdir(parents=True, exist_ok=True)
    done = []
    for p in map(Path, paths):
        d = unique(dst_dir / p.name)
        if p.is_dir():
            shutil.copytree(p, d, copy_function=shutil.copy2)
        else:
            shutil.copy2(p, d)
        done.append(d)
        if progress:
            progress(str(p))
    return done

def move(paths, dst_dir: Path):
    dst_dir = Path(dst_dir); dst_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for p in map(Path, paths):
        d = unique(dst_dir / p.name)
        try:
            shutil.move(str(p), str(d))
        except Exception:
            shutil.copytree(p, d) if p.is_dir() else shutil.copy2(p, d)
        out.append(d)
    return out

def rename(path: Path, new_name: str):
    new_name = safe_name(new_name)
    tgt = unique(Path(path).with_name(new_name))
    Path(path).rename(tgt); return tgt

def list_dir(path, show_hidden=False):
    """列出目录，返回统一字段的 dict 列表"""
    path = Path(path)
    out = []
    if not path.is_dir():
        return out
    for p in sorted(path.iterdir(), key=lambda x: x.name.lower()):
        if not show_hidden and p.name.startswith("."):
            continue
        try:
            st = p.stat()
            out.append({
                "path": p,
                "name": p.name,
                "is_dir": p.is_dir(),
                "is_file": p.is_file(),
                "size": st.st_size if p.is_file() else 0,
                "mtime": st.st_mtime,
            })
        except (OSError, ValueError):
            continue
    return out

def search(root: Path, pattern: str, recursive=True, limit=5000):
    root, pat = Path(root), pattern.lower()
    hits, it = [], os.walk(root) if recursive else [(root, [], [])]
    for dirpath, dirs, files in it:
        for f in files + dirs:
            if fnmatch.fnmatch(f.lower(), pat):
                hits.append(Path(dirpath) / f)
                if len(hits) >= limit:
                    return hits
    return hits

def file_info(path: Path):
    p = Path(path); st = p.stat()
    return {"path": str(p), "name": p.name, "ext": p.suffix.lower(), "is_dir": p.is_dir(),
            "size": st.st_size, "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime)),
            "mode": stat.filemode(st.st_mode)}

class Journal:
    """极简撤销栈：记录 (op, args)，undo 时反向执行"""
    def __init__(self, limit=50):
        self.stack, self.limit = [], limit
    def record(self, op, **kw):
        self.stack.append((op, kw))
        if len(self.stack) > self.limit:
            self.stack.pop(0)
    def undo(self):
        if not self.stack:
            return None
        op, kw = self.stack.pop()
        try:
            if op == "delete":
                for src, dst in kw.get("map", []):
                    Path(dst).rename(Path(src))
            elif op == "move":
                for src, dst in kw.get("map", []):
                    Path(dst).rename(Path(src))
            elif op == "rename":
                Path(kw["new"]).rename(Path(kw["old"]))
            elif op == "create":
                p = Path(kw["path"]); p.unlink() if p.is_file() else shutil.rmtree(p)
            return op
        except Exception as e:
            print("undo 失败", e); return None