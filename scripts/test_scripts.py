"""Self-check for the helper scripts: python scripts/test_scripts.py"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(script: str, *args: str, cwd: Path) -> str:
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}                     # a legacy Windows pipe on every platform
    done = subprocess.run([sys.executable, str(HERE / script), *args], cwd=cwd, capture_output=True, text=True, env=env)
    assert done.returncode == 0, done.stderr
    return done.stdout


def refused(message: str, *args: str, cwd: Path) -> None:
    done = subprocess.run([sys.executable, str(HERE / "evidence_delta.py"), *args], cwd=cwd, capture_output=True, text=True)
    assert done.returncode == 2 and message in done.stderr and not done.stdout, (message, done)


def hits(cwd: Path) -> dict:
    return {r["token"]: r["files"] for r in json.loads((cwd / "trace_numbers.json").read_text(encoding="utf-8"))}


def test_trace_numbers(tmp: Path) -> None:
    c = tmp / "corpus"
    (c / "a").mkdir(parents=True)
    (c / "b").mkdir()
    (c / "outline.md").write_text("AUC 0.912, 5% and .01654 then 0.33\n", encoding="utf-8")
    (c / "a" / "notes.md").write_text("AUC 0.9123 and 15% and 0.0165\n", encoding="utf-8")
    (c / "b" / "notes.md").write_text("ratio 0.334\n", encoding="utf-8")   # same file name as a/notes.md
    for doc in ("corpus/outline.md", str(c / "outline.md")):               # relative and absolute document path
        for _ in range(2):                                                 # second run must not read the first one's output
            run("trace_numbers.py", "--document", doc, "--corpus", "corpus", cwd=tmp)
            h = hits(tmp)
            assert h["0.912"] == ["a/notes.md"], h                         # same-name files both kept; doc not self-hit
            assert h["5%"] == [], h                                        # 5% must not hit 15%
            assert h[".01654"] == ["a/notes.md"], h                        # a source with 3+ decimals may be coarser
            assert h["0.33"] == ["b/notes.md"], h


def test_trace_values(tmp: Path) -> None:
    (tmp / "c").mkdir()
    cases = [("0.913", "0.9127", True), ("0.913", "0.9121", False), ("0.0165", "0.0168", False), ("0.90", "0.9", True),
             ("91.3%", "0.913", True), ("0.913", "91.3%", True), ("5%", "5 seeds", False), ("5%", "0.05", True),
             ("0.250", "-0.250", False), ("-0.250", "−0.25", True), ("−0.250", "-0.2500", True), ("-0.978", "-.978", True),
             ("0.25", "0.10-0.25", True), ("1.23e-5", "1.234e-05", True), ("1.23e-5", "0.000", False),
             ("0.12", "v0.12.3", False), ("0.456", "相关性0.456。", True), ("-0.456", "相关性-0.456", True)]
    for token, source, expected in cases:
        (tmp / "doc.md").write_text(f"值 {token}\n", encoding="utf-8")
        (tmp / "c" / "n.md").write_text(source + "\n", encoding="utf-8")
        run("trace_numbers.py", "--document", "doc.md", "--corpus", "c", cwd=tmp)
        got = hits(tmp)
        assert len(got) == 1 and bool(*got.values()) == expected, (token, source, got)
    (tmp / "doc.md").write_text("0.250 and 0.777, n=128\n", encoding="utf-8")
    (tmp / "c" / "n.md").write_text("-0.250\n", encoding="utf-8")
    (tmp / "c" / "r.csv").write_text("a,b\n12,0.777\n", encoding="utf-8")
    out = run("trace_numbers.py", "--document", "doc.md", "--corpus", "c", cwd=tmp)
    assert "OPPOSITE SIGN in n.md" in out and "one decimal) 1" in out and hits(tmp)["0.777"] == [], out
    run("trace_numbers.py", "--document", "doc.md", "--corpus", "c", "--ext", "md,csv", cwd=tmp)
    assert hits(tmp)["0.777"] == ["r.csv"], hits(tmp)


def test_unindexed_results(tmp: Path) -> None:
    (tmp / "notes").mkdir()
    (tmp / "proj" / "exp_alpha").mkdir(parents=True)
    (tmp / "proj" / "exp_beta").mkdir()
    (tmp / "notes" / "n1.md").write_text("finished exp_alpha\n", encoding="utf-8")
    for d in ("exp_alpha", "exp_beta"):
        (tmp / "proj" / d / "summary.json").write_text("{}", encoding="utf-8")
    sources = [{"id": "mem:n1", "path": "notes/n1.md"},
               {"id": "proj:a", "path": "proj/exp_alpha/summary.json"},
               {"id": "proj:b", "path": "proj/exp_beta/summary.json"}]
    catalog = {"project": "p", "scope": "s", "complete_inventory": True, "sources": sources}
    (tmp / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8-sig")   # BOM, as Windows tools write it
    delta = run("evidence_delta.py", "scan", "--catalog", "catalog.json", cwd=tmp)
    (tmp / "DELTA.json").write_text(delta, encoding="utf-8")
    elsewhere = tmp / "other_cwd"                                          # relative paths resolve from the catalog
    elsewhere.mkdir()
    run("unindexed_results.py", "--catalog", str(tmp / "catalog.json"), "--delta", str(tmp / "DELTA.json"), cwd=elsewhere)
    rows = {r["artifact_folder"]: r["status"] for r in json.loads((tmp / "unindexed_results.json").read_text(encoding="utf-8"))}
    assert rows == {"proj/exp_alpha": "indexed", "proj/exp_beta": "UNINDEXED"}, rows


def test_unindexed_names(tmp: Path) -> None:
    folders = {"expA/results": "indexed", "expB/results": "UNINDEXED", "run1": "UNINDEXED", "v1": "UNINDEXED", "实验": "UNINDEXED",
               "expC/seed1": "indexed"}
    (tmp / "n.md").write_text("see run10 and v1.2; 已完成expA结果 and seed1 results of expC.\n", encoding="utf-8")
    sources = [{"id": "mem:n", "path": "n.md"}]
    for folder in folders:
        (tmp / "p" / folder).mkdir(parents=True)
        (tmp / "p" / folder / "summary.json").write_text("{}", encoding="utf-8")
        sources.append({"id": "proj:" + folder, "path": f"p/{folder}/summary.json"})
    (tmp / "catalog.json").write_text(json.dumps({"project": "p", "scope": "s", "complete_inventory": True, "sources": sources}), encoding="utf-8")
    (tmp / "DELTA.json").write_text(run("evidence_delta.py", "scan", "--catalog", "catalog.json", cwd=tmp), encoding="utf-8")
    run("unindexed_results.py", "--catalog", "catalog.json", "--delta", "DELTA.json", cwd=tmp)
    rows = {r["artifact_folder"]: r["status"] for r in json.loads((tmp / "unindexed_results.json").read_text(encoding="utf-8"))}
    assert rows == {"p/" + k: v for k, v in folders.items()}, rows


def test_resurface(tmp: Path) -> None:
    def scan(ids: list, unchanged: list) -> None:
        diff = {"added": {i: {} for i in ids}, "changed": {}, "removed": {}, "unchanged": {i: {} for i in unchanged}}
        (tmp / "DELTA.json").write_text(json.dumps({"project": "p", "scope": "s", "diff": diff}), encoding="utf-8")

    def draw(*extra: str) -> dict:
        out = run("resurface.py", "--delta", "DELTA.json", "--prefix", "mem:", "--count", "2", *extra, cwd=tmp)
        (tmp / "R.json").write_text(out, encoding="utf-8")
        return json.loads(out)

    notes = [f"mem:{i}" for i in range(6)]
    scan(notes, [])
    assert draw()["selected"] == []                                        # first run: nothing is unchanged
    scan(["mem:new"], [*notes, "proj:x"])
    first = draw()
    assert first == draw() and len(first["selected"]) == 2                 # same inputs, same pick
    (tmp / "R.json").write_text(json.dumps(first), encoding="utf-8")
    scan([], [*notes, "mem:new", "proj:x"])
    seen = first["selected"] + draw("--previous", "R.json")["selected"] + draw("--previous", "R.json")["selected"]
    both = json.loads(run("resurface.py", "--delta", "DELTA.json", "--prefix", "mem:", "--prefix", "proj:", "--count", "2", cwd=tmp))
    assert len(both["selected"]) == 3 and "proj:x" in both["selected"], both   # the count is per prefix
    assert sorted(seen) == notes, seen                                     # all notes once before any repeat, or mem:new


def test_literature_discovery(tmp: Path) -> None:
    notes = tmp / "notes"
    (notes / "sub").mkdir(parents=True)
    (notes / ".trash").mkdir()
    (notes / "a.md").write_text("mentions LIT-A and `### LIT-X` inline\n", encoding="utf-8")
    (notes / "bad.md").write_bytes(b"\xff not utf-8, not literature\n")
    find = ("literature_sources.py", "--notes", "notes")
    assert json.loads(run(*find, cwd=tmp)) == []                           # no layer is a normal outcome
    l2 = "### LIT-A\n- evidence_grade: bibliographic_only\n\n### LIT-B\n- doi: 10.1/b\n"
    for folder in ("sub", ".trash"):
        (notes / folder / "文献总账.md").write_text(l2, encoding="utf-8")
    rows = json.loads(run(*find, cwd=tmp))
    assert [(r["id"], r["note"], r.get("grade")) for r in rows] == [("lit:LIT-A", "sub/文献总账.md", "bibliographic_only"),
                                                                   ("lit:LIT-B", "sub/文献总账.md", None)], rows
    (notes / "copy.md").write_text(l2, encoding="utf-8")                   # two notes claim one ID: the caller must decide
    done = subprocess.run([sys.executable, str(HERE / find[0]), *find[1:]], cwd=tmp, capture_output=True, text=True)
    assert done.returncode == 2 and "duplicate" in done.stderr and not done.stdout, done


def test_narrow_and_dir_sha(tmp: Path) -> None:
    for n in ("a", "b"):
        (tmp / f"{n}.md").write_text(n, encoding="utf-8")
    both = {"project": "p", "scope": "all", "complete_inventory": True, "sources": [{"id": "a", "path": "a.md"}, {"id": "b", "path": "b.md"}]}
    (tmp / "all.json").write_text(json.dumps(both), encoding="utf-8")
    (tmp / "CK.json").write_text(run("evidence_delta.py", "scan", "--catalog", "all.json", cwd=tmp), encoding="utf-8")
    first = json.loads((tmp / "CK.json").read_text())
    ck = {"schema_version": first["schema_version"], "command": "checkpoint", "project": "p", "scope": "all", "accepted": first["candidate"]["sources"]}
    (tmp / "CK.json").write_text(json.dumps(ck), encoding="utf-8")
    part = {**both, "scope": "part", "sources": [{"id": "a", "path": "a.md"}]}
    (tmp / "part.json").write_text(json.dumps(part), encoding="utf-8")
    base = run("evidence_delta.py", "narrow", "--catalog", "part.json", "--checkpoint", "CK.json", cwd=tmp)
    assert list(json.loads(base)["accepted"]) == ["a"] and json.loads(base)["scope"] == "part"
    (tmp / "BASE.json").write_text(base, encoding="utf-8")
    scan = json.loads(run("evidence_delta.py", "scan", "--catalog", "part.json", "--previous", "BASE.json", cwd=tmp))
    assert scan["diff"]["added"] == {} and list(scan["diff"]["unchanged"]) == ["a"], scan["diff"]
    sub = tmp / "d" / "x"
    sub.mkdir(parents=True)
    (sub / "f.txt").write_text("hi", encoding="utf-8")
    line = run("dir_sha.py", str(tmp / "d"), cwd=tmp).strip()
    assert line == f"{hashlib.sha256(b'hi').hexdigest()} x/f.txt", line


def test_checkpoint_change(tmp: Path) -> None:
    (tmp / "a.md").write_text("v1\n", encoding="utf-8")
    (tmp / "catalog.json").write_text(json.dumps({"project": "p", "scope": "s", "complete_inventory": True,
                                                  "sources": [{"id": "mem:a", "path": "a.md"}]}), encoding="utf-8")

    def run_pass(ledger: object, previous: tuple = ()) -> subprocess.CompletedProcess:
        (tmp / "DELTA.json").write_text(run("evidence_delta.py", "scan", "--catalog", "catalog.json", *previous, cwd=tmp), encoding="utf-8")
        (tmp / "JUDGMENT_LEDGER.json").write_text(json.dumps(ledger), encoding="utf-8")
        sha = {k: hashlib.sha256((tmp / f).read_bytes()).hexdigest()
               for k, f in (("delta_sha256", "DELTA.json"), ("judgment_ledger_sha256", "JUDGMENT_LEDGER.json"))}
        (tmp / "RESULT.json").write_text(json.dumps({"project": "p", "scope": "s", "status": "COMPLETED", **sha}), encoding="utf-8")
        (tmp / "reviewed.json").write_text('["mem:a"]', encoding="utf-8")
        return subprocess.run([sys.executable, str(HERE / "evidence_delta.py"), "checkpoint", "--scan", "DELTA.json", "--result", "RESULT.json",
                               "--reviewed", "reviewed.json", "--ledger", "JUDGMENT_LEDGER.json"], cwd=tmp, capture_output=True, text=True)

    retain = lambda **occ: [{"disposition": "RETAIN", "sources": [{"id": "mem:a", **occ}]}]
    first = run_pass(retain())                                             # an added source needs no change
    assert first.returncode == 0, first.stderr
    (tmp / "C1.json").write_text(first.stdout, encoding="utf-8")
    (tmp / "a.md").write_text("v2\n", encoding="utf-8")
    again = ("--previous", "C1.json")
    for occ in ({}, {"change": " "}):
        done = run_pass(retain(**occ), again)
        assert done.returncode == 2 and "need a ledger source occurrence with change" in done.stderr, done.stderr
    assert run_pass(retain(change="L1: v1 -> v2"), again).returncode == 0


def test_resurface_backlog(tmp: Path) -> None:
    def scan(added: list, changed: list, unchanged: list) -> None:
        diff = {"added": {i: {} for i in added}, "changed": {i: {} for i in changed}, "removed": {}, "unchanged": {i: {} for i in unchanged}}
        (tmp / "DELTA.json").write_text(json.dumps({"project": "p", "scope": "s", "diff": diff}), encoding="utf-8")

    def draw(*extra: str) -> dict:
        return json.loads(run("resurface.py", "--delta", "DELTA.json", "--prefix", "mem:", "--backlog", "2", *extra, cwd=tmp))

    scan(["mem:a1", "mem:a2"], ["mem:c1"], [])
    first = draw()
    assert first["backlog_selected"][0] == "mem:c1" and len(first["backlog_selected"]) == 2, first   # changed first
    (tmp / "R.json").write_text(json.dumps(first), encoding="utf-8")
    scan(["mem:a9", "mem:a1", "mem:a2"], [], ["mem:c1"])                   # c1 was accepted, a9 is new
    second = draw("--previous", "R.json")
    assert sorted(second["backlog_selected"]) == ["mem:a1", "mem:a2"], second   # oldest backlog before newer
    assert "mem:c1" not in second["pending_since"] and second["pending_since"]["mem:a9"] == 2, second


def test_check_candidates(tmp: Path) -> None:
    ids = ["mem:new", "mem:a", "mem:b", "lit:L1", "lit:L2"]
    (tmp / "catalog.json").write_text(json.dumps({"sources": [{"id": i, "revision": "1"} for i in ids]}), encoding="utf-8")
    good = [{"id": "D1", "claim": "x", "sources": ["mem:new", "mem:a"], "status": "keep", "rank": 1, "against": "y"},
            {"id": "D2", "claim": "x", "sources": ["mem:new", "lit:L1"], "status": "keep", "rank": 2, "against": "y"},
            {"id": "D3", "claim": "x", "sources": ["mem:b", "lit:L2"], "status": "park", "reason": "y", "wake_condition": "z"},
            {"id": "D4", "claim": "x", "sources": ["mem:new"], "status": "drop", "reason": "y"},
            {"id": "P0", "claim": "x", "sources": ["mem:a"], "status": "park", "reason": "y", "wake_condition": "z", "carried": True}]

    def check(rows: object, message: str = "", before: object = good[4:]) -> None:
        (tmp / "C.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        (tmp / "P.json").write_text(json.dumps(before, ensure_ascii=False), encoding="utf-8")
        done = subprocess.run([sys.executable, str(HERE / "check_candidates.py"), "--candidates", "C.json", "--catalog", "catalog.json",
                               *(("--previous", "P.json") if before is not None else ())], cwd=tmp, capture_output=True, text=True)
        assert (done.returncode == 0) == (not message) and message in done.stdout, (message, done.stdout, done.stderr)

    check(good)
    check({"run_id": "r", "candidates": good})                             # the object form is accepted too
    bad = lambda i, **change: [dict(c, **change) if n == i else c for n, c in enumerate(good)]
    check(bad(0, sources=[]), "D1: sources must list")
    check(bad(0, sources=["mem:zzz"]), "not in the catalog")
    check(bad(0, against=""), "D1: keep needs against")
    check(bad(1, rank=3), "ranks must be 1..2")
    check(bad(2, wake_condition=None), "D3: park needs wake_condition")
    check(bad(2, sources=["mem:b", "mem:new"]), "fewer than two new candidates cite")
    same = [dict(c, sources=["mem:new", "lit:L1"]) for c in good[:4]]
    check(same, "all 4 new candidates cite")
    check([dict(good[3], id=f"D{i}", sources=["mem:a", "lit:L1"] if i % 2 else ["mem:b", "lit:L2"]) for i in range(11)], "11 new candidates", None)

    check(good[:4], before=None)                                           # a first run has no previous file
    check(good, "pass it with --previous", None)
    check(good, "P0: carried but not in the previous file", [])
    check(good, "must be an array", {"rows": []})
    then = [dict(c, carried=True) for c in good]                           # the next run, nothing new dreamed
    check(then, before={"candidates": good})
    for i in range(5):                                                     # keep, park and drop must all come back
        check([c for c in then if c is not then[i] and c["status"] != "keep"], f"{good[i]['id']}: {good[i]['status']} in the previous run", good)
    check(good, "D1: in the previous run, so it needs carried", good)
    turn = lambda i, **change: [dict(c, **change) if n == i else c for n, c in enumerate(then)]
    check(turn(3, sources=["mem:gone"]), before=good)                      # a dropped record outlives its source
    check(turn(2, sources=["mem:gone"]), "not in the catalog", good)
    check(turn(3, status="park", wake_condition="z"), "D4: dropped before", good)
    check(turn(3, status="park", wake_condition="z", reason="mem:a now shows q"), before=good)
    said = [dict(good[0], caller_decision="先不做"), *good[1:]]
    check(then, "D1: caller_decision must keep", said)
    check(turn(0, caller_decision="2026-12-24: 先不做; later: 做"), before=said)
    check(bad(0, caller_decision=""), "D1: caller_decision must be")
    check(bad(0, question="q?"), "D1: a question needs recommendation")
    ask = lambda n: [dict(c, question="q?", recommendation="r") if i < n else c for i, c in enumerate(good)]
    check(ask(3))
    check(ask(4), "4 open questions")


def test_run_clock(tmp: Path) -> None:
    def tick(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(HERE / "run_clock.py"), "--clock", "CLOCK.json", *args], cwd=tmp, capture_output=True, text=True)

    def back(minutes: float) -> None:                                      # as if the run had started earlier
        clock = json.loads((tmp / "CLOCK.json").read_text(encoding="utf-8"))
        clock["started_at"] = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()
        (tmp / "CLOCK.json").write_text(json.dumps(clock), encoding="utf-8")

    assert tick().returncode == 2 and tick("--minutes", "0").returncode == 2 and not (tmp / "CLOCK.json").exists()
    assert tick("--minutes", "30").stdout.startswith("CONTINUE")
    assert tick("--minutes", "5").returncode == 2                          # the target cannot be shrunk to finish
    back(10)
    assert tick("--note", "round 1").stdout.startswith("CONTINUE: 10.")
    assert tick("--stop-early", " ").returncode == 2
    assert tick("--stop-early", "all read").stdout.startswith("STOPPED_EARLY")
    back(26)
    assert tick().stdout.startswith("WRAP_UP: 26.")
    log = json.loads((tmp / "CLOCK.json").read_text(encoding="utf-8"))["log"]
    assert [r["note"] for r in log] == ["", "round 1", "all read", ""], log


def test_checkpoint_ledger(tmp: Path) -> None:
    sources = [{"id": "mem:a", "revision": "1"}, {"id": "mem:b", "revision": "1"}]
    (tmp / "catalog.json").write_text(json.dumps({"project": "p", "scope": "s", "complete_inventory": True, "sources": sources}), encoding="utf-8")
    (tmp / "DELTA.json").write_text(run("evidence_delta.py", "scan", "--catalog", "catalog.json", cwd=tmp), encoding="utf-8")
    base = ("checkpoint", "--scan", "DELTA.json", "--result", "RESULT.json", "--reviewed", "reviewed.json")
    full = (*base, "--ledger", "JUDGMENT_LEDGER.json")

    def write(reviewed: list, ledger: object, **extra: str) -> None:
        (tmp / "JUDGMENT_LEDGER.json").write_text(json.dumps(ledger), encoding="utf-8")
        sha = {k: hashlib.sha256((tmp / f).read_bytes()).hexdigest()
               for k, f in (("delta_sha256", "DELTA.json"), ("judgment_ledger_sha256", "JUDGMENT_LEDGER.json"))}
        (tmp / "RESULT.json").write_text(json.dumps({"project": "p", "scope": "s", "status": "COMPLETED", **sha, **extra}), encoding="utf-8")
        (tmp / "reviewed.json").write_text(json.dumps(reviewed), encoding="utf-8")

    ledger = [{"disposition": "RETAIN", "sources": [{"id": "mem:a"}, {"id": "mem:b"}]},
              {"disposition": "DEFER", "sources": [{"id": "mem:b"}]}]
    write(["mem:a"], ledger, verification_status="PLAN_ONLY")
    assert list(json.loads(run("evidence_delta.py", *full, cwd=tmp))["accepted"]) == ["mem:a"]
    refused("pass it with --ledger", *base, cwd=tmp)                       # a ledger cannot be silently skipped
    write(["mem:a", "mem:b"], ledger)
    refused("DEFER judgment: ['mem:b']", *full, cwd=tmp)
    write(["mem:a"], ledger, judgment_ledger_sha256="bogus")
    refused("does not match exact ledger bytes", *full, cwd=tmp)
    for status in ("NOT_VERIFIED", "UNRESOLVED"):
        write(["mem:a"], ledger, verification_status=status)
        refused("cannot advance the checkpoint", *full, cwd=tmp)
    for bad in ({}, [{"disposition": "defer", "sources": [{"id": "mem:a"}]}], [{"disposition": "DEFER", "sources": [{"stable_id": "mem:a"}]}]):
        write(["mem:a"], bad)
        refused("ledger", *full, cwd=tmp)                                  # an unreadable shape is refused, not ignored


def test_literature_sources(tmp: Path) -> None:
    l2 = tmp / "literature.md"
    entry_b = "### LIT-B-0002\n- DOI: 10.1/b\n"
    l2.write_bytes(("# L2\n\n### LIT-A-0001\n- DOI: 10.1/a\n" + entry_b).encode())   # bytes: no CRLF translation
    rows = json.loads(run("literature_sources.py", "--l2", str(l2), cwd=tmp))
    assert [r["id"] for r in rows] == ["lit:LIT-A-0001", "lit:LIT-B-0002"], rows
    assert rows[1]["revision"] == "sha256:" + hashlib.sha256(entry_b.encode()).hexdigest()   # = protected_record_sha256
    catalog = {"project": "p", "scope": "s", "complete_inventory": True, "sources": rows}
    (tmp / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
    (tmp / "DELTA.json").write_text(run("evidence_delta.py", "scan", "--catalog", "catalog.json", cwd=tmp), encoding="utf-8")
    delta_sha = hashlib.sha256((tmp / "DELTA.json").read_bytes()).hexdigest()
    (tmp / "RESULT.json").write_text(json.dumps({"project": "p", "scope": "s", "delta_sha256": delta_sha, "status": "COMPLETED"}))
    (tmp / "reviewed.json").write_text(json.dumps([r["id"] for r in rows]))
    (tmp / "CHECKPOINT.json").write_text(run("evidence_delta.py", "checkpoint", "--scan", "DELTA.json", "--result", "RESULT.json",
                                             "--reviewed", "reviewed.json", cwd=tmp), encoding="utf-8")
    l2.write_bytes(l2.read_bytes().replace(b"10.1/b", b"10.1/b2"))       # edit one entry
    catalog["sources"] = json.loads(run("literature_sources.py", "--l2", str(l2), cwd=tmp))
    (tmp / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
    diff = json.loads(run("evidence_delta.py", "scan", "--catalog", "catalog.json", "--previous", "CHECKPOINT.json", cwd=tmp))["diff"]
    assert list(diff["changed"]) == ["lit:LIT-B-0002"] and list(diff["unchanged"]) == ["lit:LIT-A-0001"], diff


if __name__ == "__main__":
    for test in (test_trace_numbers, test_trace_values, test_unindexed_results, test_unindexed_names, test_resurface, test_resurface_backlog, test_checkpoint_change, test_narrow_and_dir_sha, test_check_candidates,
                 test_run_clock, test_checkpoint_ledger, test_literature_sources, test_literature_discovery):
        with tempfile.TemporaryDirectory() as d:
            test(Path(d))
    print("ok")
