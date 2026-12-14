"""The follow-up search accepts planted continuations and rejects unrelated columns (Dan, 2026-12-14)."""
import numpy as np

from rngdetect.report import extend as E

L = 4000


def _real(generator, seed, length):
    r = np.random.RandomState(seed)
    return r.standard_normal(length) if ":normal" in generator else r.random_sample(length)


def _search(columns, generator="numpy_legacy:uniform", continues=(100,), **kw):
    streams = [{"generator": generator, "seed": 42, "continues": list(continues)}]
    return {r["column"]: r for r in E.search(columns, streams, "10.1/x", length=L, real=_real, n_decoys=5, **kw)["results"]}


def test_a_rounded_continuation_is_accepted_and_charged_for_one_position():
    u = _real("numpy_legacy:uniform", 42, L)
    out = _search({"score": [str(int(x)) for x in np.round(100 * u[100:200])]})["score"]
    assert out["accepted"] and out["kind"] == "affine" and out["position"] == 100 and out["continues"]
    assert out["position_cost_bits"] == 0


def test_a_searched_position_pays_for_every_position():
    u = _real("numpy_legacy:uniform", 42, L)
    out = _search({"x": [f"{x:.3f}" for x in 5 + 2 * u[1500:1540]]})["x"]
    assert out["accepted"] and out["position"] == 1500 and not out["continues"]
    assert abs(out["position_cost_bits"] - np.log2(L - 40 + 1)) < 0.01


def test_sorted_category_and_row_order_columns_are_found():
    u = _real("numpy_legacy:uniform", 42, L)
    z = _real("numpy_legacy:normal", 42, L)
    out = _search({"sorted": [f"{x:.4f}" for x in np.sort(10 * u[300:360])],
                   "sex": ["M" if x < 0.5 else "F" for x in u[400:480]]})
    assert out["sorted"]["accepted"] and out["sorted"]["kind"] == "sorted" and out["sorted"]["position"] == 300
    assert out["sex"]["accepted"] and out["sex"]["kind"] == "category" and out["sex"]["position"] == 400
    ages = np.sort(np.random.RandomState(7).randint(60, 71, 77))[np.argsort(np.argsort(z[0:77]))]
    got = _search({"age": [str(a) for a in ages]}, generator="numpy_legacy:normal", continues=())["age"]
    assert got["accepted"] and got["kind"] == "order" and got["position"] == 0


def test_short_category_columns_and_unrelated_columns_are_rejected():
    u = _real("numpy_legacy:uniform", 42, L)
    r = np.random.RandomState(99)
    out = _search({"sex": ["M" if x < 0.5 else "F" for x in u[400:416]],      # 16 rows: under 14 bits, cannot pay the search
                   "noise": [f"{x:.2f}" for x in r.normal(50, 10, 60)],
                   "ints": [str(x) for x in r.randint(0, 5, 40)],
                   "skipped": ["1", "2", "3", "4", "5", "6", "7", "8", "9"]}, skip={"skipped"})
    assert not out["sex"].get("accepted") and not out["noise"].get("accepted") and not out["ints"].get("accepted")
    assert out["skipped"]["status"] == "not searched"


def test_no_extension_is_accepted_on_unrelated_papers():
    """200 unrelated synthetic columns of the kinds papers hold: none may be accepted."""
    r = np.random.RandomState(1)
    cols = {}
    for i in range(50):
        n = int(r.randint(8, 80))
        cols[f"int{i}"] = [str(x) for x in r.randint(0, int(r.choice([2, 5, 20, 100])), n)]
        cols[f"dec{i}"] = [f"{x:.{int(r.randint(0, 3))}f}" for x in r.normal(10, 3, n)]
        cols[f"cat{i}"] = list(r.choice(["a", "b", "c"][:int(r.randint(2, 4))], n))
        cols[f"sort{i}"] = [f"{x:.1f}" for x in np.sort(r.uniform(0, 100, n))]
    out = _search(cols)
    assert [c for c, x in out.items() if x.get("accepted")] == []
