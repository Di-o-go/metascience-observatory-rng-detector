"""Follow-up search on a finding's own stream, with a count of what was tried and a decoy control.

The screen pays for its search (streams x offsets x start positions) before it accepts a match. A
reviewer who then looks for more of the same stream elsewhere in the paper searches again: other
positions, rounded or rescaled values, sorted columns, category columns. This module does that
second search from a fixed menu, counts every hypothesis it tries, scores each kind of match with
the chance that fits it, and reruns the identical menu on decoy seeds that have nothing to do
with the paper (Dan, 2026-12-14). An extension counts only when `accepted` is true.

Menu, per column and stream (whole columns only; blank cells are dropped):

- `affine`: value = a + b * draw at any stream position, within the screen's tolerance for the
  printed precision. This covers scaled and rounded columns (`round(100 * u)`, `floor(50 + 201 * u)`):
  the rounding step is the tolerance and a, b are free. Scored with `evidence.ordered_bits`.
- `sorted`: the sorted column against each sorted window. Scored with `evidence.sorted_bits`.
- `order`: the rows are in the order of the draws (sorting the column by the draws leaves it
  monotone; ties allowed). Evidence log2(n! / prod(count_j!)) - 1 (two directions).
- `category`: a label column whose classes occupy disjoint ranges of the draws (thresholds on the
  draw, e.g. "M" if u < 0.5). Evidence log2(n! / prod(count_j!)) - log2(k!) (any class order).

Net bits = evidence - log2(positions tried) - log2(kinds tried). A match starting where a block
already attributed to the stream ends (`continues`) pays for the number of such places instead of
every position. A column is accepted when its best net is at least `ACCEPT_BITS` and at least
`DECOY_GAP` above the best any decoy seed reached on that column.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

from .. import config
from ..match import affine, evidence

LENGTH = config.RAW_LENGTH
ACCEPT_BITS = 20.0      # net of the search above; about 1 in a million per column tried
DECOY_GAP = 10.0
N_DECOYS = 20
MIN_ORDER = 12          # an order-only or category match needs at least this many rows
MAX_SLOW = 2000         # sorted / order / category are skipped on longer columns
_CHUNK_BYTES = 48e6
_NUM = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")


# ---- columns -------------------------------------------------------------------------------

def read_columns(path: Path) -> dict[str, list[str]]:
    """Columns of a CSV as lists of cell text, blank cells dropped."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return {}
    out: dict[str, list[str]] = {}
    for j, name in enumerate(rows[0]):
        cells = [r[j].strip() for r in rows[1:] if j < len(r) and r[j].strip() != ""]
        out[name.strip() or f"column {j + 1}"] = cells
    return out


def as_numbers(cells: list[str]) -> tuple[np.ndarray, float] | None:
    """(values, precision) when every cell is a plain number; precision is half the last printed digit."""
    if not cells or not all(_NUM.match(c) for c in cells):
        return None
    dec = 0
    for c in cells:
        m = c.lower().split("e")[0]
        dec = max(dec, len(m.split(".")[1]) if "." in m else 0)
    return np.array([float(c) for c in cells]), 0.5 * 10.0 ** -dec


def _log2_multinomial(counts: list[int]) -> float:
    n = sum(counts)
    return (math.lgamma(n + 1) - sum(math.lgamma(c + 1) for c in counts)) / math.log(2)


# ---- the tests: each returns (first matching position or None, positions tried) -------------

