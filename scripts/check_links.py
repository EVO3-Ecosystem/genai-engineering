"""Check that every relative link and image in the root docs resolves to a real file.

Usage: python scripts/check_links.py [--root DIR]   (exit 1 on any broken reference)
Covers README.md, index.html, docs/*.html|md and notebooks/README.md. External URLs are skipped,
except raw.githubusercontent.com / github tree|blob URLs for this repo, which are mapped to
local paths.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["README.md", "index.html", "notebooks/README.md", "docs/*.html", "docs/*.md"]
MD = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)")
HTML = re.compile(r"""(?:src|href)=["']([^"']+)["']""", re.IGNORECASE)
GH = re.compile(
    r"https?://(?:raw\.githubusercontent\.com/[^/]+/genai-engineering/[^/]+|"
    r"github\.com/[^/]+/genai-engineering/(?:tree|blob)/[^/]+)/(.+)$"
)


def broken(root: Path) -> list[str]:
    bad = []
    for pattern in FILES:
        for f in sorted(root.glob(pattern)):
            text = f.read_text(encoding="utf-8", errors="ignore")
            for ref in MD.findall(text) + HTML.findall(text):
                ref = ref.split("#")[0].split("?")[0]
                if not ref or ref.startswith(("mailto:", "data:", "javascript:")):
                    continue
                m = GH.match(ref)
                if m:
                    target = root / m.group(1).rstrip("/")
                elif ref.startswith(("http://", "https://", "//")):
                    continue
                elif ref.startswith("/"):
                    target = root / ref.lstrip("/")
                else:
                    target = f.parent / ref
                if not target.exists():
                    bad.append(f"{f.relative_to(root)}: {ref}")
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=ROOT)
    bad = broken(ap.parse_args(argv).root)
    for b in bad:
        print("BROKEN", b)
    print(f"{len(bad)} broken reference(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
