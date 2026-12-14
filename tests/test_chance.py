"""The chance scorer: detector groups, accepted extensions, and what is refused (Dan, 2026-12-14)."""
import csv
import json
import math

import numpy as np
import pytest

from rngdetect.report import chance as C
from rngdetect.report import extend as E

HEAD = "group,tier,columns,rows,free_parameters,position,tolerance,extension_column,seed,note\n"


def repo(tmp_path, cols: dict[str, list[str]], claims: str, ext: dict | None = None):
    n = max(len(v) for v in cols.values())
    with open(tmp_path / "compare.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["row"] + [f"{c}_{x}" for c in cols for x in ("published", "generated", "diff")])
        for i in range(n):
            w.writerow([i + 1] + [x for c in cols for x in ((cols[c][i], cols[c][i], "0") if i < len(cols[c]) else ("", "", ""))])
    (tmp_path / "claims.csv").write_text(HEAD + claims)
    if ext is not None:
        (tmp_path / "extension_search.json").write_text(json.dumps(ext))
    return tmp_path


def test_eighteen_one_decimal_values_do_not_pass_the_cut(tmp_path):
    """The shape of PMC13462955: 18 values, one decimal, a fitted scale and shift."""
    u = np.random.RandomState(42).random_sample(18)
    r = C.score(repo(tmp_path, {"rms": [f"{x:.1f}" for x in 4.5 + 4 * u]}, "rms,detector,rms,,2,detector,,,42,\n"))
    assert r["independent_values"] == 18 and r["free_parameters"] == 2
    assert 60 < r["evidence_bits"] < 80 and not r["passes"]
    assert r["cost_bits"] == pytest.approx(C.SEARCH_BITS + math.log2(18), abs=0.01)
    assert "not below the 1 in 10,000" in C.section(r)


def test_consecutive_groups_on_one_seed_pass_and_pay_once(tmp_path):
    z = np.random.RandomState(42).standard_normal(60)
    cols = {"min": [f"{x:.4f}" for x in z[:30]], "max": [f"{x:.4f}" for x in 5 + z[30:]]}
    r = C.score(repo(tmp_path, cols, "min,detector,min,,2,detector,,,42,\nmax,detector,max,,2,continues,,,42,\n"))
    assert r["passes"] and r["chance"] == "less than 1 in a trillion"
    assert [g["cost_bits"] for g in r["groups"]] == [pytest.approx(C.SEARCH_BITS + math.log2(60), abs=0.01), 0.0]


def test_derived_and_uncounted_groups_add_nothing(tmp_path):
    z = np.random.RandomState(1).standard_normal(40)
    cols = {"a": [f"{x:.3f}" for x in z], "kg": [f"{x:.3f}" for x in z * 2.2]}
    one = C.score(repo(tmp_path, cols, "a,detector,a,,2,detector,,,1,\nkg,not_counted,kg,,,,,,,unit conversion\n"))
    assert one["independent_values"] == 40 and one["not_counted_values"] == 40
    assert "Not counted: 40 near-miss, repeated or untested values" in C.section(one)


def test_an_extension_must_have_been_accepted_by_the_follow_up_search(tmp_path):
    z = np.random.RandomState(1).standard_normal(40)
    cols = {"a": [f"{x:.3f}" for x in z], "sex": ["M"] * 40}
    claims = "a,detector,a,,2,detector,,,1,\nsex,extension,sex,,,,,sex,1,\n"
    with pytest.raises(C.ClaimsError, match="did not accept"):
        C.score(repo(tmp_path, cols, claims, {"results": [{"column": "sex", "accepted": False, "net_bits": 3.0}]}))
    ok = {"results": [{"column": "sex", "accepted": True, "net_bits": 30.0, "evidence_bits": 44.0, "n": 40, "kind": "category"}]}
    r = C.score(repo(tmp_path, cols, claims, ok))
    assert r["independent_values"] == 80 and r["groups"][1]["net_bits"] == 30.0


def test_a_figure_tolerance_wider_than_the_printed_digits_is_used(tmp_path):
    z = np.random.RandomState(3).standard_normal(30)
    cols = {"x": [f"{x:.6f}" for x in z]}
    tight = C.score(repo(tmp_path, cols, "x,detector,x,,2,detector,,,3,\n"))["evidence_bits"]
    loose = C.score(repo(tmp_path, cols, "x,detector,x,,2,detector,0.02,,3,\n"))["evidence_bits"]
    assert loose < tight - 100          # the 1e-4 x range floor already limits the tight case


def test_the_section_is_put_before_files_and_replaced_on_a_second_run(tmp_path):
    z = np.random.RandomState(42).standard_normal(30)
    d = repo(tmp_path, {"a": [f"{x:.4f}" for x in z]}, "a,detector,a,,2,detector,,,42,\n")
    (d / "README.md").write_text("# T\n\n## Finding\n\ntext\n\n## Files\n\n| f |\n\n**Funding stated.** None in the article.\n")
    C.write(d)
    C.write(d)
    t = (d / "README.md").read_text()
    assert t.count(C.HEADING) == 1 and t.index(C.HEADING) < t.index("## Files") and t.rstrip().endswith("None in the article.")
    assert json.loads((d / "chance.json").read_text())["independent_values"] == 30


def test_chance_words():
    assert C.one_in(-3.76) == "at most 1 in 5,700" and C.one_in(-13) == "less than 1 in a trillion"
    assert C.one_in(0.4) == "no better than 1 in 1" and C.one_in(-1.86) == "at most 1 in 72"


def test_coarse_whole_number_values_are_scored_on_their_order(tmp_path):
    """Whole months with a small spread carry about 2 bits each by tolerance, far more by order."""
    z = np.random.RandomState(42).standard_normal(44)
    months = np.clip(np.round(29 + 2.7 * z), 24, 34).astype(int)
    d = tmp_path
    with open(d / "compare.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["row", "published", "generated", "diff"])
        for i, (m, x) in enumerate(zip(months, 29 + 2.7 * z)):
            w.writerow([i + 1, m, repr(float(x)), "0"])
    (d / "claims.csv").write_text(HEAD + "months,detector,published,,2,detector,,,42,\n")
    r = C.score(d)
    assert r["groups"][0]["scored_on"] == "order" and r["passes"]
    rows = list(csv.reader(open(d / "compare.csv")))
    rows[5][1], rows[6][1] = "34", "24"                      # no longer monotone in the draws
    csv.writer(open(d / "compare.csv", "w", newline="")).writerows(rows)
    assert C.score(d)["groups"][0]["scored_on"] == "values"


def test_counting_some_of_a_run_of_draws_is_charged_as_a_choice(tmp_path):
    z = np.random.RandomState(0).standard_normal(25)
    d = repo(tmp_path, {"igd": [f"{x:.5f}" for x in z]}, "igd,detector,igd,,2,detector,,,0,,\n")
    (d / "claims.csv").write_text(HEAD.replace("seed,note", "seed,selected_from,note") + "igd,detector,igd,,2,detector,,,0,30,\n")
    r = C.score(d)
    assert r["groups"][0]["selected_from"] == 30
    assert r["cost_bits"] == pytest.approx(C.SEARCH_BITS + math.log2(25) + math.log2(math.comb(30, 25)), abs=0.01)