def _chunks(n_windows: int, w: int):
    step = max(1, int(_CHUNK_BYTES // (8 * w)))
    for i in range(0, n_windows, step):
        yield i, min(n_windows, i + step)


def _affine_hits(v: np.ndarray, s: np.ndarray, tol: float) -> np.ndarray:
    """Positions where v = a + b * s[pos:pos+n] holds within tol for the window's own least-squares a, b."""
    n = len(v)
    W = swv(s, n)
    dy = v - v.mean()
    hits = []
    for i, j in _chunks(len(W), n):
        X = W[i:j]
        dx = X - X.mean(axis=1, keepdims=True)
        vx = (dx * dx).sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            b = np.where(vx > 0, (dx @ dy) / vx, 0.0)
        resid = np.abs(dy[None, :] - b[:, None] * dx).max(axis=1)
        hits.append(i + np.flatnonzero((resid <= tol) & (b != 0)))
    return np.concatenate(hits) if hits else np.empty(0, int)


def _sorted_hits(v: np.ndarray, s: np.ndarray, tol: float) -> np.ndarray:
    n = len(v)
    vs = np.sort(v)
    dy = vs - vs.mean()
    W = swv(s, n)
    hits = []
    for i, j in _chunks(len(W), n):
        X = np.sort(W[i:j], axis=1)
        dx = X - X.mean(axis=1, keepdims=True)
        vx = (dx * dx).sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            b = np.where(vx > 0, (dx @ dy) / vx, 0.0)
        resid = np.abs(dy[None, :] - b[:, None] * dx).max(axis=1)
        hits.append(i + np.flatnonzero((resid <= tol) & (b > 0)))
    return np.concatenate(hits) if hits else np.empty(0, int)


def _class_ranges(W: np.ndarray, masks: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    lo = np.stack([W[:, m].min(axis=1) for m in masks], axis=1)
    hi = np.stack([W[:, m].max(axis=1) for m in masks], axis=1)
    return lo, hi


def _order_hits(labels: list, s: np.ndarray, ordered: bool) -> np.ndarray:
    """Positions where the classes of `labels` occupy disjoint ranges of the window's draws: in
    the classes' own (value) order, either direction, when `ordered`; in any order otherwise."""
    n = len(labels)
    keys = sorted(set(labels))
    masks = [np.array([x == k for x in labels]) for k in keys]
    W = swv(s, n)
    hits = []
    for i, j in _chunks(len(W), n * max(1, len(keys) // 8 + 1)):
        lo, hi = _class_ranges(W[i:j], masks)
        if ordered:
            ok = (hi[:, :-1] < lo[:, 1:]).all(axis=1) | (lo[:, :-1] > hi[:, 1:]).all(axis=1)
        else:
            o = np.argsort(lo, axis=1)
            lo_s, hi_s = np.take_along_axis(lo, o, 1), np.take_along_axis(hi, o, 1)
            ok = (hi_s[:, :-1] < lo_s[:, 1:]).all(axis=1)
        hits.append(i + np.flatnonzero(ok))
    return np.concatenate(hits) if hits else np.empty(0, int)


def test_column(cells: list[str], s: np.ndarray, continues: frozenset[int] = frozenset()) -> dict | None:
    """The best match of one column on one stream, or None. `net_bits` already has the search
    subtracted; `tried` says what that search was."""
    n = len(cells)
    if n < config.MIN_POINTS or n > len(s):
        return None
    num = as_numbers(cells)
    positions = len(s) - n + 1
    found: list[dict] = []
    kinds = 0

    def add(kind: str, hits: np.ndarray, bits: float, **extra) -> None:
        nonlocal kinds
        kinds += 1
        if len(hits) == 0 or bits <= 0:
            return
        cont = [int(h) for h in hits if int(h) in continues]
        pos = cont[0] if cont else int(hits[0])
        cost = math.log2(max(1, len(continues))) if cont else math.log2(positions)
        found.append({"kind": kind, "position": pos, "n": n, "evidence_bits": round(bits, 2),
                      "position_cost_bits": round(cost, 2), "continues": bool(cont),
                      "positions_matching": int(len(hits)), **extra})

    if num is not None:
        v, precision = num
        if np.ptp(v) > 0:
            tol = affine.tolerance(precision, float(np.ptp(v)))
            hits = _affine_hits(v, s, tol)
            extra = {}
            if len(hits):
                f = affine.fit_affine(v, s[int(hits[0]):int(hits[0]) + n])
                extra = {"a": f.a, "b": f.b, "max_abs_resid": f.max_abs_resid, "tolerance": tol}
            add("affine", hits, evidence.ordered_bits(v, tol, n), **extra)
            if n <= MAX_SLOW:
                add("sorted", _sorted_hits(v, s, tol), evidence.sorted_bits(np.sort(v), tol), tolerance=tol)
        counts = list(Counter(v.tolist()).values())
        if MIN_ORDER <= n <= MAX_SLOW and 2 <= len(counts) and len(counts) <= 400:
            add("order", _order_hits(v.tolist(), s, ordered=True), _log2_multinomial(counts) - 1.0, classes=len(counts))
    else:
        counts = list(Counter(cells).values())
        if MIN_ORDER <= n <= MAX_SLOW and 2 <= len(counts) <= 6:
            add("category", _order_hits(cells, s, ordered=False),
                _log2_multinomial(counts) - math.log2(math.factorial(len(counts))), classes=len(counts))
    if not found:
        return None
    menu = math.log2(max(1, kinds))
    for f in found:
        f["menu_cost_bits"] = round(menu, 2)
        f["net_bits"] = round(f["evidence_bits"] - f["position_cost_bits"] - menu, 2)
        f["tried"] = {"positions": 1 if f["continues"] else positions, "kinds": kinds}
    return max(found, key=lambda f: f["net_bits"])


# ---- streams -------------------------------------------------------------------------------

def detector_streams(findings_doc: dict) -> list[dict]:
    """The (generator, seed) pairs the screen matched, with the stream positions where each of
    its blocks ends (a match that starts there continues the same program)."""
    out: dict[tuple[str, int], set[int]] = {}
    for f in findings_doc.get("findings") or []:
        for b in (f.get("computed") or {}).get("blocks") or []:
            if b.get("generator") and b.get("seed") is not None and b.get("offset") is not None:
                out.setdefault((b["generator"], int(b["seed"])), set()).add(int(b["offset"]) + int(b.get("n") or 0))
    return [{"generator": g, "seed": s, "continues": sorted(ends)} for (g, s), ends in sorted(out.items())]


def real_stream(generator: str, seed: int, length: int = LENGTH) -> np.ndarray:
    from ..generators import SPEC_BY_NAME, generate
    return np.asarray(generate(SPEC_BY_NAME[generator], seed, length), dtype=np.float64)


def decoy_streams(generator: str, doi: str, n: int = N_DECOYS, length: int = LENGTH) -> list[tuple[int, np.ndarray]]:
    """Independent standard draws of the stream's family (normal or uniform) from seeds fixed by
    the DOI. Under the null a decoy needs only the right distribution, so NumPy makes them all."""
    normal = ":normal" in generator
    h = int.from_bytes(hashlib.sha256(f"{doi}|{generator}".encode()).digest()[:8], "big")
    out = []
    for i in range(n):
        seed = 1_000_003 + (h + 7919 * i) % 2_000_000_000
        r = np.random.RandomState(seed)
        out.append((seed, r.standard_normal(length) if normal else r.random_sample(length)))
    return out


# ---- the search ----------------------------------------------------------------------------

def search(columns: dict[str, list[str]], streams: list[dict], doi: str, *, skip: set[str] | frozenset = frozenset(),
           n_decoys: int = N_DECOYS, length: int = LENGTH, real=real_stream) -> dict:
    """Run the menu on every column not in `skip`, for every detector stream and its decoys."""
    results = []
    for st in streams:
        s = real(st["generator"], st["seed"], length)
        decoys = decoy_streams(st["generator"], doi, n_decoys, length)
        cont = frozenset(st.get("continues") or [])
        for name, cells in columns.items():
            row = {"column": name, "generator": st["generator"], "seed": st["seed"], "n": len(cells)}
            if name in skip:
                results.append({**row, "status": "not searched", "reason": "already claimed"})
                continue
            if len(cells) < config.MIN_POINTS:
                results.append({**row, "status": "not searched", "reason": f"fewer than {config.MIN_POINTS} values"})
                continue
            best = test_column(cells, s, cont)
            d_nets = [m["net_bits"] for _, ds in decoys if (m := test_column(cells, ds, frozenset())) is not None]
            d_best = max(d_nets) if d_nets else None
            row["decoys"] = {"seeds": len(decoys), "with_a_match": len(d_nets), "best_net_bits": d_best}
            if best is None:
                results.append({**row, "status": "rejected", "reason": "no match on this stream"})
                continue
            ok = best["net_bits"] >= ACCEPT_BITS and (d_best is None or best["net_bits"] >= d_best + DECOY_GAP)
            why = None if ok else (f"net {best['net_bits']} bits is under {ACCEPT_BITS:g}" if best["net_bits"] < ACCEPT_BITS
                                   else f"a decoy seed reached {d_best} bits")
            results.append({**row, **best, "status": "accepted" if ok else "rejected", "accepted": ok,
                            **({"reason": why} if why else {})})
    return {"method": "rngdetect.report.extend", "accept_bits": ACCEPT_BITS, "decoy_gap_bits": DECOY_GAP,
            "stream_length": length, "streams": streams, "results": results}


def accepted(doc: dict) -> dict[str, dict]:
    """Accepted extensions by column name (the strongest when a column matched two streams)."""
    out: dict[str, dict] = {}
    for r in doc.get("results") or []:
        if r.get("accepted") and (r["column"] not in out or r["net_bits"] > out[r["column"]]["net_bits"]):
            out[r["column"]] = r
    return out


def markdown(doc: dict) -> str:
    lines = ["# Follow-up search on the finding's own stream", "",
             f"A column counts as an extension only when it is **accepted**: net evidence of at least "
             f"{doc['accept_bits']:g} bits after the search, and at least {doc['decoy_gap_bits']:g} bits above the best of the "
             "decoy seeds. Whole columns only; to test part of a column, put those rows in a column of their own.", "",
             "| column | stream | n | result | kind | position | net bits | best decoy | note |", "|---|---|---|---|---|---|---|---|---|"]
    for r in doc["results"]:
        d = r.get("decoys") or {}
        lines.append(f"| {r['column']} | {r['generator']} seed {r['seed']} | {r['n']} | {r['status']} | {r.get('kind', '')} | "
                     f"{r.get('position', '')}{' (continues)' if r.get('continues') else ''} | {r.get('net_bits', '')} | "
                     f"{'' if d.get('best_net_bits') is None else d['best_net_bits']} | {r.get('reason', '')} |")
    return "\n".join(lines) + "\n"


def run(paper_folder: Path, values_csv: Path, out_dir: Path, skip: set[str] = frozenset()) -> dict:
    doc = json.loads((paper_folder / "forensic_review_rng" / "findings.v2.json").read_text())
    doi = (doc.get("paper_metadata") or {}).get("doi") or paper_folder.name
    res = search(read_columns(values_csv), detector_streams(doc), doi, skip=set(skip))
    res["values_file"] = values_csv.name
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "extension_search.json").write_text(json.dumps(res, indent=1))
    (out_dir / "extension_search.md").write_text(markdown(res))
    return res
