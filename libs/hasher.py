# -*- coding: utf-8 -*-
"""md5/sha256 计算 + 与官方给定值比对"""
import hashlib, json, os, urllib.request
from pathlib import Path

def hash_file(path, algo="sha256", chunk=1 << 20):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

def hash_bytes(data: bytes, algo="sha256"):
    return hashlib.new(algo, data).hexdigest()

def folder_manifest(folder, algo="sha256"):
    """目录清单：相对路径 -> 哈希（可整体比对）"""
    folder = Path(folder)
    return {p.relative_to(folder).as_posix(): hash_file(p, algo)
            for p in sorted(folder.rglob("*")) if p.is_file()}

def compare(path, expected: dict):
    """expected: {'sha256': '...', 'md5': '...'}；返回逐项结果"""
    res = {"path": str(path), "match": True, "items": {}}
    for algo, want in (expected or {}).items():
        if not want:
            continue
        got = hash_file(path, algo)
        ok = got.lower() == str(want).strip().lower()
        res["items"][algo] = {"expected": str(want).strip(), "actual": got, "match": ok}
        res["match"] &= ok
    return res

def official_for(url_or_path, cfg=None):
    """从 iconfig.con 的 hash.official 查官方值；支持 http(s) 抓取 json"""
    table = (cfg.get("hash.official", {}) if cfg else {})
    if url_or_path in table:
        return table[url_or_path]
    if url_or_path.startswith("http"):
        try:
            req = urllib.request.Request(url_or_path, headers={"User-Agent": "NeoTry/1.0"})
            return json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
        except Exception:
            return {}
    return {}

def report(res):
    lines = [f"文件: {res['path']}", f"总体: {'一致 ' if res['match'] else '不一致 '}"]
    for algo, d in res["items"].items():
        lines.append(f"  {algo}: {'OK' if d['match'] else 'MISMATCH'}")
        lines.append(f"    期望 {d['expected']}")
        lines.append(f"    实际 {d['actual']}")
    return "\n".join(lines)