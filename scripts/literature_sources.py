"""Find the project's L2 literature layer and turn it into one catalog source per LIT entry.

The layer has no fixed file name, so --notes finds it by content: every .md file below the folder that has
`### LIT-...` sections. Give it the folder of one project, not a notes root shared by several projects.
Each section becomes {"id": "<prefix>LIT-...", "revision": "sha256:<section hash>", "note": <file>} plus
"grade" when the entry records `evidence_grade`; the scan ignores the last two.
The split and hash match platform-core-ops research_memory_sync.py, so the fingerprint equals that
entry's protected_record_sha256 and the evidence-delta scan shows which literature entries changed.

Usage:
  python scripts/literature_sources.py --notes <project notes folder> [--prefix lit:] > lit_sources.json
  python scripts/literature_sources.py --l2 <literature.md> [--prefix lit:] > lit_sources.json
With --notes a project without a literature layer gives [] and exit code 0.
Append the printed array to catalog.json "sources".
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

SECTION = re.compile(r"(?m)(?=^### LIT-[A-Za-z0-9_-]+\b)")
GRADE = re.compile(r"(?m)^\s*- `?evidence_grade`?\s*[:：]\s*`?(\w+)")


def sources(notes: dict[str, bytes], prefix: str) -> list[dict]:
    out, seen = [], {}
    for note, raw in notes.items():
        for section in SECTION.split(raw.decode("utf-8"))[1:]:
            key = re.match(r"### (LIT-[A-Za-z0-9_-]+)", section)[1]
            if key in seen:
                raise ValueError(f"duplicate canonical LIT ID: {key} in {seen[key]!r} and {note!r}; pass the canonical note with --l2")
            seen[key] = note
            row = {"id": prefix + key, "revision": "sha256:" + hashlib.sha256(section.encode()).hexdigest(), "note": note}
            grade = GRADE.search(section)
            out.append({**row, "grade": grade[1]} if grade else row)
    return out


def discover(folder: Path) -> dict[str, bytes]:
    if not folder.is_dir():
        raise ValueError(f"not a folder: {folder}")
    found = {}
    for path in sorted(folder.rglob("*.md")):
        rel = path.relative_to(folder)
        if path.is_file() and not any(part.startswith(".") for part in rel.parts):   # .trash, .git, editor backups
            raw = path.read_bytes()
            if re.search(rb"(?m)^### LIT-[A-Za-z0-9_-]", raw):
                found[rel.as_posix()] = raw
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--notes", help="notes folder of one project; finds the L2 note by content")
    where.add_argument("--l2", help="the canonical L2 note, when it is known")
    ap.add_argument("--prefix", default="lit:")
    a = ap.parse_args()
    try:
        notes = discover(Path(a.notes)) if a.notes else {Path(a.l2).name: Path(a.l2).read_bytes()}
        rows = sources(notes, a.prefix)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"literature_sources: {exc}", file=sys.stderr)
        return 2
    if not rows and a.l2:
        print("literature_sources: no ### LIT- sections found", file=sys.stderr)
        return 2
    grades = ", ".join(f"{k} {n}" for k, n in Counter(r.get("grade", "unrecorded") for r in rows).most_common())
    print(f"literature_sources: {len(rows)} entries in {len(notes)} notes" + (f" ({grades})" if rows else "; no L2 layer found"),
          file=sys.stderr)
    print(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
