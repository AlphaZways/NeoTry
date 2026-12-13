# -*- coding: utf-8 -*-
"""把目录补到 1 万条：DBpedia 的 OFFSET 分页不稳，扫描多个偏移取未收录条目。"""
import gzip
import json
import time
import urllib.parse
from pathlib import Path

import _builder4 as b

CAT = Path("assets/kb/catalog.json.gz")
TARGET_TOTAL = 10400


def load():
    with gzip.open(CAT, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def main():
    payload = load()
    entries = payload["entries"]
    seen_url = {e["u"] for e in entries}
    seen_uri = set()
    print("start", len(entries))

    def add_rows(rows, kind):
        added = 0
        for row in rows:
            url = b.clean_url(row["home"]["value"])
            name = (row.get("en") or {}).get("value", "").strip() or b.uri_name(row["s"]["value"])
            if not name or len(name) > 80 or not url or url in seen_url:
                continue
            seen_url.add(url)
            entries.append({"n": name, "e": name, "u": url, "v": "", "k": kind})
            added += 1
        return added

    for kind, cls, start in (("software", "Software", 10000),
                             ("game", "VideoGame", 8000)):
        for off in range(start, start + 30000, 1000):
            if len(entries) >= TARGET_TOTAL:
                break
            try:
                rows = b.fetch(cls, off, 1000)
            except Exception as e:
                print(kind, off, "fail", type(e).__name__, str(e)[:60], flush=True)
                time.sleep(3)
                continue
            if not rows:
                continue
            added = add_rows(rows, kind)
            print(kind, off, "rows", len(rows), "added", added, "total", len(entries), flush=True)
            time.sleep(0.7)

    payload["entries"] = entries
    payload["total"] = len(entries)
    payload["counts"] = {k: sum(1 for e in entries if e["k"] == k) for k in ("software", "game")}
    payload["built"] = time.strftime("%Y-%m-%d %H:%M:%S")
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(CAT, "wb", compresslevel=9) as f:
        f.write(raw)
    meta = Path("assets/kb/meta.json")
    meta.write_text(json.dumps({
        "total": len(entries), "counts": payload["counts"],
        "built": payload["built"], "source": payload["source"],
        "bytes": CAT.stat().st_size,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("final", len(entries), CAT.stat().st_size)


if __name__ == "__main__":
    main()
