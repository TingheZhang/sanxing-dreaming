"""Trace the numbers in a decision document to the other files of a corpus.

Frozen text only. A token with no hit in any other corpus file is a number whose source is not in the
corpus by text match; read those by hand before calling them unsupported. A hit only means the same
value occurs somewhere, not that it is the right source.

Traced: percentages and numbers with two or more decimals. Integers and one-decimal numbers match almost
anything, so they are only counted. A source value matches when it rounds (or, from two decimals on,
truncates) to the token, or when the token does so to a source value with three or more decimals.
0.913 and 91.3% are the same value. The sign must agree; opposite-sign files are listed separately.

Usage:
  python scripts/trace_numbers.py --document <outline.md> --corpus <dir> [--ext md,csv,json] [--out <run_dir/prefix>]
Only .md files are searched by default: large per-target tables contain nearly every short number, so add
csv or json only for a corpus of small summary files.
Writes <out>.json and <out>.md (default: trace_numbers.json / .md in the current directory, never inside
the corpus, so a later run does not count its own output as a source).
"""
import argparse
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

# A hyphen after a digit or word is a range or a name, not a sign. 0.12.3 is a version, not a number.
# ASCII classes, not \w: Chinese text may touch the number.
_NUMBER = (r"(?:(?<![A-Za-z0-9_.%)\]])[-−])?(?<![A-Za-z0-9_.])(?:{integer}(?:\.\d+)?|\.\d+)"
           r"(?:[eE][-+]?\d+)?(?!\.?\d)(?:[ \t]?%)?")
PROSE = re.compile(_NUMBER.format(integer=r"(?:\d{1,3}(?:,\d{3})+|\d+)"))
DATA = re.compile(_NUMBER.format(integer=r"\d+"))   # in csv and json a comma separates values


class Number(NamedTuple):
    value: float
    decimals: int
    pct: bool


def parse(token: str) -> Number:
    t = re.sub(r"[\s,]", "", token).replace("−", "-")
    pct = t.endswith("%")
    mantissa, _, exponent = t.rstrip("%").lower().partition("e")
    return Number(float(t.rstrip("%")), len(mantissa.partition(".")[2]) - int(exponent or 0), pct)


def reduces_to(fine: float, coarse: float, decimals: int) -> bool:
    """Does `fine` round, or from two decimals on truncate, to `coarse` given at `decimals` places?"""
    unit = 10.0 ** -decimals
    d, eps = abs(fine) - abs(coarse), unit * 1e-6
    return -0.5 * unit - eps <= d <= 0.5 * unit + eps or (decimals >= 2 and 0 <= d < unit - eps)


def same_value(tok: Number, src: Number) -> bool:
    """Magnitude match; the caller compares signs."""
    if tok.pct == src.pct:
        forms = [(src.value, src.decimals)]
    elif tok.pct:                                          # 91.3% <- 0.913, or 91.3 in a table with % in its header
        forms = [(src.value * 100, src.decimals - 2)] + ([(src.value, src.decimals)] if tok.decimals else [])
    else:                                                  # 0.913 <- 91.3%
        forms = [(src.value / 100, src.decimals + 2)]
    if not src.pct and src.decimals < 1:                   # 5% must not hit "5 seeds"
        return False
    for value, decimals in forms:
        if abs(abs(value) - abs(tok.value)) < 1e-9 * max(abs(value), abs(tok.value), 1e-300):
            return True
        if decimals >= tok.decimals and reduces_to(value, tok.value, tok.decimals):
            return True
        if 3 <= decimals < tok.decimals and value and reduces_to(tok.value, value, decimals):
            return True
    return False


def numbers(path: Path) -> set[Number]:
    pattern = PROSE if path.suffix.lower() in (".md", ".txt") else DATA
    return {parse(m.group(0)) for m in pattern.finditer(path.read_text(encoding="utf-8", errors="replace"))}


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")   # a legacy Windows code page must not crash the report
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--document", required=True)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--ext", default="md", help="comma-separated file extensions to search (default: md)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    doc, corpus = Path(a.document), Path(a.corpus)
    out = a.out or "trace_numbers"
    out_json, out_md = Path(out + ".json"), Path(out + ".md")
    exts = {"." + e.strip().lstrip(".").lower() for e in a.ext.split(",") if e.strip()}
    skip = {doc.resolve(), out_json.resolve(), out_md.resolve()}
    found = {p.relative_to(corpus).as_posix(): numbers(p) for p in sorted(corpus.rglob("*"))
             if p.suffix.lower() in exts and p.is_file() and p.resolve() not in skip}
    rows, seen, untraced = [], set(), 0
    for i, line in enumerate(doc.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        for m in PROSE.finditer(line):
            tok = re.sub(r"\s", "", m.group(0))
            num = parse(tok)
            if not num.pct and num.decimals < 2:
                untraced += 1
                continue
            if tok in seen:
                continue
            seen.add(tok)
            hits, opposite = [], []
            # ponytail: linear scan per token, fine for notes; index by value if large tables are searched
            for name, values in found.items():
                signs = {(s.value < 0) == (num.value < 0) for s in values if same_value(num, s)}
                if True in signs:
                    hits.append(name)
                elif signs:
                    opposite.append(name)
            rows.append({"line": i, "token": tok, "n_files_with_hit": len(hits), "files": hits[:3],
                         "opposite_sign_files": opposite[:3],
                         "context": line[max(0, m.start() - 45): m.end() + 25].replace("|", " ")})
    out_json.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["| line | token | files with hit | first files | opposite sign only | context |", "|---:|---|---:|---|---|---|"]
    md += [f"| {r['line']} | {r['token']} | {r['n_files_with_hit']} | {'; '.join(n[:28] for n in r['files'])} | "
           f"{'; '.join(n[:28] for n in r['opposite_sign_files'])} | {r['context'][:95]} |" for r in rows]
    out_md.write_text("\n".join(md), encoding="utf-8")
    zero = [r for r in rows if r["n_files_with_hit"] == 0]
    print(f"searched {len(found)} files ({a.ext}) | tokens {len(rows)} | no hit {len(zero)} | "
          f"not traced (integers, one decimal) {untraced} | out {out}.[json|md]")
    for r in zero:
        sign = f" | OPPOSITE SIGN in {r['opposite_sign_files'][0]}" if r["opposite_sign_files"] else ""
        print(f"  NO HIT l.{r['line']} {r['token']}{sign} | {r['context'][:100]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
