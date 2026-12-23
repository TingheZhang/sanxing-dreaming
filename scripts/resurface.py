"""Pick sources to re-read in this run: a few unchanged ones, so old evidence can meet new evidence,
and a few from the backlog of added or changed sources that earlier runs left unreviewed.

Unchanged sources go in rotation: those looked at longest ago come first. The backlog drains oldest
first, changed before added, because an edited old note can carry a correction. Ties are ordered by a
hash seeded with the DELTA.json bytes, so the same inputs always give the same pick and the caller
cannot choose the seed. A source counts as looked at when it was picked here or was added or changed in
a scan; it stays in the backlog until a scan shows it unchanged, that is, until a checkpoint accepted it.

Usage:
  python scripts/resurface.py --delta <DELTA.json> [--previous <last RESURFACED.json>]
                              [--prefix mem: --prefix lit:] [--count 4] [--backlog 5] > RESURFACED.json
--count and --backlog apply to each prefix, so a large notes folder cannot crowd out the literature.
Pass the previous run's RESURFACED.json, otherwise the rotation and the backlog ages start over.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path


def pick(raw: bytes, previous: dict | None, prefixes: tuple[str, ...], count: int, backlog: int) -> dict:
    delta = json.loads(raw.decode("utf-8-sig"))
    project, scope, diff = delta["project"], delta["scope"], delta["diff"]
    last_seen, pending, run = {}, {}, 1
    if previous is not None:
        if (previous["project"], previous["scope"]) != (project, scope):
            raise ValueError("previous RESURFACED.json is for another project or scope")
        last_seen, run = dict(previous["last_seen"]), previous["run"] + 1
        pending = dict(previous.get("pending_since", {}))        # absent in files from 0.8.1 and earlier
    seed = hashlib.sha256(raw).hexdigest()

    def tie(sid: str) -> str:
        return hashlib.sha256(f"{seed}\0{sid}".encode()).hexdigest()

    open_ids = [*diff["changed"], *diff["added"]]
    pending = {sid: pending.get(sid, run) for sid in open_ids}  # accepted or removed sources leave the backlog
    order = sorted(diff["unchanged"], key=lambda sid: (last_seen.get(sid, 0), tie(sid)))
    queue = sorted(open_ids, key=lambda sid: (pending[sid], sid not in diff["changed"], tie(sid)))
    pools = {prefix: [sid for sid in order if sid.startswith(prefix)] for prefix in prefixes}
    queues = {prefix: [sid for sid in queue if sid.startswith(prefix)] for prefix in prefixes}
    selected = list(dict.fromkeys(sid for pool in pools.values() for sid in pool[:count]))
    backlog_selected = list(dict.fromkeys(sid for q in queues.values() for sid in q[:backlog]))
    for sid in (*selected, *open_ids):
        last_seen[sid] = run
    for sid in diff["removed"]:
        last_seen.pop(sid, None)
    return {"project": project, "scope": scope, "run": run, "seed": seed,
            "pool_size": {prefix: len(pool) for prefix, pool in pools.items()}, "selected": selected,
            "backlog_size": {prefix: len(q) for prefix, q in queues.items()}, "backlog_selected": backlog_selected,
            "last_seen": last_seen, "pending_since": pending}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--delta", required=True)
    ap.add_argument("--previous")
    ap.add_argument("--prefix", action="append", help="ID prefix to draw from; repeatable (default: every source)")
    ap.add_argument("--count", type=int, default=4, help="unchanged sources to pick per prefix")
    ap.add_argument("--backlog", type=int, default=5, help="backlogged added or changed sources to pick per prefix")
    a = ap.parse_args()
    try:
        if a.count < 1 or a.backlog < 0:
            raise ValueError("--count must be at least 1 and --backlog at least 0")
        previous = json.loads(Path(a.previous).read_text(encoding="utf-8-sig")) if a.previous else None
        result = pick(Path(a.delta).read_bytes(), previous, tuple(a.prefix or [""]), a.count, a.backlog)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"resurface: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
