"""Stata mt64 and kiss32 streams against the reference values printed in Stata's manuals."""

import numpy as np
import pytest
from scipy.special import ndtri

from rngdetect.generators import SPEC_BY_NAME, generate
from rngdetect.generators import stata
from rngdetect.index.lookup import StreamIndex
from rngdetect.match.ordered import match_ordered
from rngdetect.report.replay import replay_script
from rngdetect.sources.model import Provenance, Sequence

# [R] set seed (Stata 14+ and Stata 13 manuals), [FN] Random-number functions
MT64_REF = {123456789: [0.348871704556195, 0.266885709753138],
            472195: [0.713028143573182, 0.920524469911484],
            12345: [.3576297, .4004426, .6893833]}
KISS32_REF = {123456789: [0.136984078446403146, 0.643220667960122228],
              472195: [0.247166610788553953, 0.593119932804256678]}


@pytest.mark.parametrize("seed", list(MT64_REF))
def test_mt64_matches_stata_manual(seed):
    want = MT64_REF[seed]
    got = generate(SPEC_BY_NAME["stata_mt64:uniform"], seed, len(want))
    digits = 7 if seed == 12345 else 15
    assert got == pytest.approx(want, abs=0.6 * 10.0 ** -digits)


@pytest.mark.parametrize("seed", list(KISS32_REF))
def test_kiss32_matches_stata_manual(seed):
    got = generate(SPEC_BY_NAME["stata_kiss32:uniform"], seed, 2)
    assert got == pytest.approx(KISS32_REF[seed], abs=1e-17)


def test_mt64_vectorised_matches_scalar_reference_across_twists():
    # scalar MT19937-64 (Matsumoto & Nishimura reference code), first 700 outputs
    M = (1 << 64) - 1
    mt = [7] + [0] * 311
    for i in range(1, 312):
        mt[i] = (6364136223846793005 * (mt[i - 1] ^ (mt[i - 1] >> 62)) + i) & M
    out, idx = [], 312
    for _ in range(700):
        if idx >= 312:
            for i in range(312):
                x = (mt[i] & 0xFFFFFFFF80000000) | (mt[(i + 1) % 312] & 0x7FFFFFFF)
                mt[i] = mt[(i + 156) % 312] ^ (x >> 1) ^ (0xB5026F5AA96619E9 if x & 1 else 0)
            idx = 0
        x = mt[idx]; idx += 1
        x ^= (x >> 29) & 0x5555555555555555
        x ^= (x << 17) & 0x71D67FFFEDA60000
        x ^= (x << 37) & 0xFFF7EEE000000000
        x ^= x >> 43
        out.append((((x & M) >> 11) | 1) * 2.0 ** -53)   # Stata sets the lowest of the 53 bits
    assert np.array_equal(stata.mt64_uniform([7], 700)[0], out)


def test_invnormal_is_ndtri_of_runiform():
    u = generate(SPEC_BY_NAME["stata_kiss32:uniform"], 5, 50)
    assert np.array_equal(generate(SPEC_BY_NAME["stata_kiss32:normal:invnormal"], 5, 50), ndtri(u))


def test_kiss32_rnormal_spec_needs_export(monkeypatch, tmp_path):
    monkeypatch.setenv("RNGDETECT_STATA_EXPORT", str(tmp_path))
    with pytest.raises(RuntimeError):
        generate(SPEC_BY_NAME["stata_kiss32:normal"], 1, 10)


# Stata/MP 19.0 (Mac, Apple Silicon) export of 2026-12-14, printed with %24.16e
STATA19_RUNIFORM_42 = [0.7551555329545391, 0.6390313938546975, 0.7521452007480266, 0.13627268363243716]
STATA19_RNORMAL_LAUNCH = [2.025587822749772, 1.0426311244960385, 0.29771235943439134, -1.722131651532008,
                          -0.72919952003246, 0.8618260782604765, -0.2393540123696378, 0.5165489944471661,
                          -1.8120157366949066, -1.015124376833262, 1.095367580002611, 1.3326492353548138]


def test_mt64_runiform_is_bit_exact_against_stata19():
    assert stata.mt64_uniform([42], 4)[0].tolist() == STATA19_RUNIFORM_42
    u = stata.mt64_uniform([1, 2, 3], 2000)
    assert np.all((u * 2.0 ** 53) % 2 == 1) and u.min() > 0 and u.max() < 1      # odd multiples of 2^-53


