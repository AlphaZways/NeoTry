# -*- coding: utf-8 -*-
"""软件/游戏官网目录（约 1 万条，来自 Wikidata，构建期生成，运行时只读）。

匹配策略（从强到弱）：
  1. 规范化后的文件名与目录名完全一致；
  2. 去掉 setup/installer/x64 等噪声后一致；
  3. 文件名以目录名开头、剩余部分全是噪声；
  4. 目录名包含文件名（文件名 >= 4 个字符）。
"""
from __future__ import annotations

import gzip
import json
import re
import urllib.parse
from pathlib import Path

_CACHE = {}
_NOISE = {
    "setup", "install", "installer", "installer64", "portable", "green", "win",
    "win32", "win64", "x86", "x64", "amd64", "arm64", "full", "free", "beta",
    "alpha", "rc", "demo", "trial", "update", "patch", "client", "launcher",
    "app", "application", "release", "official", "web", "online", "setupx64",
    "setupx86", "repack",
}

USAGE = {
    "software": ("{name} 是一款软件（{vendor}）。官网：{official}\n"
                 "安装：下载安装包后双击，按向导完成；建议安装到默认目录。\n"
                 "入门：先完成主界面上的核心操作，再在设置里调整语言/主题/快捷键；"
                 "需要批量处理时优先找「导入/拖拽」入口。"),
    "game": ("{name} 是一款游戏（{vendor}）。官网：{official}\n"
             "玩法：先完成新手引导，熟悉移动、交互与目标提示；"
             "按 Tab/地图确认任务目标，合理分配资源与技能点。\n"
             "进阶：查看游戏内百科或官方攻略，联机前先确认网络与版本一致。"),
}


def _norm(text):
    text = str(text or "").lower().replace("&", "and")
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", text)
    return text


_GENERIC_WORDS = {
    "studio", "media", "player", "editor", "manager", "client", "tools",
    "suite", "setup", "install", "installer", "update", "service", "system",
    "online", "mobile", "desktop", "windows", "games", "game", "software",
    "browser", "viewer", "reader", "codec", "driver", "library", "runtime",
    "project", "edition", "collection", "pack", "bundle", "classic",
    "random", "unknown", "untitled", "sample", "default", "generic",
}


def _words(text):
    return re.findall(r"[a-z0-9\u4e00-\u9fff]+", str(text or "").lower())


def _variants(name):
    stem = Path(str(name)).stem
    norm = _norm(stem)
    out = [norm]
    changed = True
    while changed:
        changed = False
        for word in list(_NOISE):
            if norm.endswith(word) and len(norm) > len(word) + 2:
                norm = norm[: -len(word)]
                out.append(norm)
                changed = True
    return [v for v in out if len(v) >= 3]


def _clean_official(url):
    """DBpedia 偶尔把多个官网用 | / %7C 连在一起，取第一个有效 URL。"""
    u = str(url or "").strip()
    if not u:
        return ""
    try:
        u = urllib.parse.unquote(u)
    except Exception:
        pass
    for sep in ("|", " "):
        if sep in u:
            u = u.split(sep)[0]
    return u.rstrip(".,;)")


def _load():
    if "data" in _CACHE:
        return _CACHE["data"]
    path = Path(__file__).resolve().parent.parent / "assets" / "kb" / "catalog.json.gz"
    data = {"entries": [], "by_norm": {}, "meta": {}, "count": 0}
    try:
        with gzip.open(path, "rb") as f:
            payload = json.loads(f.read().decode("utf-8"))
        entries = payload.get("entries") or []
        for e in entries:
            e["u"] = _clean_official(e.get("u"))
        by_norm = {}
        for e in entries:
            for key in (_norm(e.get("n")), _norm(e.get("e"))):
                if key and key not in by_norm:
                    by_norm[key] = e
        data = {"entries": entries, "by_norm": by_norm,
                "meta": {k: payload.get(k) for k in ("built", "source", "counts", "total")},
                "count": len(entries)}
    except Exception as exc:
        data["error"] = str(exc)
    _CACHE["data"] = data
    return data


def count():
    return _load()["count"]


def meta():
    return dict(_load()["meta"])


def match(name, product="", company=""):
    data = _load()
    by_norm, entries = data["by_norm"], data["entries"]
    if not entries:
        return None
    for key in (_norm(product), _norm(name)):
        if key and key in by_norm:
            return _public(by_norm[key])
    for variant in _variants(name) + _variants(product):
        if variant in by_norm:
            return _public(by_norm[variant])

    hay = " ".join([str(name or ""), str(product or ""), str(company or "")]).lower()
    hay_words = set(_words(hay))
    best, best_score = None, 0
    partial, partial_score = None, 0
    for e in entries:
        for label in (e.get("n"), e.get("e")):
            words = _words(label)
            if not words:
                continue
            key_len = len("".join(words))
            if key_len < 4:
                continue
            if all(w in hay_words for w in words):
                # 完整匹配优先，给一个大加成，避免被个别长单词抢走
                if key_len + 100 > best_score:
                    best, best_score = e, key_len + 100
                continue
            for word in words:
                if len(word) >= 5 and word not in _GENERIC_WORDS and word in hay_words:
                    if len(word) > partial_score:
                        partial, partial_score = e, len(word)
    if best is not None:
        return _public(best)
    if partial is not None:
        return _public(partial)
    return None



def _public(entry):
    kind = entry.get("k") or "software"
    name = entry.get("n") or entry.get("e")
    vendor = entry.get("v") or ""
    official = entry.get("u") or ""
    usage = USAGE.get(kind, USAGE["software"]).format(
        name=name, vendor=vendor or "未知厂商", official=official or "—")
    return {
        "keys": [_norm(entry.get("n")), _norm(entry.get("e"))],
        "name": name,
        "vendor": vendor,
        "official": official,
        "download": official,
        "usage": usage,
        "kind": kind,
        "catalog": True,
    }


def usage_for(entry):
    if not entry:
        return ""
    if entry.get("usage"):
        return entry["usage"]
    kind = entry.get("kind") or "software"
    return USAGE.get(kind, USAGE["software"]).format(
        name=entry.get("name"), vendor=entry.get("vendor") or "未知厂商",
        official=entry.get("official") or "—")
    if best is not None:
        return _public(best)
    return None


def _public(entry):
    kind = entry.get("k") or "software"
    name = entry.get("n") or entry.get("e")
    vendor = entry.get("v") or ""
    official = entry.get("u") or ""
    usage = USAGE.get(kind, USAGE["software"]).format(
        name=name, vendor=vendor or "未知厂商", official=official or "—")
    return {
        "keys": [_norm(entry.get("n")), _norm(entry.get("e"))],
        "name": name,
        "vendor": vendor,
        "official": official,
        "download": official,
        "usage": usage,
        "kind": kind,
        "catalog": True,
    }


def usage_for(entry):
    if not entry:
        return ""
    if entry.get("usage"):
        return entry["usage"]
    kind = entry.get("kind") or "software"
    return USAGE.get(kind, USAGE["software"]).format(
        name=entry.get("name"), vendor=entry.get("vendor") or "未知厂商",
        official=entry.get("official") or "—")
