"""Check DREAM_CANDIDATES.json before the report is written.

The file is a JSON array of candidates, or an object whose "candidates" holds that array. Each candidate
needs id, claim, sources (catalog IDs), and status keep, park or drop. A kept one needs rank and against
(the strongest reason against it), a parked one reason and wake_condition, a dropped one reason.

Every candidate of the previous file stays in this one under its ID with "carried": true, whatever its
status, so a kept one is not forgotten and a dropped one is not dreamed again. Carried ones are left out
of the counts below. Bringing a dropped one back needs a new reason. "caller_decision" holds the caller's
own words and is carried word for word; a later decision is added to it. A "question" for the caller needs
a "recommendation", and at most three may be open.

Refused: more than 10 new candidates; four or more new candidates that all cite one source (the dream
never left a single note); and, when the catalog holds literature, fewer than two new candidates citing it.

Usage:
  python scripts/check_candidates.py --candidates <DREAM_CANDIDATES.json> [--catalog <catalog.json>]
                                     [--previous <last DREAM_CANDIDATES.json>] [--lit-prefix lit:]
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def rows_of(data: object) -> object:
    return data.get("candidates") if isinstance(data, dict) else data


def check_carried(rows: list, before: list) -> list[str]:
    """What is wrong with how `rows` carries the previous run's candidates."""
    errors = []
    now = {c["id"]: c for c in rows if isinstance(c, dict) and nonempty(c.get("id"))}
    old = {c["id"]: c for c in before if isinstance(c, dict) and nonempty(c.get("id"))}
    for cid, was in old.items():
        c = now.get(cid)
        if c is None:
            errors.append(f"{cid}: {was.get('status')} in the previous run but missing here")
            continue
        if c.get("carried") is not True:
            errors.append(f"{cid}: in the previous run, so it needs carried: true (a new candidate needs a new id)")
        if was.get("status") == "drop" and c.get("status") != "drop" and (
                not nonempty(c.get("reason")) or c["reason"] == was.get("reason")):
            errors.append(f"{cid}: dropped before; bringing it back needs a new reason naming the new evidence")
        said = was.get("caller_decision")
        if nonempty(said) and said not in str(c.get("caller_decision")):
            errors.append(f"{cid}: caller_decision must keep the earlier decision word for word")
    errors += [f"{cid}: carried but not in the previous file" for cid, c in now.items()
               if c.get("carried") is True and cid not in old]
    return errors


def check(data: object, catalog_ids: set[str] | None, lit_prefix: str, previous: object = None) -> tuple[list[str], Counter]:
    rows, before = rows_of(data), rows_of(previous)
    if not isinstance(rows, list) or (previous is not None and not isinstance(before, list)):
        return ["the file must be an array of candidates or an object with a candidates array"], Counter()
    errors, ids, ranks, new, asked = [], set(), [], [], 0
    for i, c in enumerate(rows):
        if not isinstance(c, dict):
            errors.append(f"candidate {i} is not an object")
            continue
        cid = c.get("id") if nonempty(c.get("id")) else f"#{i}"
        if not nonempty(c.get("id")) or c["id"] in ids:
            errors.append(f"{cid}: id missing or repeated")
        ids.add(c.get("id"))
        if not nonempty(c.get("claim")):
            errors.append(f"{cid}: claim missing")
        sources = c.get("sources")
        if not isinstance(sources, list) or not sources or not all(nonempty(s) for s in sources):
            errors.append(f"{cid}: sources must list the catalog IDs that prompted it")
            sources = []
        elif c.get("carried") is True and c.get("status") == "drop":
            pass                                                 # a closed record may outlive its sources
        elif catalog_ids is not None and (unknown := [s for s in sources if s not in catalog_ids]):
            errors.append(f"{cid}: sources not in the catalog: {unknown[:3]}")
        status = c.get("status")
        need = {"keep": ("against",), "park": ("reason", "wake_condition"), "drop": ("reason",)}.get(status)
        if need is None:
            errors.append(f"{cid}: status must be keep, park or drop")
        else:
            errors += [f"{cid}: {status} needs {field}" for field in need if not nonempty(c.get(field))]
        if status == "keep":
            ranks.append(c.get("rank"))
        if "caller_decision" in c and not nonempty(c["caller_decision"]):
            errors.append(f"{cid}: caller_decision must be the caller's words; leave it out until they decide")
        if "question" in c:
            asked += 1
            errors += [f"{cid}: a question needs {field}" for field in ("question", "recommendation") if not nonempty(c.get(field))]
        if c.get("carried") is not True:
            new.append(set(sources))
    if before is not None:
        errors += check_carried(rows, before)
    elif len(new) < sum(isinstance(c, dict) for c in rows):
        errors.append("carried candidates need the file they came from: pass it with --previous")
    if asked > 3:
        errors.append(f"{asked} open questions for the caller; ask at most 3")
    if ranks and sorted(r for r in ranks if isinstance(r, int)) != list(range(1, len(ranks) + 1)):
        errors.append(f"kept ranks must be 1..{len(ranks)}, got {ranks}")
    if len(new) > 10:
        errors.append(f"{len(new)} new candidates; write at most 10")
    if len(new) >= 4 and (shared := set.intersection(*new)):
        errors.append(f"all {len(new)} new candidates cite {sorted(shared)[0]}: dream from other sources too")
    lit = catalog_ids is not None and any(s.startswith(lit_prefix) for s in catalog_ids)
    if lit and len(new) >= 2 and sum(any(s.startswith(lit_prefix) for s in src) for src in new) < 2:
        errors.append(f"the catalog has literature but fewer than two new candidates cite a {lit_prefix} source")
    return errors, Counter(c.get("status") for c in rows if isinstance(c, dict))


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--catalog")
    ap.add_argument("--previous", help="the previous run's DREAM_CANDIDATES.json; required when there was one")
    ap.add_argument("--lit-prefix", default="lit:")
    a = ap.parse_args()
    try:
        data = json.loads(Path(a.candidates).read_text(encoding="utf-8-sig"))
        ids = {s["id"] for s in json.loads(Path(a.catalog).read_text(encoding="utf-8-sig"))["sources"]} if a.catalog else None
        previous = json.loads(Path(a.previous).read_text(encoding="utf-8-sig")) if a.previous else None
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"check_candidates: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    errors, counts = check(data, ids, a.lit_prefix, previous)
    print("candidates " + ", ".join(f"{k} {n}" for k, n in sorted(counts.items(), key=str)) + (" | ok" if not errors else ""))
    for e in errors:
        print("  " + e)
    return 2 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
