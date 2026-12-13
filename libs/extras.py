# -*- coding: utf-8 -*-
"""资源库 / 加密保险箱 / ZIP 密码恢复。"""
from __future__ import annotations

import itertools
import tempfile
import urllib.parse
import zipfile
from pathlib import Path

from . import archiver, crypto, webinfo

CATEGORIES = {
    "软件": [
        ("微软商店", "https://apps.microsoft.com/search?query={q}"),
        ("GitHub", "https://github.com/search?q={q}&type=repositories"),
        ("官网搜索", "https://www.bing.com/search?q={q}%20%E5%AE%98%E7%BD%91"),
        ("Steam 商店", "https://store.steampowered.com/search/?term={q}"),
    ],
    "游戏": [
        ("Steam 商店", "https://store.steampowered.com/search/?term={q}"),
        ("Epic 商店", "https://store.epicgames.com/zh-CN/browse?q={q}"),
        ("GOG", "https://www.gog.com/en/games?query={q}"),
        ("B 站攻略/地图", "https://search.bilibili.com/all?keyword={q}%20%E6%94%BB%E7%95%A5"),
        ("Wiki 地图", "https://www.bing.com/search?q={q}%20wiki%20map"),
    ],
    "小说": [
        ("起点中文网", "https://www.qidian.com/search?kw={q}"),
        ("晋江文学城", "https://www.jjwxc.net/search.php?kw={q}"),
        ("豆瓣读书", "https://search.douban.com/book/subject_search?search_text={q}"),
        ("微信读书", "https://weread.qq.com/"),
    ],
    "漫画": [
        ("腾讯动漫", "https://ac.qq.com/Comic/searchList/search?k={q}"),
        ("哔哩哔哩漫画", "https://manga.bilibili.com/search?from=bh5&keyword={q}"),
        ("快看漫画", "https://www.kuaikanmanhua.com/search?keyword={q}"),
    ],
    "动画": [
        ("B 站番剧", "https://search.bilibili.com/bangumi?keyword={q}"),
        ("爱奇艺动漫", "https://so.iqiyi.com/so/q_{q}"),
        ("腾讯视频动漫", "https://v.qq.com/x/search/?q={q}"),
        ("Bangumi", "https://bgm.tv/subject_search/{q}"),
    ],
    "电影": [
        ("豆瓣电影", "https://search.douban.com/movie/subject_search?search_text={q}"),
        ("TMDB", "https://www.themoviedb.org/search?query={q}"),
        ("爱奇艺", "https://so.iqiyi.com/so/q_{q}"),
        ("腾讯视频", "https://v.qq.com/x/search/?q={q}"),
    ],
    "音乐": [
        ("网易云音乐", "https://music.163.com/#/search/m/?s={q}"),
        ("QQ 音乐", "https://y.qq.com/n/ryqq/search?w={q}"),
        ("酷狗音乐", "https://www.kugou.com/yy/html/search.html#searchType=song&searchKeyWord={q}"),
        ("Spotify", "https://open.spotify.com/search/{q}"),
    ],
    "地图 / 攻略": [
        ("高德地图", "https://www.amap.com/search?query={q}"),
        ("Bing 地图", "https://www.bing.com/maps?q={q}"),
        ("B 站地图攻略", "https://search.bilibili.com/all?keyword={q}%20%E5%9C%B0%E5%9B%BE"),
    ],
}

CATEGORY_KEYS = list(CATEGORIES.keys())


def resource_links(query, category="游戏"):
    q = urllib.parse.quote(str(query or "").strip())
    out = []
    for name, tmpl in CATEGORIES.get(category, CATEGORIES["游戏"]):
        out.append({"name": name, "url": tmpl.format(q=q), "kind": "platform"})
    return out


def search_resources(query, category="游戏", timeout=6.0):
    query = str(query or "").strip()
    links = resource_links(query, category)
    try:
        web = webinfo.search_web(f"{query} {category} 攻略 指南 地图 正版", limit=12,
                                 timeout=timeout)
    except Exception:
        web = []
    try:
        from . import videos as _videos
        vids = _videos.search_videos(f"{query} {category} 教程", timeout=timeout, limit=6)
    except Exception:
        vids = []
    seen = {l["url"] for l in links}
    for hit in vids:
        if hit.get("url") and hit["url"] not in seen:
            seen.add(hit["url"])
            links.append({"name": "[视频] " + hit.get("title", "")[:52],
                          "url": hit["url"], "kind": "video"})
    for hit in web:
        url = hit.get("url", "")
        if url and url not in seen:
            seen.add(url)
            links.append({"name": hit.get("title", "")[:60], "url": url, "kind": "web"})
    return {"query": query, "category": category, "links": links}


# ------------------------------------------------------------------ 保险箱
def vault_pack(folder, password, out=None, progress=None):
    """把文件夹压缩 + 加密成未知扩展名的单个文件（.neox）。"""
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError("请选择文件夹")
    out = Path(out) if out else folder.parent / (folder.name + ".neox")
    tmp = Path(tempfile.mktemp(suffix=".zip"))
    try:
        archiver.compress([folder], tmp, fmt="zip", level=6, progress=progress)
        crypto.encrypt_file(tmp, out, password)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return out


def vault_unpack(path, password, dest_dir):
    """还原 .neox：解密到临时 zip 后解压。"""
    path = Path(path)
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mktemp(suffix=".zip"))
    try:
        crypto.decrypt_file(path, tmp, password)
        archiver.extract(tmp, dest)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return dest


# ------------------------------------------------------------------ ZIP 密码
def zip_info(path):
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        enc = any(i.flag_bits & 0x1 for i in infos)
        aes = any(i.compress_type == 99 or (i.flag_bits & 0x40) for i in infos)
        return {"entries": len(infos), "encrypted": enc, "aes": aes,
                "first": infos[0].filename if infos else ""}


def _test_password(zf, pwd):
    info = zf.infolist()[0]
    try:
        with zf.open(info, pwd=pwd) as f:
            f.read(1)
        return True
    except Exception:
        return False


def crack_zip(path, wordlist=None, charset="", minlen=1, maxlen=4,
              stop=None, progress=None):
    """恢复 ZipCrypto 密码；返回密码或 None。仅用于自己的压缩包。"""
    info = zip_info(path)
    if not info["encrypted"]:
        raise ValueError("该压缩包没有密码")
    if info["aes"]:
        raise ValueError("AES 加密 ZIP 暂不支持暴力恢复（仅支持传统 ZipCrypto）")
    tried = 0
    with zipfile.ZipFile(path) as z:
        if wordlist:
            for line in Path(wordlist).read_text(encoding="utf-8", errors="ignore").splitlines():
                if stop and stop.is_set():
                    return None
                pwd = line.strip()
                if not pwd:
                    continue
                tried += 1
                if progress and tried % 200 == 0:
                    progress(tried, pwd)
                if _test_password(z, pwd.encode("utf-8")):
                    return pwd
            return None
        chars = charset or "0123456789abcdefghijklmnopqrstuvwxyz"
        for length in range(minlen, maxlen + 1):
            for combo in itertools.product(chars, repeat=length):
                if stop and stop.is_set():
                    return None
                tried += 1
                pwd = "".join(combo)
                if progress and tried % 200 == 0:
                    progress(tried, pwd)
                if _test_password(z, pwd.encode("utf-8")):
                    return pwd
    return None
