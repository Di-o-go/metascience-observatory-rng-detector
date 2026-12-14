"""The chance that a repo's counted values match a generator stream by coincidence, over the whole scan.

A reproduction repo lists what it counts in `claims.csv`, one row per group of cells:

    group,tier,columns,rows,free_parameters,position,tolerance,extension_column,seed,selected_from,note

- `tier`: `detector` (the screen's own match, or more of the same recipe), `extension` (a column
  the follow-up search accepted, `rngdetect.report.extend`), `derived` (computed from counted
  cells) or `not_counted` (near-misses, cells held at a bound, copies, unit conversions, anything
  not tested). Only `detector` and `extension` rows count.
- `columns`: the group's value columns in `compare.csv`, `;`-separated, by the paper's name (the
  `<name>_published` column) or `published`. `rows`: 1-based inclusive row range `a-b`, blank for all.
- `free_parameters`: numbers fitted to this group (2 for a fitted scale and shift).
- `position` (detector rows): `detector` (found by the screen's search), `searched` (another
  position on the same seed, found by the reviewer) or `continues` (starts where the previous
  group's draws end).
- `tolerance`: the tolerance `replay.py` uses, when it is wider than half the last printed digit
  (figure coordinates).
- `selected_from` (detector rows): when the counted cells were picked out of a longer run of
  consecutive draws (the rest being near-misses or unexplained), the length of that run. Choosing
  which n of N to count costs log2 C(N, n) bits.
- `extension_column` (extension rows): the column's name in `extension_search.json`.

Detector rows are scored as the screen scores a block: (n - free parameters) x log2(1 / p), p the
chance one unrelated value lands within the tolerance (`evidence.ordered_bits`), minus the search:
log2(streams x offsets x published cells in compare.csv, where a match could have started) for the
first group on a seed, log2(offsets) for a `searched` one, nothing for `continues`. Coarse values (whole months, one decimal) are undercounted by that formula, so a
detector row is also scored on order alone when the published cells are monotone in the generated
ones: log2(n! / prod(count_j!)) - 2 bits (two directions, and the choice between the two scores).
A match within tolerance implies the order, so this is a lower bound on the same evidence; the
larger of the two is used. Extension rows take the follow-up search's net bits. The whole-scan chance is
N x 2^-excess with N the number of sequences screened (Dan's cut: 1 in 10,000, 2026-12-14).
"""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

import numpy as np

from .. import config
from ..match import affine, evidence
from . import extend

N_SEQUENCES = 1.3063e9          # tables, sheets, PDFs and archives (projected), runs/fp_calibration_2026-12-12.md
N_STREAMS = 32_038
CUT_ONE_IN = 10_000
SEARCH_BITS = math.log2(N_STREAMS * config.RAW_LENGTH)
POSITION_BITS = math.log2(config.RAW_LENGTH)
CUT_BITS = math.log2(N_SEQUENCES * CUT_ONE_IN)
TIERS = ("detector", "extension", "derived", "not_counted")
FIELDS = ["group", "tier", "columns", "rows", "free_parameters", "position", "tolerance", "extension_column", "seed",
          "selected_from", "note"]
HEADING = "## Chance of a coincidental match"


class ClaimsError(ValueError):
    pass


def _order_bits(published: list[str], generated: list[str]) -> float:
    """Evidence from row order alone, or 0 when the published cells are not monotone in the generated ones."""
    try:
        v, g = np.array([float(x) for x in published]), np.array([float(x) for x in generated])
    except ValueError:
        return 0.0
    if len(v) != len(g) or len(v) < extend.MIN_ORDER or len(set(v.tolist())) < 2:
        return 0.0
    lo = {x: g[v == x].min() for x in set(v.tolist())}
    hi = {x: g[v == x].max() for x in set(v.tolist())}
    ks = sorted(lo)
    up = all(hi[a] < lo[b] for a, b in zip(ks, ks[1:]))
    down = all(lo[a] > hi[b] for a, b in zip(ks, ks[1:]))
    if not (up or down):
        return 0.0
    return extend._log2_multinomial([int((v == x).sum()) for x in ks]) - 2.0


