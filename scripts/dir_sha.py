"""Print `sha256  relative/path` for every file under a folder, sorted, with / separators.

Run it on both copies of a run directory and diff the two outputs: no output means they match.
"""
import hashlib
import sys
from pathlib import Path

root = Path(sys.argv[1])
for p in sorted(f for f in root.rglob("*") if f.is_file()):
    print(hashlib.sha256(p.read_bytes()).hexdigest(), p.relative_to(root).as_posix())
