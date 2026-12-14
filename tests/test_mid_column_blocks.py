"""A generated block that does not start the column, and one stacked under finer values.

The case: Source Data of 10.1038/s41586-026-10464-0, sheet Fig2d, the 10 degree column. It holds 145
sizes with three decimals, 22 whole numbers, then 150 whole numbers equal to
round(132.45 + 13.33 * z) for the first 150 normal draws of np.random.seed(42). The screen
reported nothing (2026-12-14): the column's precision came from its three-decimal cells, and the
correlation scan for coarse values aligned only the leading points. The columns here are built
with the same recipe; none of the paper's measured values are used.
"""

import numpy as np

from rngdetect.index.lookup import StreamIndex
from rngdetect.match.ordered import (RUN_MIN, SCAN_MAX_WINDOWS, SCAN_WINDOW, coarse_runs, match_ordered,
                                     scan_windows)
from rngdetect.report.schema import hit_from_block
from rngdetect.sources.model import Provenance, Sequence

SEEDS = [42, 123, 0, 1, 2]


def seq(values, precision):
    return Sequence(np.asarray(values, float), True, Provenance("tabular", "f", "sheet s", "10", "column"), precision)


def generated_block(n=150):
    np.random.seed(42)
    return np.round(132.45 + 13.33 * np.random.normal(0, 1, n))


def other_values(n, decimals, seed=7):
    """Stand-ins for measured sizes: draws no index stream holds (PCG64 with an unlisted seed)."""
    return np.round(np.random.default_rng(987_654_321 + seed).normal(140, 15, n), decimals)


def seed42_blocks(ix, s):
    blocks = match_ordered(s, ix, coarse_streams=ix.stream_ids_for_seeds(SEEDS))
    return [(b.obs_start, b.obs_end, b.stream_position, b.precision) for b in blocks
            if ix.seed(b.stream_id) == 42 and ix.spec(b.stream_id).name.startswith("numpy_legacy:normal")]


def test_whole_number_block_after_other_whole_numbers(small_index_dir):
    ix = StreamIndex(small_index_dir)
    for k in (5, 22, 100):
        col = np.concatenate([other_values(k, 0), generated_block()])
        assert seed42_blocks(ix, seq(col, 0.5)) == [(k, k + 150, 0, None)], k


def test_whole_number_block_before_other_whole_numbers(small_index_dir):
    ix = StreamIndex(small_index_dir)
    col = np.concatenate([generated_block(), other_values(50, 0)])
    assert seed42_blocks(ix, seq(col, 0.5)) == [(0, 150, 0, None)]


def test_block_in_the_middle_of_a_long_column(small_index_dir):
    ix = StreamIndex(small_index_dir)
    col = np.concatenate([other_values(400, 0, 1), generated_block(), other_values(300, 0, 2)])
    assert seed42_blocks(ix, seq(col, 0.5)) == [(400, 550, 0, None)]


def test_whole_number_block_under_three_decimal_values(small_index_dir):
    """The layout of the paper's column: the precision of the whole column is 0.0005."""
    ix = StreamIndex(small_index_dir)
    col = np.concatenate([other_values(145, 3), other_values(22, 0, 3), generated_block()])
    s = seq(col, 0.0005)
    assert coarse_runs(col, 0.0005) == [(145, 317, 0.5)]
    assert seed42_blocks(ix, s) == [(167, 317, 0, 0.5)]
    block = [b for b in match_ordered(s, ix, coarse_streams=ix.stream_ids_for_seeds(SEEDS))][0]
    hit = hit_from_block(s, block, ix)
    assert hit.extra["block_precision"] == 0.5 and hit.obs_start == 167 and hit.n == 150
    assert hit.observed == [float(v) for v in col[167:317]]
    assert max(abs(o - g) for o, g in zip(hit.observed, hit.generated)) < 1.0      # the fitted line, to rounding


def test_coarse_runs_only_in_mixed_decimal_columns():
    three = other_values(300, 3)
    assert coarse_runs(three, 0.0005) == []                         # one precision throughout
    assert coarse_runs(np.round(three), 0.5) == []                  # whole numbers throughout
    assert coarse_runs(three, 0.37) == []                           # not a decimal precision (marker coordinates)
    mixed = np.concatenate([three[:50], np.round(three[50:50 + RUN_MIN - 1]), three[100:150]])
    assert coarse_runs(mixed, 0.0005) == []                         # run shorter than RUN_MIN
    mixed = np.concatenate([three[:50], np.round(three[50:90], 1), np.round(three[90:150]), three[150:]])
    assert coarse_runs(mixed, 0.0005) == [(50, 150, 0.05), (90, 150, 0.5)]


def test_scan_windows_cover_any_block_of_one_window_plus_one_stride():
    assert scan_windows(40) == [(0, 40)]                            # short column: the leading points only
    for n in (64, 318, 1000, 5000):
        wins = scan_windows(n)[1:]
        starts = [p for p, _ in wins]
        assert len(wins) <= SCAN_MAX_WINDOWS + 1 and all(m == SCAN_WINDOW for _, m in wins)
        assert starts[0] == 0 and starts[-1] == n - SCAN_WINDOW
        stride = max(b - a for a, b in zip(starts, starts[1:]))
        for lo in range(0, n - (SCAN_WINDOW + stride) + 1, 7):      # every block this long holds a window
            assert any(lo <= p and p + SCAN_WINDOW <= lo + SCAN_WINDOW + stride for p in starts)


def test_no_match_in_mixed_columns_without_a_stream(small_index_dir):
    ix = StreamIndex(small_index_dir)
    for k in range(3):
        col = np.concatenate([other_values(120, 3, 10 + k), other_values(200, 0, 20 + k)])
        assert match_ordered(seq(col, 0.0005), ix, coarse_streams=ix.stream_ids_for_seeds(SEEDS)) == []
