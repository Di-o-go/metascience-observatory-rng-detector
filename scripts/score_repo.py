"""Score a reproduction repo's counted values for coincidence over the whole scan (rngdetect/report/chance.py).

usage: python scripts/score_repo.py REPO [--no-readme]

Reads REPO/claims.csv, REPO/compare.csv and REPO/extension_search.json; writes REPO/chance.json and
puts the section "Chance of a coincidental match" in REPO/README.md (replacing an earlier one).
Exits 1 with the reason when claims.csv cannot be scored.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rngdetect.report import chance  # noqa: E402


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    try:
        res = chance.write(Path(args[0]).resolve(), readme="--no-readme" not in sys.argv)
    except (chance.ClaimsError, FileNotFoundError, KeyError) as e:
        print(f"cannot score: {e}")
        return 1
    for g in res["groups"]:
        print(f"{g['tier']:12} {g['n']:6}  {g.get('net_bits', ''):>9}  {g['group']}")
    print(f"independent values {res['independent_values']}, fitted constants {res['free_parameters']}, "
          f"excess {res['excess_bits']} bits: {res['chance']} ({'passes' if res['passes'] else 'does not pass'} the 1 in 10,000 cut)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
