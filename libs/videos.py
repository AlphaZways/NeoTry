# -*- coding: utf-8 -*-
"""视频教程检索：Bilibili 搜索 API + 抖音/YouTube 平台入口，给教程生成提供视频素材。"""
from __future__ import annotations

import html
import json
import re
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

PLATFORMS = [
    ("bilibili", "哔哩哔哩", "https://search.bilibili.com/all?keyword={q}"),
    ("douyin", "抖音", "https://www.douyin.com/search/{q}?type=video"),
    ("youtube", "YouTube", "https://www.youtube.com/results?search_query={q}"),
]


def _get(url, timeout, referer="https://www.bilibili.com/"):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": referer,
        "Accept": "application/json,text/plain,*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _clean(text):
    return html.unescape(re.sub(r"<[^>]+>", "", str(text or ""))).strip()


def _fmt_play(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        return ""
    if n >= 100000000:
        return f"{n / 100000000:.1f}亿"
    if n >= 10000:
        return f"{n / 10000:.1f}万"
    return str(n)


def _bilibili(query, timeout, limit):
    url = ("https://api.bilibili.com/x/web-interface/search/type?"
           "search_type=video&page=1&keyword=" + urllib.parse.quote(query))
    for attempt in range(3):
        try:
            data = json.loads(_get(url, timeout))
        except Exception:
            data = {}
        if data.get("code") == 0 and (data.get("data") or {}).get("result"):
            out = []
            for item in data["data"]["result"]:
                bvid = item.get("bvid") or ""
                if not bvid:
                    continue
                out.append({
                    "platform": "bilibili",
                    "platform_name": "哔哩哔哩",
                    "title": _clean(item.get("title")),
                    "url": f"https://www.bilibili.com/video/{bvid}",
                    "author": _clean(item.get("author")),
                    "duration": _clean(item.get("duration")),
                    "play": _fmt_play(item.get("play")),
                    "kind": "video",
                })
                if len(out) >= limit:
                    break
            return out
        # B 站偶尔限流（-412 / 空结果），稍等重试
        import time as _t
        _t.sleep(0.8 * (attempt + 1))
    return []


def platform_links(query):
    """各平台搜索入口（不依赖 API，保证总有可点的视频入口）。"""
    q = urllib.parse.quote(str(query or "").strip())
    out = []
    for key, name, tmpl in PLATFORMS:
        out.append({
            "platform": key,
            "platform_name": name,
            "title": f"在{name}搜索「{query}」",
            "url": tmpl.format(q=q),
            "author": "",
            "duration": "",
            "play": "",
            "kind": "search",
        })
    return out


def search_videos(query, timeout=10.0, limit=6):
    """返回视频列表（B 站可直接播放）+ 各平台搜索入口。"""
    query = str(query or "").strip()
    if not query:
        return []
    vids = _bilibili(query, timeout, limit)
    seen = {v["url"] for v in vids}
    links = [l for l in platform_links(query) if l["url"] not in seen]
    return vids + links


def tutorial_query(name, kind="software", keywords=""):
    """教程检索词：软件/游戏 + 用户关键词。"""
    base = str(name or "").strip()
    extra = str(keywords or "").strip()
    if kind == "game":
        q = f"{base} 玩法 攻略 新手教程"
    else:
        q = f"{base} 使用教程 入门 技巧"
    if extra:
        q = f"{base} {extra} " + ("玩法 攻略" if kind == "game" else "教程 技巧")
    return q.strip()


def video_query(name, kind="software", keywords=""):
    base = str(name or "").strip()
    extra = str(keywords or "").strip()
    if kind == "game":
        q = f"{base} 玩法 攻略"
    else:
        q = f"{base} 教程"
    if extra:
        q = f"{base} {extra} 教程"
    return q.strip()
