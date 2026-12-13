# -*- coding: utf-8 -*-
"""从 libs/tutorial_content.py 生成 helps/help.md（与程序内教程同源）。

用法：python tools/gen_help.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from libs import tutorial_content as TC  # noqa: E402


def main():
    out = ROOT / "helps" / "help.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    md = TC.render_markdown()
    out.write_text(md, "utf-8")
    print(f"wrote {out} ({len(md)} chars, {out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