def _cells(compare: list[dict], column: str, rows: str, which: str = "published") -> list[str]:
    keys = compare[0].keys() if compare else []
    key = next((k for k in (column, f"{column}_published") if k in keys), None)
    if key is None or key.endswith(("_generated", "_diff")):
        raise ClaimsError(f"compare.csv has no published column {column!r}")
    if which == "generated":
        pub = key
        key = "generated" if key == "published" else key[:-len("published")] + "generated"
        if key not in keys:
            return []
        compare = [r for r in compare if (r[pub] or "").strip() != ""]
    sel = compare
    if rows.strip():
        m = re.fullmatch(r"\s*(\d+)\s*-\s*(\d+)\s*", rows)
        if not m:
            raise ClaimsError(f"rows must be a-b (1-based, inclusive), not {rows!r}")
        sel = compare[int(m.group(1)) - 1:int(m.group(2))]
    return [r[key].strip() for r in sel if (r[key] or "").strip() != ""]


def score(repo: Path) -> dict:
    """Score `repo/claims.csv` against `repo/compare.csv` and `repo/extension_search.json`."""
    claims = list(csv.DictReader(open(repo / "claims.csv", newline="", encoding="utf-8-sig")))
    compare = list(csv.DictReader(open(repo / "compare.csv", newline="", encoding="utf-8-sig")))
    ext_file = repo / "extension_search.json"
    ext = extend.accepted(json.loads(ext_file.read_text())) if ext_file.exists() else {}
    if not claims:
        raise ClaimsError("claims.csv has no rows")
    groups, seeds_paid, excess = [], set(), 0.0
    starts = sum(1 for r in compare for k, x in r.items()
                 if (k == "published" or k.endswith("_published")) and (x or "").strip() != "")
    first_cost = SEARCH_BITS + math.log2(max(1, starts))
    for c in claims:
        tier = (c.get("tier") or "").strip()
        if tier not in TIERS:
            raise ClaimsError(f"group {c.get('group')!r}: tier must be one of {', '.join(TIERS)}")
        cells: list[str] = []
        gen: list[str] = []
        for col in [x.strip() for x in (c.get("columns") or "").split(";") if x.strip()]:
            cells += _cells(compare, col, c.get("rows") or "")
            gen += _cells(compare, col, c.get("rows") or "", "generated")
        g = {"group": c.get("group"), "tier": tier, "n": len(cells), "note": c.get("note") or ""}
        if tier == "detector":
            num = extend.as_numbers(cells)
            if num is None or len(cells) < 3:
                raise ClaimsError(f"group {g['group']!r}: a detector group needs at least 3 numeric cells")
            v, precision = num
            k = int(c.get("free_parameters") or 2)
            tol = max(affine.tolerance(precision, float(np.ptp(v))), float(c.get("tolerance") or 0))
            ev = evidence.ordered_bits(v, tol, len(v) - k + 2)        # ordered_bits takes off 2 itself
            by_order = _order_bits(cells, gen)
            g["scored_on"] = "order" if by_order > ev else "values"
            ev = max(ev, by_order)
            seed = (c.get("seed") or "").strip() or "?"
            pos = (c.get("position") or "detector").strip()
            if pos not in ("detector", "searched", "continues"):
                raise ClaimsError(f"group {g['group']!r}: position must be detector, searched or continues")
            cost = first_cost if seed not in seeds_paid else {"detector": POSITION_BITS, "searched": POSITION_BITS, "continues": 0.0}[pos]
            seeds_paid.add(seed)
            picked_from = int(c.get("selected_from") or 0)
            if picked_from > len(v):
                cost += extend._log2_multinomial([len(v), picked_from - len(v)])
                g["selected_from"] = picked_from
            g.update(free_parameters=k, tolerance=tol, evidence_bits=round(ev, 2), cost_bits=round(cost, 2),
                     net_bits=round(ev - cost, 2), seed=seed)
            excess += ev - cost
        elif tier == "extension":
            name = (c.get("extension_column") or "").strip()
            if name not in ext:
                raise ClaimsError(f"group {g['group']!r}: the follow-up search did not accept a column {name!r} "
                                  "(scripts/extend_search.py); mark it not_counted")
            e = ext[name]
            g.update(n=e["n"], free_parameters=2 if e["kind"] in ("affine", "sorted") else 0, kind=e["kind"],
                     evidence_bits=e["evidence_bits"], cost_bits=round(e["evidence_bits"] - e["net_bits"], 2),
                     net_bits=e["net_bits"])
            excess += e["net_bits"]
        groups.append(g)
    counted = [g for g in groups if g["tier"] in ("detector", "extension")]
    if not any(g["tier"] == "detector" for g in groups):
        raise ClaimsError("no detector group: the screen's own match must be claimed")
    log10 = math.log10(N_SEQUENCES) - excess * math.log10(2)
    return {"method": "rngdetect.report.chance", "n_sequences": N_SEQUENCES, "cut_one_in": CUT_ONE_IN,
            "groups": groups,
            "independent_values": sum(g["n"] for g in counted),
            "free_parameters": sum(g.get("free_parameters", 0) for g in counted),
            "derived_values": sum(g["n"] for g in groups if g["tier"] == "derived"),
            "not_counted_values": sum(g["n"] for g in groups if g["tier"] == "not_counted"),
            "evidence_bits": round(sum(g["evidence_bits"] for g in counted), 2),
            "cost_bits": round(sum(g["cost_bits"] for g in counted), 2),
            "excess_bits": round(excess, 2),
            "log10_chance": round(min(0.0, log10), 2),
            "chance": one_in(log10),
            "passes": excess >= CUT_BITS}


