"""Tell a run how much of its target time is used, because an agent cannot feel time pass.

The first call starts the clock. Call it again after every round of work: CONTINUE means start another
round, WRAP_UP means only the time to write the report is left. Every call is logged with its note.

Usage:
  python scripts/run_clock.py --clock <run_dir>/CLOCK.json --minutes 30             start
  python scripts/run_clock.py --clock <run_dir>/CLOCK.json --note "<what was done>"  after each round
  python scripts/run_clock.py --clock <run_dir>/CLOCK.json --stop-early "<why nothing useful is left>"
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPORT_SHARE = 0.15   # of the target, kept for the report, the checks and the checkpoint


def tick(path: Path, minutes: float | None, note: str, stop_early: str | None) -> str:
    now = datetime.now(timezone.utc)
    if path.exists():
        clock = json.loads(path.read_text(encoding="utf-8-sig"))
        if minutes is not None and minutes != clock["target_minutes"]:
            raise ValueError("the clock is running; its target cannot be changed")
    elif minutes is None or not 0 < minutes < float("inf"):
        raise ValueError("start the clock with --minutes above 0")
    else:
        clock = {"started_at": now.isoformat(timespec="seconds"), "target_minutes": minutes, "log": []}
    if stop_early is not None and not stop_early.strip():
        raise ValueError("--stop-early needs a reason")
    target = clock["target_minutes"]
    elapsed = (now - datetime.fromisoformat(clock["started_at"])).total_seconds() / 60
    status = "STOPPED_EARLY" if stop_early else "WRAP_UP" if elapsed >= target * (1 - REPORT_SHARE) else "CONTINUE"
    clock["log"].append({"elapsed_minutes": round(elapsed, 1), "status": status, "note": stop_early or note})
    path.write_text(json.dumps(clock, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"{status}: {elapsed:.1f} of {target:g} minutes used"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clock", required=True)
    ap.add_argument("--minutes", type=float)
    ap.add_argument("--note", default="")
    ap.add_argument("--stop-early")
    a = ap.parse_args()
    try:
        print(tick(Path(a.clock), a.minutes, a.note, a.stop_early))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"run_clock: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
