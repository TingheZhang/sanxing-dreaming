"""Turn a canonical L2 literature note into one catalog source per LIT entry.

Each `### LIT-...` section becomes {"id": "<prefix>LIT-...", "revision": "sha256:<section hash>"}.
The split and hash match platform-core-ops research_memory_sync.py, so the fingerprint equals that
entry's protected_record_sha256 and the evidence-delta scan shows which literature entries changed.

Usage:
  python scripts/literature_sources.py --l2 <literature.md> [--prefix lit:] > lit_sources.json
Append the printed array to catalog.json "sources".
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SECTION = re.compile(r"(?m)(?=^### LIT-[A-Za-z0-9_-]+\b)")


def sources(raw: bytes, prefix: str) -> list[dict]:
    out, seen = [], set()
    for section in SECTION.split(raw.decode("utf-8"))[1:]:
        key = re.match(r"### (LIT-[A-Za-z0-9_-]+)", section)[1]
        if key in seen:
            raise ValueError(f"duplicate canonical LIT ID: {key}")
        seen.add(key)
        out.append({"id": prefix + key, "revision": "sha256:" + hashlib.sha256(section.encode()).hexdigest()})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--l2", required=True)
    ap.add_argument("--prefix", default="lit:")
    a = ap.parse_args()
    try:
        rows = sources(Path(a.l2).read_bytes(), a.prefix)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"literature_sources: {exc}", file=sys.stderr)
        return 2
    if not rows:
        print("literature_sources: no ### LIT- sections found", file=sys.stderr)
        return 2
    print(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
