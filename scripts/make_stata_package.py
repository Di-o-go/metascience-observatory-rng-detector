"""Build the zip sent to a Stata user: stata_export.do, seeds.txt and a README.

seeds.txt holds every seed of the main index that Stata accepts (below 2^31) followed by the
decoy-index seeds, so one run fills both indexes. Output: runs/stata_package/rngdetect_stata.zip
(or --out). Read the results back with `rngdetect stata-check DIR`.
"""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

from rngdetect.generators.stata import export_seeds

HERE = Path(__file__).resolve().parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=HERE.parent / "runs" / "stata_package" / "rngdetect_stata.zip")
    a = ap.parse_args()
    seeds = export_seeds()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(HERE / "stata_export.do", "rngdetect_stata/stata_export.do")
        z.write(HERE / "stata_package_README.txt", "rngdetect_stata/README.txt")
        z.writestr("rngdetect_stata/seeds.txt", "\n".join(str(s) for s in seeds) + "\n")
    print(f"{a.out}: {len(seeds)} seeds")


if __name__ == "__main__":
    main()