def one_in(log10_chance: float) -> str:
    """The chance as words: two significant figures, rounded towards the more likely."""
    if log10_chance >= 0:
        return "no better than 1 in 1"
    if log10_chance < -12:
        return "less than 1 in a trillion"
    x = 10.0 ** -log10_chance
    mag = 10 ** (math.floor(math.log10(x)) - 1)
    v = math.floor(x / mag) * mag if x >= 100 else math.floor(x)
    return f"at most 1 in {int(v):,}"


def section(res: dict) -> str:
    n, k = res["independent_values"], res["free_parameters"]
    groups = sum(1 for g in res["groups"] if g["tier"] in ("detector", "extension"))
    left = []
    if res["derived_values"]:
        left.append(f"{res['derived_values']:,} derived")
    if res["not_counted_values"]:
        left.append(f"{res['not_counted_values']:,} near-miss, repeated or untested")
    body = (f"{HEADING}\n\n"
            f"This repository counts {n:,} independent published values in {groups} group{'s' if groups != 1 else ''}, "
            f"with {k} fitted constant{'s' if k != 1 else ''}. They carry {res['evidence_bits']:,.1f} bits of evidence, "
            f"of which {res['cost_bits']:,.1f} bits pay for the search that found them. Across the whole Europe PMC screen "
            f"(about 1.3 billion number sequences), the chance that unrelated data would match a generator stream this "
            f"well is {res['chance']}.")
    if not res["passes"]:
        body += " That is not below the 1 in 10,000 level this project asks of a match."
    if left:
        body += f" Not counted: {' and '.join(left)} values."
    return body + (" The figure bounds coincidence only. It does not say why the values equal the generator's output.\n\n"
                   "Computed by `rngdetect` from `claims.csv` and `compare.csv`; the per-group numbers are in `chance.json`.\n")


def put_section(readme: str, text: str) -> str:
    """Insert or replace the section: before `## Files`, else before the closing funding line, else at the end."""
    old = re.search(rf"^{re.escape(HEADING)}\n.*?(?=^## |^\*\*Funding stated|\Z)", readme, re.S | re.M)
    if old:
        return readme[:old.start()] + text + "\n" + readme[old.end():]
    for pat in (r"^## Files\b", r"^\*\*Funding stated"):
        m = re.search(pat, readme, re.M)
        if m:
            return readme[:m.start()] + text + "\n" + readme[m.start():]
    return readme.rstrip("\n") + "\n\n" + text


def write(repo: Path, readme: bool = True) -> dict:
    res = score(repo)
    (repo / "chance.json").write_text(json.dumps(res, indent=1) + "\n")
    if readme and (repo / "README.md").exists():
        p = repo / "README.md"
        p.write_text(put_section(p.read_text(), section(res)))
    return res
