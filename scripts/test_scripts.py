"""Self-check for the helper scripts: python scripts/test_scripts.py"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(script: str, *args: str, cwd: Path) -> str:
    done = subprocess.run([sys.executable, str(HERE / script), *args], cwd=cwd, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout


def hits(cwd: Path) -> dict:
    return {r["token"]: r["files"] for r in json.loads((cwd / "trace_numbers.json").read_text(encoding="utf-8"))}


def test_trace_numbers(tmp: Path) -> None:
    c = tmp / "corpus"
    (c / "a").mkdir(parents=True)
    (c / "b").mkdir()
    (c / "outline.md").write_text("AUC 0.912, 5% and .0165 then 0.33\n", encoding="utf-8")
    (c / "a" / "notes.md").write_text("AUC 0.9123 and 15% and 0.0168\n", encoding="utf-8")
    (c / "b" / "notes.md").write_text("ratio 0.334\n", encoding="utf-8")   # same file name as a/notes.md
    for doc in ("corpus/outline.md", str(c / "outline.md")):               # relative and absolute document path
        for _ in range(2):                                                 # second run must not read the first one's output
            run("trace_numbers.py", "--document", doc, "--corpus", "corpus", cwd=tmp)
            h = hits(tmp)
            assert h["0.912"] == ["a/notes.md"], h                         # same-name files both kept; doc not self-hit
            assert h["5%"] == [], h                                        # 5% must not hit 15%
            assert h[".0165"] == ["a/notes.md"], h                         # 3-decimal prefix 0.016 still matches
            assert h["0.33"] == ["b/notes.md"], h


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
    assert rows == {"exp_alpha": "indexed", "exp_beta": "UNINDEXED"}, rows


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
    for test in (test_trace_numbers, test_unindexed_results, test_literature_sources):
        with tempfile.TemporaryDirectory() as d:
            test(Path(d))
    print("ok")
