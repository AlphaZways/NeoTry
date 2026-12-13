# -*- coding: utf-8 -*-
import gzip
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "assets/kb")
import _builder4 as b

CAT = Path("assets/kb/catalog.json.gz")
with gzip.open(CAT, "rb") as f:
    payload = json.loads(f.read().decode("utf-8"))
entries = payload["entries"]
seen = {e["u"] for e in entries}
print("start", len(entries), flush=True)

for off in (10000, 11000, 12000, 13000):
    if len(entries) >= 10000:
        break
    try:
        rows = b.fetch("Software", off, 1000)
    except Exception as e:
        print("fail", off, type(e).__name__, flush=True)
        continue
    added = 0
    for row in rows:
        url = b.clean_url(row["home"]["value"])
        name = (row.get("en") or {}).get("value", "").strip() or b.uri_name(row["s"]["value"])
        if not name or len(name) > 80 or not url or url in seen:
            continue
        seen.add(url)
        entries.append({"n": name, "e": name, "u": url, "v": "", "k": "software"})
        added += 1
    print(off, len(rows), "added", added, "total", len(entries), flush=True)
    time.sleep(0.5)

payload["total"] = len(entries)
payload["counts"] = {k: sum(1 for e in entries if e["k"] == k) for k in ("software", "game")}
payload["built"] = time.strftime("%Y-%m-%d %H:%M:%S")
raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
with gzip.open(CAT, "wb", compresslevel=9) as f:
    f.write(raw)
Path("assets/kb/meta.json").write_text(json.dumps({
    "total": len(entries), "counts": payload["counts"], "built": payload["built"],
    "source": payload["source"], "bytes": CAT.stat().st_size,
}, ensure_ascii=False, indent=1), encoding="utf-8")
print("final", len(entries), CAT.stat().st_size, flush=True)
