# -*- coding: utf-8 -*-
"""搜索并下载文件：需遵守目标站点 robots/ToS，内置限速与 UA，默认关闭自动爬取"""
import os, re, time, urllib.parse, urllib.request, html
from pathlib import Path

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 NeoTry/1.0"

def _opener(proxy=None, timeout=20):
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener(*handlers)

def search(query, engine="bing", limit=10, proxy=None, delay=1.0):
    """返回 [{'title','url','snippet'}]；解析 HTML，站点改版可能失效"""
    q = urllib.parse.quote_plus(query)
    urls = {"bing": f"https://www.bing.com/search?q={q}&count={limit}",
            "duckduckgo": f"https://duckduckgo.com/html/?q={q}",
            "google": f"https://www.google.com/search?q={q}&num={limit}"}
    if engine not in urls:
        raise ValueError("engine 需为 bing/duckduckgo/google")
    req = urllib.request.Request(urls[engine], headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    page = _opener(proxy).open(req, timeout=25).read().decode("utf-8", "replace")
    time.sleep(delay)
    out = []
    if engine == "bing":
        for m in re.finditer(r'<h2><a[^>]*href="([^"]+)"[^>]*>(.*?)</a></h2>\s*<p[^>]*>(.*?)</p>', page, re.S):
            out.append({"title": html.unescape(re.sub(r"<.*?>", "", m.group(2))),
                        "url": m.group(1), "snippet": html.unescape(re.sub(r"<.*?>", "", m.group(3)))})
    else:
        for m in re.finditer(r'href="([^"]+)"[^>]*>(.*?)</a>', page, re.S):
            u = m.group(1)
            if u.startswith("/"):
                continue
            out.append({"title": html.unescape(re.sub(r"<.*?>", "", m.group(2)))[:120], "url": u, "snippet": ""})
    return out[:limit]

def crawl_files(url, patterns=("*.exe", "*.zip", "*.7z", "*.pdf"), out_dir="downloads",
                depth=1, limit=50, proxy=None, delay=1.5):
    """从页面中按通配抓取链接并下载（浅层爬取）"""
    import fnmatch
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    page = _opener(proxy).open(req, timeout=25).read().decode("utf-8", "replace")
    links = set(re.findall(r'href=["\']([^"\']+)["\']', page))
    got = []
    for l in links:
        name = urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(l).path))
        if any(fnmatch.fnmatch(name.lower(), p) for p in patterns):
            full = urllib.parse.urljoin(url, l)
            try:
                got.append(download(full, out_dir / name, proxy=proxy, delay=delay))
            except Exception as e:
                print("下载失败", full, e)
            if len(got) >= limit:
                break
    return got

def download(url, dest, proxy=None, timeout=30, resume=True, expected_sha256=None,
             progress=None, delay=0.0):
    """断点续传下载 + 可选 sha256 校验"""
    dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    pos = dest.stat().st_size if resume and dest.exists() else 0
    headers = {"User-Agent": UA}
    if pos:
        headers["Range"] = f"bytes={pos}-"
    req = urllib.request.Request(url, headers=headers)
    resp = _opener(proxy).open(req, timeout=timeout)
    total = int(resp.headers.get("Content-Length", 0)) + (pos if resume else 0)
    mode = "ab" if (resume and pos and resp.status == 206) else "wb"
    done = pos if mode == "ab" else 0
    with open(dest, mode) as f:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            f.write(chunk); done += len(chunk)
            if progress:
                progress(done, total)
    if delay:
        time.sleep(delay)
    if expected_sha256:
        from . import hasher
        got = hasher.hash_file(dest, "sha256")
        if got.lower() != expected_sha256.lower():
            raise ValueError(f"sha256 校验失败: 期望 {expected_sha256} 实际 {got}")
    return dest