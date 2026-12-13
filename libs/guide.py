# -*- coding: utf-8 -*-
"""生成「软件/游戏」指南：汇总官网、用法/玩法与在线技巧，输出 Markdown 和 PPTX。"""
from __future__ import annotations

import re
import time
from pathlib import Path

from . import kb, videos, webinfo, pptx_writer


def _default_tips(kind):
    if kind == "game":
        return [
            "先完成新手引导，熟悉移动、交互与任务提示，再考虑效率路线。",
            "遇到卡关先看官方 Wiki / 社区攻略，注意版本差异导致的不同打法。",
            "联机前确认游戏版本与网络环境一致，避免兼容性问题。",
        ]
    return [
        "从官网下载安装包，安装时留意取消捆绑组件。",
        "在设置里调整语言、主题、默认保存位置与快捷键，能明显提升效率。",
        "批量处理优先使用拖拽或「导入」入口；定期检查更新获取修复。",
    ]


def _bullets(text, limit=6):
    parts = re.split(r"[。；;\n]+", str(text or ""))
    out = []
    for part in parts:
        part = part.strip(" ·-—")
        if len(part) >= 6 and part not in out:
            out.append(part)
    return out[:limit]


def collect(name=None, path=None, kind="auto", online=True, timeout=6.0,
            keywords=""):
    """返回结构化指南。path 优先（读取文件元数据），否则按名称查询目录/搜索。"""
    if path is not None:
        data = webinfo.lookup(Path(path), online=online, timeout=timeout)
        local = data.get("local") or {}
        title = local.get("name") or Path(path).name
        kb_entry = data.get("kb") or {}
        official = data.get("official") or {}
        usage = data.get("usage") or ""
        vendor = (kb_entry or {}).get("vendor") or (local.get("version") or {}).get("CompanyName", "")
        ftype = (kb_entry or {}).get("kind") or "software"
        overview = [f"文件：{title}", f"大小：{local.get('size', 0):,} 字节"]
        if local.get("mtime"):
            overview.append(f"修改时间：{local['mtime']}")
        ver = local.get("version") or {}
        if ver.get("ProductName"):
            overview.append(f"产品名：{ver['ProductName']}")
        if ver.get("CompanyName"):
            overview.append(f"厂商：{ver['CompanyName']}")
        if local.get("sha256"):
            overview.append(f"SHA256：{local['sha256'][:16]}…")
        sources = list(data.get("web") or [])
        query = data.get("query") or ""
    else:
        title = str(name or "").strip() or "未命名"
        data = webinfo.lookup_name(title, kind=kind, online=online, timeout=timeout)
        kb_entry = data.get("kb") or {}
        official = data.get("official") or {}
        usage = data.get("usage") or ""
        vendor = kb_entry.get("vendor") or ""
        ftype = kb_entry.get("kind") or ("game" if kind in ("game", "游戏") else "software")
        overview = [f"名称：{title}"]
        if vendor:
            overview.append(f"厂商：{vendor}")
        overview.append(f"类型：{'游戏' if ftype == 'game' else '软件'}")
        sources = list(data.get("web") or [])
        query = data.get("query") or ""

    base_name = kb_entry.get("name") or title
    tips_hits, topic_query = ([], "")
    if online:
        try:
            tips_hits, topic_query = webinfo.search_topic(
                base_name, ftype, timeout=timeout, keywords=keywords)
        except Exception:
            tips_hits = []

    video_list = []
    try:
        vq = videos.video_query(title, ftype, keywords)
        video_list = (videos.search_videos(vq, timeout=timeout)
                      if online else videos.platform_links(vq))
        if online and not any(v.get("kind") == "video" for v in video_list):
            # B 站接口偶尔限流：退回到不带关键词的基础查询再试一次
            video_list = videos.search_videos(
                videos.video_query(title, ftype, ""), timeout=timeout)
    except Exception:
        video_list = []

    tips = []
    bad = ("sign in", "sign up", "cookie", "登录", "注册", "all rights", "隐私政策",
           "下载客户端", "app store", "google play", "版权所有", "©", "curator",
           "terms of", "服务条款", "trademark", "商标")
    good = ("教程", "技巧", "玩法", "攻略", "如何", "设置", "入门", "新手", "按键",
            "快捷键", "配置", "步骤", "指南", "经验", "进阶")
    scored = []
    for hit in tips_hits[:8]:
        snippet = (hit.get("snippet") or "").strip()
        low = snippet.lower()
        if len(snippet) < 12 or any(b in low for b in bad):
            continue
        score = sum(2 for g in good if g in snippet) + min(len(snippet) // 50, 1)
        if score < 2:
            continue
        scored.append((score, snippet))
    scored.sort(key=lambda x: -x[0])
    for _, snippet in scored:
        if snippet not in tips:
            tips.append(snippet)
        if len(tips) >= 4:
            break
    if not tips:
        tips = _default_tips(ftype)

    seen, refs = set(), []
    for hit in list(tips_hits) + list(sources):
        url = hit.get("url") or ""
        if not url or url in seen:
            continue
        seen.add(url)
        refs.append({"title": hit.get("title") or url, "url": url})
        if len(refs) >= 6:
            break

    usage_bullets = _bullets(usage) or ["暂无内置说明。"]
    if ftype == "game":
        usage_title = "玩法要点"
        usage_bullets += ["先完成新手引导，熟悉操作与目标提示。",
                          "联机前确认游戏版本与网络环境一致。",
                          "遇到卡关可查看官方攻略或社区视频。"]
    else:
        usage_title = "安装与使用"
        usage_bullets += ["安装包建议从官网下载，安装时留意捆绑选项。",
                          "常用设置：语言、主题、默认保存位置与快捷键。",
                          "批量处理优先使用拖拽或「导入」入口。"]

    return {
        "title": title,
        "kind": ftype,
        "vendor": vendor,
        "official": official,
        "usage_title": usage_title,
        "usage": usage,
        "usage_bullets": usage_bullets,
        "overview": overview,
        "tips": tips[:4],
        "refs": refs,
        "query": topic_query or query,
        "videos": video_list,
        "keywords": keywords,
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def to_markdown(g):
    kind = "游戏" if g.get("kind") == "game" else "软件"
    lines = [f"# {g['title']} · {'玩法指南' if kind == '游戏' else '使用指南'}",
             "",
             f"> 由 NeoTry 生成于 {g.get('generated', '')}"
             + (f"，检索：{g['query']}" if g.get("query") else ""),
             "", "## 概览", ""]
    lines += [f"- {item}" for item in g.get("overview", [])]
    lines += ["", "## 官网与下载", ""]
    official = g.get("official") or {}
    if official.get("url"):
        lines += [f"- 官网：<{official['url']}>",
                  f"- 来源：{official.get('confidence', '')}",
                  "- 建议从官网下载，避免第三方修改版。"]
    else:
        lines += ["- 未确认官网，请以搜索结果的域名与证书为准。"]
    lines += ["", f"## {g.get('usage_title', '使用说明')}", ""]
    lines += [f"- {item}" for item in g.get("usage_bullets", [])]
    lines += ["", "## 实用技巧", ""]
    lines += [f"- {item}" for item in g.get("tips", [])]
    lines += ["", "## 视频教程", ""]
    if g.get("videos"):
        for v in g["videos"][:8]:
            meta = " ".join(x for x in (v.get("duration"), v.get("play")) if x)
            suffix = f"（{meta}）" if meta else ""
            lines.append(f"- [{v.get('platform_name', v.get('platform', ''))}] "
                         f"{v.get('title', '')}{suffix} — {v.get('url', '')}")
    else:
        lines.append("- 暂无视频结果")
    lines += ["", "## 参考链接", ""]
    if g.get("refs"):
        lines += [f"- [{r['title']}]({r['url']})" for r in g["refs"]]
    else:
        lines += ["- （暂无联网结果）"]
    return "\n".join(lines) + "\n"


def to_pptx(g, path):
    """生成 6 页左右的演示文稿。"""
    official = g.get("official") or {}
    slides = [
        ("这是什么", g.get("overview", [])[:6]),
        ("官网与获取", [
            f"官网：{official.get('url') or '未确认'}",
            f"来源：{official.get('confidence', '未知')}",
            "从官网下载，留意安装时的捆绑选项",
        ]),
        (g.get("usage_title", "使用方法"), g.get("usage_bullets", [])[:6]),
        ("实用技巧", g.get("tips", [])[:4]),
        ("视频教程", [f"{v.get('platform_name', '')}：{v.get('title', '')} — {v.get('url', '')}"
                     for v in (g.get("videos") or [])[:5]] or ["暂无视频结果"]),
        ("参考链接", [f"{r['title']} — {r['url']}" for r in g.get("refs", [])[:5]] or ["暂无"]),
    ]
    subtitle = "游戏玩法指南" if g.get("kind") == "game" else "软件使用指南"
    pptx_writer.write_deck(path, g.get("title", "NeoTry 指南"), slides, subtitle=subtitle)
    return path
