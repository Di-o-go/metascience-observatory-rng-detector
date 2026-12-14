"""Follow-up search on a finding's own stream, with a decoy control (rngdetect/report/extend.py).

usage: python scripts/extend_search.py PAPER_FOLDER VALUES.csv --out DIR [--skip "col a,col b"]

VALUES.csv holds the transcribed columns to test, one column per CSV column with a header row
(numbers as printed, or category labels). Columns named in --skip (those the screen's own match
already covers) are not searched. Writes DIR/extension_search.json and DIR/extension_search.md and
prints the table. CPU only, one thread.
"""
import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rngdetect.report import extend  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paper_folder", type=Path)
    ap.add_argument("values", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--skip", default="")
    a = ap.parse_args()
    res = extend.run(a.paper_folder.resolve(), a.values.resolve(), a.out, {c.strip() for c in a.skip.split(",") if c.strip()})
    print(extend.markdown(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
