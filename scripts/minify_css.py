"""Minify pulse.css into pulse.min.css, and pulse-integrations.css into
pulse-integrations.min.css (pure Python, no dependencies).

Usage:  python scripts/minify_css.py [--check]

Deliberately conservative: it strips comments and whitespace that CSS never
needs (around { } ; , and after :) and leaves strings untouched. With
--check it exits non-zero when pulse.min.css is out of date.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

CSS_DIR = Path(__file__).resolve().parent.parent / "src/pulse_admin/static/pulse_admin/css"
SOURCE = CSS_DIR / "pulse.css"
TARGET = CSS_DIR / "pulse.min.css"
FILES = [
    (SOURCE, TARGET),
    (CSS_DIR / "pulse-integrations.css", CSS_DIR / "pulse-integrations.min.css"),
]

_TOKENS = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|/\*.*?\*/', re.S)


def _squeeze(chunk: str) -> str:
    chunk = re.sub(r"\s+", " ", chunk)
    chunk = re.sub(r" ?([{};,]) ?", r"\1", chunk)
    chunk = re.sub(r": ", ":", chunk)
    return chunk.replace(";}", "}")


def minify(css: str) -> str:
    out, last = [], 0
    for match in _TOKENS.finditer(css):
        out.append(_squeeze(css[last : match.start()]))
        token = match.group()
        if not token.startswith("/*"):
            out.append(token)
        last = match.end()
    out.append(_squeeze(css[last:]))
    # Joining chunks can leave a space next to a brace or ";}" pair.
    return _squeeze("".join(out)).strip() + "\n"


def main(argv: list[str]) -> int:
    stale = 0
    for source, target in FILES:
        result = minify(source.read_text(encoding="utf-8"))
        if "--check" in argv:
            current = target.read_text(encoding="utf-8") if target.exists() else ""
            if current != result:
                print(f"{target.name} is out of date: run python scripts/minify_css.py")
                stale = 1
            continue
        target.write_text(result, encoding="utf-8")
        print(f"{target.name}: {len(result):,} bytes (from {source.stat().st_size:,})")
    return stale


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