def test_mt64_rnormal_matches_stata19(monkeypatch, tmp_path):
    monkeypatch.setenv("RNGDETECT_STATA_EXPORT", str(tmp_path))                     # no export needed
    z = generate(SPEC_BY_NAME["stata_mt64:normal"], stata.LAUNCH_SEED, 12)
    assert z == pytest.approx(STATA19_RNORMAL_LAUNCH, abs=1e-13)
    assert generate(SPEC_BY_NAME["stata_mt64:normal"], 2024, 5869)[5868] == pytest.approx(-4.282132451903338, abs=1e-13)  # tail


def test_mt64_rnormal_words_used_and_moments():
    raw = stata.mt64_raw([5, 6, 7, 8], 70_000)
    z, used = stata.rnormal_from_raw(raw, 20_000)
    assert 3.05 < used.mean() / 20_000 < 3.16                                      # 3 per draw, 2 more per rejection
    assert abs(z.mean()) < 0.02 and abs(z.std() - 1) < 0.02
    one = stata.rnormal_from_raw(raw[2:3], 20_000)[0]                              # a row alone gives the same draws
    assert np.array_equal(one[0], z[2])
    with pytest.raises(ValueError):
        stata.rnormal_from_raw(raw[:, :1000], 20_000)


# Stata/MP 19.0 export (checks.csv): set rng mt64, set seed s, gen x = runiformint(a, b)
STATA19_RUNIFORMINT = {
    (1, 6, 0): [2, 1, 5, 5, 1, 6, 4, 4, 6, 3, 3, 4, 6, 5, 3, 2],
    (0, 99, 42): [96, 81, 96, 17, 12, 73, 47, 35, 49, 1, 67, 87, 81, 96, 57, 5],
    (1, 1000000, 12345): [375002, 419895, 722871, 586926, 602356, 217780, 30056, 722390,
                          492143, 217216, 4124, 13663, 440845, 646124, 938354, 430584],
}


@pytest.mark.parametrize("a,b,seed", list(STATA19_RUNIFORMINT))
def test_mt64_runiformint_matches_stata19(a, b, seed):
    assert stata.mt64_runiformint([seed], a, b, 16)[0].tolist() == STATA19_RUNIFORMINT[(a, b, seed)]


def test_runiformint_rejection_and_power_of_two():
    raw = stata.mt64_raw([7], 5000)[0]
    u = stata.mt64_uniform([7], 5000)[0]
    v, used = stata.runiformint_from_raw(raw, 65, 80)                    # 16 values: no rejection, = floor
    assert len(v) == 5000 and np.array_equal(v, 65 + np.floor(16 * u).astype(int))
    v, used = stata.runiformint_from_raw(raw, 38, 51)                    # 14 of 16 kept
    assert 0.85 < len(v) / 5000 < 0.90 and v.min() == 38 and v.max() == 51
    assert np.array_equal(v, 38 + (raw[used] >> np.uint64(60)).astype(int))
    assert not np.array_equal(v[:200], 38 + np.floor(14 * u[:200]).astype(int))
    assert np.all(stata.mt64_runiformint([3, 4], 5, 5, 10) == 5)          # a == b uses no bits
    rows = stata.mt64_runiformint([7, 8], 38, 51, 300)
    assert np.array_equal(rows[0], v[:300])


def test_stata_column_found_with_replay(small_index_dir):
    ix = StreamIndex(small_index_dir)
    u = stata.mt64_uniform([42], 60)[0]
    vals = np.round(120 + 15 * ndtri(u), 1)          # set seed 42; gen sbp = round(120+15*invnormal(runiform()), .1)
    seq = Sequence(vals, True, Provenance("tabular", "f.csv", "", "sbp", "column"), 0.05, "data")
    blocks = match_ordered(seq, ix)
    assert blocks
    b = blocks[0]
    assert ix.spec(b.stream_id).name == "stata_mt64:normal:invnormal" and ix.seed(b.stream_id) == 42
    assert "set seed 42" in SPEC_BY_NAME["stata_mt64:normal:invnormal"].snippet(42)
    h = dict(generator="stata_mt64:normal:invnormal", seed=42, offset=0, n=60, loc=120.0, scale=15.0, a=0, b=1,
             locator="", family="sbp", axis="column", scope="family", obs_start=0, obs_end=60, tier=1,
             max_abs_resid=0.05, kind="ordered")
    assert "invnormal(runiform())" in replay_script([h])


