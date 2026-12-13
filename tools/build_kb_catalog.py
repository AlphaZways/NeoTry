# -*- coding: utf-8 -*-
"""用 QLever 端点抓取软件/游戏官网，生成知识库。"""
from __future__ import annotations

import gzip
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ENDPOINT = "https://qlever.cs.uni-freiburg.de/api/wikidata"
OUT = Path("assets/kb/catalog.json.gz")
META = Path("assets/kb/meta.json")
UA = "NeoTry-KB-Builder/1.1 (local catalog build)"
PAGE = 2500
MAX_PER_KIND = 14000

TEMPLATE = """
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?item ?itemLabel ?enLabel ?devLabel ?devEnLabel ?official WHERE {
  ?item wdt:P31 wd:%(qid)s .
  ?item wdt:P856 ?official .
  OPTIONAL { ?item wdt:P178 ?dev . }
  OPTIONAL { ?item rdfs:label ?itemLabel . FILTER(lang(?itemLabel) = "zh") }
  OPTIONAL { ?item rdfs:label ?enLabel . FILTER(lang(?enLabel) = "en") }
  OPTIONAL { ?dev rdfs:label ?devLabel . FILTER(lang(?devLabel) = "zh") }
  OPTIONAL { ?dev rdfs:label ?devEnLabel . FILTER(lang(?devEnLabel) = "en") }
}
ORDER BY ?item
LIMIT %(limit)d OFFSET %(offset)d
"""

KINDS = [("software", "Q7397"), ("game", "Q7889")]


def fetch(qid, offset, limit):
    query = TEMPLATE % {"qid": qid, "limit": limit, "offset": offset}
    url = ENDPOINT + "?query=" + urllib.parse.quote(query)
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode("utf-8"))["results"]["bindings"]


def clean_url(url):
    url = (url or "").strip()
    if not url.startswith("http"):
        return ""
    url = re.sub(r"[?#].*$", "", url)
    return url.rstrip("/")


def main():
    entries = {}
    seen_url = set()
    counts = {}
    for kind, qid in KINDS:
        got = 0
        offset = 0
        while offset < MAX_PER_KIND:
            try:
                rows = fetch(qid, offset, PAGE)
            except Exception as e:
                print("page fail", kind, offset, e, flush=True)
                break
            if not rows:
                break
            for row in rows:
                try:
                    item = row["item"]["value"]
                    url = clean_url(row["official"]["value"])
                    if not url:
                        continue
                    key = item.rsplit("/", 1)[-1]
                    if key in entries or url in seen_url:
                        continue
                    zh = (row.get("itemLabel") or {}).get("value", "").strip()
                    en = (row.get("enLabel") or {}).get("value", "").strip()
                    name = zh or en
                    if not name or re.fullmatch(r"Q\d+", name) or len(name) > 80:
                        continue
                    dev = (row.get("devEnLabel") or {}).get("value", "").strip() \
                        or (row.get("devLabel") or {}).get("value", "").strip()
                    entries[key] = {"n": name, "e": en or name, "u": url,
                                    "v": dev[:80], "k": kind}
                    seen_url.add(url)
                    got += 1
                except Exception:
                    continue
            print(kind, "offset", offset, "rows", len(rows), "new", got, flush=True)
            offset += PAGE
            time.sleep(0.6)
        counts[kind] = got

    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "built": time.strftime("%Y-%m-%d %H:%M:%S"),
               "source": "Wikidata via QLever SPARQL (P856 official website)",
               "counts": counts, "total": len(entries),
               "entries": list(entries.values())}
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(OUT, "wb", compresslevel=9) as f:
        f.write(raw)
    META.write_text(json.dumps({
        "total": len(entries), "counts": counts, "built": payload["built"],
        "source": payload["source"], "bytes": OUT.stat().st_size,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT, len(entries), "entries", OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
