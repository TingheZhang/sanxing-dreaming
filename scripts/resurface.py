"""Pick a few unchanged sources to re-read in this run, so old evidence can meet new evidence.

Sources go in rotation: those looked at longest ago come first, ties are ordered by a hash seeded with
the DELTA.json bytes. The same inputs always give the same pick, and the caller cannot choose the seed.
A source counts as looked at when it was picked here or was added or changed in a scan.

Usage:
  python scripts/resurface.py --delta <DELTA.json> [--previous <last RESURFACED.json>]
                              [--prefix mem: --prefix lit:] [--count 4] > RESURFACED.json
--count applies to each prefix, so a large notes folder cannot crowd out the literature entries.
Pass the previous run's RESURFACED.json, otherwise the rotation starts over.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path


def pick(raw: bytes, previous: dict | None, prefixes: tuple[str, ...], count: int) -> dict:
    delta = json.loads(raw.decode("utf-8-sig"))
    project, scope, diff = delta["project"], delta["scope"], delta["diff"]
    last_seen, run = {}, 1
    if previous is not None:
        if (previous["project"], previous["scope"]) != (project, scope):
            raise ValueError("previous RESURFACED.json is for another project or scope")
        last_seen, run = dict(previous["last_seen"]), previous["run"] + 1
    seed = hashlib.sha256(raw).hexdigest()
    order = sorted(diff["unchanged"], key=lambda sid: (last_seen.get(sid, 0), hashlib.sha256(f"{seed}\0{sid}".encode()).hexdigest()))
    pools = {prefix: [sid for sid in order if sid.startswith(prefix)] for prefix in prefixes}
    selected = list(dict.fromkeys(sid for pool in pools.values() for sid in pool[:count]))
    for sid in (*selected, *diff["added"], *diff["changed"]):
        last_seen[sid] = run
    for sid in diff["removed"]:
        last_seen.pop(sid, None)
    return {"project": project, "scope": scope, "run": run, "seed": seed, "pool_size": {prefix: len(pool) for prefix, pool in pools.items()},
            "selected": selected, "last_seen": last_seen}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--delta", required=True)
    ap.add_argument("--previous")
    ap.add_argument("--prefix", action="append", help="ID prefix to draw from; repeatable (default: every source)")
    ap.add_argument("--count", type=int, default=4, help="sources to pick per prefix")
    a = ap.parse_args()
    try:
        if a.count < 1:
            raise ValueError("--count must be at least 1")
        previous = json.loads(Path(a.previous).read_text(encoding="utf-8-sig")) if a.previous else None
        result = pick(Path(a.delta).read_bytes(), previous, tuple(a.prefix or [""]), a.count)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"resurface: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