# ---------------------------------------------------------------- export round trip (fake Stata output)
def _fake_export(d, seeds, L=300):
    """What scripts/stata_export.do writes, made from the reimplementation (rnormal faked as ndtri)."""
    import pandas as pd
    d.mkdir(exist_ok=True)
    (d / "seeds.txt").write_text("\n".join(map(str, seeds)) + "\n")
    rows = []
    for rng in ("mt64", "kiss32"):
        u = (stata.mt64_uniform if rng == "mt64" else stata.kiss32_uniform)(seeds, 2000)
        z = ndtri(u[:, :L])
        for part, k0 in enumerate(range(0, len(seeds), 2), start=1):
            pd.DataFrame({f"z{k + 1}": z[k] for k in range(k0, min(k0 + 2, len(seeds)))}).to_stata(
                d / f"rnormal_{rng}_part{part}.dta", write_index=False)
        for k, s in enumerate(seeds):
            rows += [("runiform", rng, s, i + 1, u[k, i]) for i in range(50)]
            rows += [("rnormal", rng, s, i + 1, z[k, i]) for i in range(200)]
            rows += [("rnormal_120_15", rng, s, i + 1, 120 + 15 * z[k, i]) for i in range(200)]
            rows += [("runiformint(1;6)", rng, s, i + 1, 1 + np.floor(6 * u[k, i])) for i in range(200)]
            rows += [("after_rnormal_10", rng, s, i + 1, u[k, 10 + i]) for i in range(20)]
            if rng == "mt64":                    # pretend rnormal() takes 1 uniform, or 2 when u < 0.1
                pos = 0
                for i in range(30):
                    pos += 1 if u[k, pos] >= 0.1 else 2
                    rows += [("interleaved_rnormal", rng, s, i + 1, 0.0), ("interleaved_runiform", rng, s, i + 1, u[k, pos])]
                    pos += 1
                rows += [("runiform_ab_float", "default", s, i + 1, float(np.float32(.03 + .02 * u[k, i]))) for i in range(50)]
                x = np.full(60, np.nan); x[2::3] = u[k, :20]
                rows += [("runiform_if_mod3", "default", s, i + 1, x[i]) for i in range(60)]
            if rng == "kiss32":
                rows += [("uniform", "v13", s, i + 1, u[k, i]) for i in range(50)]
                rows += [("rnormal", "v13", s, i + 1, z[k, i]) for i in range(200)]
    with open(d / "checks.csv", "w") as f:
        f.write("test,rng,seed,i,value\n")
        for t, r, s, i, v in rows:
            f.write(f"{t},{r},{s},{i},{v:24.16e}\n" if np.isfinite(v) else f"{t},{r},{s},{i},.\n")
    fresh = stata.mt64_uniform([stata.LAUNCH_SEED], 20)[0]
    (d / "fresh_session.csv").write_text("rng_current,i,u\n" + "".join(f"mt64,{i + 1},{v:24.16e}\n" for i, v in enumerate(fresh)))
    return z


def test_export_parts_load_and_check(tmp_path, monkeypatch):
    seeds = [0, 42, 123456789]
    d = tmp_path / "out"
    z = _fake_export(d, seeds)
    monkeypatch.setenv("RNGDETECT_STATA_EXPORT", str(d))
    got = generate(SPEC_BY_NAME["stata_kiss32:normal"], 42, 100)
    assert np.array_equal(got, z[1, :100])
    assert (d / "rnormal_kiss32.bin").exists()                     # parts cached as .bin
    rep = "\n".join(stata.check_export(d, search=5000))
    assert "mt64 runiform(): 3 of 3 seeds match stata_mt64 bit for bit" in rep and "version 13 prefix, uniform(): 3 of 3 seeds are stata_kiss32" in rep
    assert "fresh session (mt64): equals" in rep
    assert "rnormal mt64: parts agree with checks.csv on 3 of 3" in rep
    assert "rnormal(120,15) kiss32: equals 120 + 15*rnormal() on 3 of 3" in rep
    assert "version 13 rnormal(): equals set rng kiss32 rnormal() on 3 of 3" in rep
    assert "after_rnormal_10 mt64: offsets [10, 10, 10]" in rep
    assert "runiformint(1;6) kiss32: equals 1 + floor(6*runiform()) on 3 of 3" in rep
    assert "rnormal() mt64, uniforms per call over 90 calls: 1 uniform:" in rep and "2 uniforms:" in rep
    assert "runiform_ab_float: equals the formula (stored as float) on 3 of 3" in rep
    assert "draws only for the kept rows on 3 of 3 seeds, one draw for every row on 0 of 3" in rep


