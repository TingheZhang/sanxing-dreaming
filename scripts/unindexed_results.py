"""List result artifacts that entered the catalog without any note in the same catalog naming them.

Project trees often run ahead of memory: a finished experiment leaves summary files but no note yet.
For every source added in this scan whose file name looks like a result, take its parent directory
name and search the text of every note source for it. No hit -> unindexed result; read it and say so.

Usage:
  python scripts/unindexed_results.py --catalog <catalog.json> --delta <DELTA.json> --notes-prefix mem:
                                     [--out <run_dir/unindexed_results.json>]
"""
import argparse
import json
import re
from pathlib import Path

RESULT_NAME = re.compile(r"(^summary\.(json|csv)$|_summary\.(json|csv)$|_RESULT\.md$|^decision_table.*\.json$|^per_target\.csv$|^target_metrics\.csv$)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--delta", required=True)
    ap.add_argument("--notes-prefix", default="mem:")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    cat = json.loads(Path(a.catalog).read_text(encoding="utf-8-sig"))
    added = json.loads(Path(a.delta).read_text(encoding="utf-8-sig"))["diff"]["added"]
    root = Path(a.catalog).resolve().parent   # relative paths resolve as in evidence_delta.py
    paths = {s["id"]: root / s["path"] for s in cat["sources"] if "path" in s}
    missing = [sid for sid, path in paths.items() if sid.startswith(a.notes_prefix) and not path.is_file()]
    if missing:
        raise SystemExit(f"unindexed_results: note sources not found: {missing[:5]}")
    notes = {sid: path.read_text(encoding="utf-8", errors="replace")
             for sid, path in paths.items() if sid.startswith(a.notes_prefix)}
    found = {}
    for sid in added:
        path = paths.get(sid)
        if path is None or not RESULT_NAME.search(path.name):
            continue
        folder = path.parent.name
        found.setdefault(folder, []).append(sid)
    rows = []
    for folder, ids in sorted(found.items()):
        hits = sorted(n for n, t in notes.items() if folder in t)
        rows.append({"artifact_folder": folder, "added_result_files": len(ids), "notes_naming_it": hits[:5],
                     "status": "indexed" if hits else "UNINDEXED"})
    out = Path(a.out) if a.out else Path(a.delta).with_name("unindexed_results.json")
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    un = [r for r in rows if r["status"] == "UNINDEXED"]
    print(f"result folders added {len(rows)} | unindexed {len(un)} | out {out}")
    for r in un:
        print(f"  UNINDEXED {r['artifact_folder']} ({r['added_result_files']} result files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
