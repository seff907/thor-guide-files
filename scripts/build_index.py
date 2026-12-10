"""Rebuild index.json from the guides/ folder.

The Thor Guides app reads index.json to find new and changed guides.
Run from the repo root: python3 scripts/build_index.py
"""
import hashlib
import html
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDES = ROOT / "guides"


def title_of(text, fallback):
    m = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    t = html.unescape(m.group(1)).strip() if m else ""
    return re.sub(r"\s+", " ", t) or fallback


def updated_of(path):
    # Last commit that touched the file; falls back to empty for uncommitted files.
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cI", "--", str(path.relative_to(ROOT))],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        out = ""
    return out


def main():
    entries = []
    for p in sorted(GUIDES.glob("*.htm*")):
        raw = p.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        entries.append({
            "file": p.name,
            "path": f"guides/{p.name}",
            "title": title_of(text, p.stem),
            "updated": updated_of(p),
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        })
    index = {"version": 1, "guides": entries}
    (ROOT / "index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"index.json: {len(entries)} guide(s)")


if __name__ == "__main__":
    main()
