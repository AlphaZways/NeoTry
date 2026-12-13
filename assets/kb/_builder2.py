# -*- coding: utf-8 -*-
"""构建知识库目录（10k 量级）：

1. WDQS 各查一次软件/游戏「条目 + 官网」（只取两列，查询轻）；
2. 用 Wikidata API 批量取标签（zh/en）与开发商（P178）；
3. 去重、清洗后写入 assets/kb/catalog.json.gz。
"""
from __future__ import annotations

import gzip
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path("assets/kb/catalog.json.gz")
META = Path("assets/kb/meta.json")
UA = "NeoTry-KB-Builder/2.0 (local catalog)"
WDQS = "https://query.wikidata.org/sparql"
API = "https://www.wikidata.org/w/api.php"

LIST_QUERY = """
SELECT ?item ?official WHERE {
  ?item wdt:P31 wd:%(qid)s .
  ?item wdt:P856 ?official .
}
LIMIT %(limit)d
"""

KINDS = [("software", "Q7397", 9000), ("game", "Q7889", 4000)]


def http_json(url, timeout=120):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def wdqs_list(qid, limit):
    last = None
    for attempt in range(8):
        try:
            url = WDQS + "?format=json&query=" + urllib.parse.quote(
                LIST_QUERY % {"qid": qid, "limit": limit})
            data = http_json(url, timeout=180)
            return data["results"]["bindings"]
        except Exception as e:
            last = e
            print("wdqs", type(e).__name__, str(e)[:80], "attempt", attempt, flush=True)
            time.sleep(61)
    raise last


def wbget(ids):
    """批量取实体（每次最多 50 个）。"""
    out = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        params = {
            "action": "wbgetentities", "format": "json", "ids": "|".join(chunk),
            "props": "labels|claims", "languages": "zh|en", "languagefallback": "1",
        }
        url = API + "?" + urllib.parse.urlencode(params)
        try:
            data = http_json(url, timeout=60)
            out.update(data.get("entities", {}))
        except Exception as e:
            print("api fail", str(e)[:80], flush=True)
        time.sleep(0.15)
        if i % 1000 == 0:
            print("labels", i, "/", len(ids), flush=True)
    return out


def label(entity):
    labels = entity.get("labels") or {}
    zh = (labels.get("zh") or {}).get("value")
    en = (labels.get("en") or {}).get("value")
    return zh or en or "", en or zh or ""


def clean_url(url):
    url = (url or "").strip()
    if not url.startswith("http"):
        return ""
    return re.sub(r"[?#].*$", "", url).rstrip("/")


def main():
    rows = []
    seen = set()
    for kind, qid, limit in KINDS:
        print("query", kind, flush=True)
        try:
            batch = wdqs_list(qid, limit)
        except Exception as e:
            print("query failed", kind, e, flush=True)
            batch = []
        print(kind, "rows", len(batch), flush=True)
        for row in batch:
            try:
                item = row["item"]["value"]
                qid_key = item.rsplit("/", 1)[-1]
                url = clean_url(row["official"]["value"])
                if not url or qid_key in seen:
                    continue
                seen.add(qid_key)
                rows.append({"q": qid_key, "u": url, "k": kind})
            except Exception:
                continue
        time.sleep(61)

    print("fetch labels for", len(rows), flush=True)
    qids = [r["q"] for r in rows]
    entities = wbget(qids)

    dev_ids = []
    for r in rows:
        ent = entities.get(r["q"]) or {}
        claims = (ent.get("claims") or {}).get("P178") or []
        for claim in claims[:1]:
            try:
                dev_ids.append(claim["mainsnak"]["datavalue"]["value"]["id"])
            except Exception:
                pass
    dev_ids = list(dict.fromkeys(dev_ids))
    print("developers", len(dev_ids), flush=True)
    dev_ent = wbget(dev_ids) if dev_ids else {}

    entries, seen_url = [], set()
    for r in rows:
        ent = entities.get(r["q"]) or {}
        zh, en = label(ent)
        name = zh or en
        if not name or re.fullmatch(r"Q\d+", name) or len(name) > 80:
            continue
        if r["u"] in seen_url:
            continue
        dev = ""
        claims = (ent.get("claims") or {}).get("P178") or []
        for claim in claims[:1]:
            try:
                did = claim["mainsnak"]["datavalue"]["value"]["id"]
                dev = label(dev_ent.get(did) or {})[0]
                if dev:
                    break
            except Exception:
                pass
        entries.append({"n": name, "e": en or name, "u": r["u"],
                        "v": dev[:80], "k": r["k"]})
        seen_url.add(r["u"])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "built": time.strftime("%Y-%m-%d %H:%M:%S"),
               "source": "Wikidata (WDQS P856 + wbgetentities labels)",
               "counts": {k: sum(1 for e in entries if e["k"] == k) for k, _, _ in KINDS},
               "total": len(entries), "entries": entries}
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(OUT, "wb", compresslevel=9) as f:
        f.write(raw)
    META.write_text(json.dumps({
        "total": len(entries), "counts": payload["counts"],
        "built": payload["built"], "source": payload["source"],
        "bytes": OUT.stat().st_size,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT, len(entries), "entries", OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