def test_check_stops_on_runiform_mismatch(tmp_path):
    d = tmp_path / "out"
    _fake_export(d, [5])
    lines = (d / "checks.csv").read_text().splitlines()
    i = next(k for k, ln in enumerate(lines) if ln.startswith("runiform,kiss32,5,1,"))
    lines[i] = "runiform,kiss32,5,1, 5.0000000000000000e-01"
    (d / "checks.csv").write_text("\n".join(lines) + "\n")
    with pytest.raises(RuntimeError, match="kiss32 runiform seed 5"):
        stata.check_export(d, search=1000)


def test_export_seeds_cover_main_and_decoy():
    from rngdetect.generators.seeds import decoy_seeds, default_seeds
    s = stata.export_seeds()
    assert len(s) == len(set(s)) and max(s) <= 2**31 - 1
    assert stata.LAUNCH_SEED in s and set(decoy_seeds(len(default_seeds()))) <= set(s)


# ---------------------------------------------------------------- runiformint() as a screen family
@pytest.mark.parametrize("m", stata.RUNIFORMINT_N)
def test_runiformint_stream_floors_to_runiformint(m):
    x = generate(SPEC_BY_NAME[f"stata_mt64:uniform:int{m}"], 42, 400)
    assert x.min() >= 0 and x.max() < 1
    for r in (m, 2 * m, 4 * m):                     # r and 2r reject the same outputs: one stream
        for a in (0, 1, -3):
            want = stata.mt64_runiformint([42], a, a + r - 1, 400)[0]
            assert np.array_equal(a + np.floor(r * x).astype(np.int64), want), (r, a)


def test_runiformint_stream_vectorised_and_power_of_two():
    rows = stata.mt64_runiformint_stream([3, 4, 5], 7, 300)
    assert np.array_equal(rows[1], stata.mt64_runiformint_stream([4], 7, 300)[0])
    assert np.array_equal(stata.mt64_runiformint_stream([4], 8, 300)[0], stata.mt64_uniform([4], 300)[0])
    assert stata.runiformint_n("int25") == 25 and stata.runiformint_n("uniform") is None
    assert all(m % 2 for m in stata.RUNIFORMINT_N)   # an even range is its odd part's stream
    with pytest.raises(ValueError):
        stata.generate("kiss32", "int5", 1, 10)


def _int_column(a, b, seed, n, file="f.csv"):
    v = stata.mt64_runiformint([seed], a, b, n)[0].astype(float)
    return Sequence(v, True, Provenance("tabular", file, "", "score", "column"), 0.5, "data")


@pytest.mark.parametrize("a,b,seed,file,want", [
    (1, 6, 42, "dice.csv", "runiformint(1, 6)"),         # shortlist seed: the coarse scan finds it anywhere
    (0, 99, 13, "pct.csv", "runiformint(0, 99)"),
    (1, 5, 7, "likert.csv", "runiformint(1, 5)"),
    (0, 10, 9, "pain.dta", "runiformint(0, 10)"),         # seed 9 is not on the shortlist: the .dta pass
])
def test_runiformint_column_found_with_replay(small_index_dir, a, b, seed, file, want):
    from rngdetect.screen import screen_sequences
    ix = StreamIndex(small_index_dir)
    hits = screen_sequences([_int_column(a, b, seed, 120, file)], ix, matchers=("ordered",))
    assert hits
    h = hits[0]
    m = b - a + 1
    while m % 2 == 0:
        m //= 2
    assert h.generator == f"stata_mt64:uniform:int{m}" and h.seed == seed and h.offset == 0
    assert want in replay_script([h.to_dict()])
    assert "runiformint(a, a+" in SPEC_BY_NAME[h.generator].snippet(seed)


def test_runiformint_column_off_the_shortlist_needs_native_pass_or_deep(small_index_dir):
    from rngdetect.screen import screen_sequences
    ix = StreamIndex(small_index_dir)
    assert not screen_sequences([_int_column(0, 10, 9, 120)], ix, matchers=("ordered",))
    hits = screen_sequences([_int_column(0, 10, 9, 120)], ix, matchers=("ordered",), deep=True)
    assert [(h.generator, h.seed) for h in hits][:1] == [("stata_mt64:uniform:int11", 9)]
