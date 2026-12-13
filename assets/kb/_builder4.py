# -*- coding: utf-8 -*-
"""DBpedia 目录：DISTINCT 查询，一行一个官网，1 万条目标。"""
from __future__ import annotations

import gzip
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

EP = "https://dbpedia.org/sparql"
OUT = Path("assets/kb/catalog.json.gz")
META = Path("assets/kb/meta.json")
UA = "NeoTry-KB-Builder/4.0 (local catalog; polite)"
PAGE = 1000
TARGET = {"software": 7200, "game": 3200}
CLASS = {"game": "VideoGame", "software": "Software"}
BAD_HOSTS = ("wikipedia.org", "wikidata.org", "archive.org", "google.com",
             "facebook.com", "twitter.com", "youtube.com", "linkedin.com")

QUERY = """
SELECT DISTINCT ?s ?en ?home WHERE {
  ?s a <http://dbpedia.org/ontology/%(cls)s> ;
     <http://xmlns.com/foaf/0.1/homepage> ?home ;
     <http://www.w3.org/2000/01/rdf-schema#label> ?en .
  FILTER(lang(?en) = "en")
}
LIMIT %(limit)d OFFSET %(offset)d
"""


def fetch(cls, offset, limit=1000):
    q = QUERY % {"cls": cls, "limit": limit, "offset": offset}
    url = EP + "?query=" + urllib.parse.quote(q) + "&format=json"
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode("utf-8"))["results"]["bindings"]


def clean_url(url):
    url = (url or "").strip()
    if not url.startswith("http"):
        return ""
    parts = urllib.parse.urlparse(url)
    host = parts.netloc.lower()
    if not host or any(host == b or host.endswith("." + b) for b in BAD_HOSTS):
        return ""
    path = parts.path.rstrip("/")
    return f"{parts.scheme}://{host}{path}"


def uri_name(uri):
    slug = uri.rsplit("/", 1)[-1]
    slug = urllib.parse.unquote(slug).replace("_", " ")
    return re.sub(r"\s*\(.*?\)\s*$", "", slug).strip()


def main():
    entries = []
    seen_url = set()
    seen_uri = set()
    counts = {}
    for kind, cls in CLASS.items():
        got, offset, empty_pages = 0, 0, 0
        while got < TARGET[kind] and offset < 80000:
            try:
                rows = fetch(cls, offset, PAGE)
            except Exception as e:
                print("fetch fail", kind, offset, type(e).__name__, str(e)[:100], flush=True)
                time.sleep(5)
                offset += PAGE
                continue
            if not rows:
                break
            for row in rows:
                try:
                    uri = row["s"]["value"]
                    url = clean_url(row["home"]["value"])
                    name = (row.get("en") or {}).get("value", "").strip() or uri_name(uri)
                    if not name or len(name) > 80 or not url:
                        continue
                    if uri in seen_uri or url in seen_url:
                        continue
                    seen_uri.add(uri)
                    seen_url.add(url)
                    entries.append({"n": name, "e": name, "u": url, "v": "", "k": kind})
                    got += 1
                    if got >= TARGET[kind]:
                        break
                except Exception:
                    continue
            print(kind, "offset", offset, "rows", len(rows), "got", got, flush=True)
            offset += PAGE
            time.sleep(0.8)
        counts[kind] = got

    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "built": time.strftime("%Y-%m-%d %H:%M:%S"),
               "source": "DBpedia SPARQL (foaf:homepage, dbo:Software / dbo:VideoGame)",
               "counts": counts, "total": len(entries), "entries": entries}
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
