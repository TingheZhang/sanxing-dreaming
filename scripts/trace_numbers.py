"""Trace every numeric token in a decision document to the other files of a corpus.

Frozen text only. A token with no literal or normalised hit in any other corpus file is a number whose
source is not in the corpus by text match; read those by hand before calling them unsupported.

Usage:
  python scripts/trace_numbers.py --document <outline.md> --corpus <dir> [--out <run_dir/prefix>]
Writes <out>.json and <out>.md (default: trace_numbers.json / .md next to the document).
"""
import argparse
import json
import re
from pathlib import Path

TOKEN = re.compile(r"(?<![\w.])(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s?%|(?<![\w.])\.\d{2,4}(?!\d)|(?<![\w.])-?\d+\.\d{2,}(?!\d)")


def variants(token: str) -> list[str]:
    t = token.replace(" ", "").replace("−", "-").replace("–", "-")
    sign = "-" if t.startswith("-") else ""
    pct = t.endswith("%")
    core = t.lstrip("-").rstrip("%")
    cores = {core}
    if core.startswith("0."):
        cores.add(core[1:])                       # 0.978 -> .978
    if "." in core and len(core.split(".")[1]) > 2:
        cut = core[: core.index(".") + 3]         # .0165 -> .016 (notes often keep more digits)
        cores |= {cut, cut[1:] if cut.startswith("0.") else cut}
    out = {sign + c + ("%" if pct else "") for c in cores}
    if pct:
        out |= {sign + c for c in cores}
    out |= {"−" + v[1:] for v in out if v.startswith("-")}   # notes often keep the Unicode minus
    return sorted(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--document", required=True)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    doc, corpus = Path(a.document), Path(a.corpus)
    out = Path(a.out) if a.out else doc.with_name("trace_numbers")
    texts = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in sorted(corpus.rglob("*.md")) if p != doc}
    rows, seen = [], set()
    for i, line in enumerate(doc.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        for m in TOKEN.finditer(line):
            tok = m.group(0).replace(" ", "")
            if tok in seen:
                continue
            seen.add(tok)
            hits = sorted(n for n, t in texts.items() if any(v in t for v in variants(tok)))
            rows.append({"line": i, "token": tok, "n_files_with_hit": len(hits), "files": hits[:3],
                         "context": line[max(0, m.start() - 45): m.end() + 25].replace("|", " ")})
    out.with_suffix(".json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["| line | token | files with hit | first files | context |", "|---:|---|---:|---|---|"]
    md += [f"| {r['line']} | {r['token']} | {r['n_files_with_hit']} | {'; '.join(n[:28] for n in r['files'])} | {r['context'][:95]} |" for r in rows]
    out.with_suffix(".md").write_text("\n".join(md), encoding="utf-8")
    zero = [r for r in rows if r["n_files_with_hit"] == 0]
    print(f"tokens {len(rows)} | no hit {len(zero)} | out {out}.[json|md]")
    for r in zero:
        print(f"  NO HIT l.{r['line']} {r['token']} | {r['context'][:100]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
