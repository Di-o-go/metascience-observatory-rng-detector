"""The triage note's one `Verdict:` line (rngdetect/report/triage_note.py): run_repo_agents sorts a
folder by it after a triage, a repo run and a re-review (both directions), and check_repo wants it."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from rngdetect.report import triage_note as T

HERE = Path(__file__).resolve().parent.parent


@pytest.fixture
def D(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("run_repo_agents_s", HERE / "scripts" / "run_repo_agents.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "OUT", tmp_path / "out")
    (tmp_path / "out").mkdir()
    return mod


def paper(screen: Path, name: str, note: str, group: str = "") -> Path:
    d = screen / group / name if group else screen / name
    d.mkdir(parents=True)
    (d / "metadata.json").write_text("{}")
    (d / "rng_triage.md").write_text(note)
    return d


def note(verdict, dec="note only"):
    return f"# Triage: x\n\nVerdict: {verdict}\nDecision: {dec}\n\n- **Reason:** r\n"


def test_parse_reads_the_verdict_and_decision_lines():
    assert T.parse(note("finding", "repo")) == ("finding", "repo")
    assert T.parse("- **Verdict:** `plot_jitter`\n**Decision:** not reproducible\n") == ("plot_jitter", "not reproducible")
    assert T.parse("Verdict: Borderline (imputation)\nDecision: pending") == ("borderline", "pending")
    for bad in ("Verdict: plot jitter\n", "Verdict: <finding | borderline>\n", "Category: C\nArtefact type: none\n",
                "The verdict: finding\n"):
        assert T.parse(bad)[0] is None, bad
    assert set(T.VERDICTS) == set(T._GROUP) and all(T.is_finding(v) == (T.group(v) == "") for v in T.VERDICTS)


@pytest.mark.parametrize("verdict, where", [
    ("finding", ""), ("borderline", ""), ("disclosed_use", "likely_innocent"), ("other_innocent", "likely_innocent"),
    ("plot_jitter", "screen_artefacts"), ("graphic_element", "screen_artefacts"), ("loose_fit", "screen_artefacts")])
def test_placement(D, tmp_path, verdict, where):
    d = paper(tmp_path / "s", "p", note(verdict))
    assert D.placement(d) == where and D.is_finding(d) == (where == "")
    assert D.triage_info(d) == (verdict, "note only")


def test_a_note_without_a_verdict_sorts_nothing(D, tmp_path):
    s = tmp_path / "s"
    d = paper(s, "p", "# Triage: x\n\nCategory: C\nDecision: pending\n")
    assert D.placement(d) is None and not D.is_finding(d) and D.sort_folder(s, d) == d


def test_a_rereview_moves_the_folder_either_way(D, tmp_path):
    s = tmp_path / "s"
    d = paper(s, "p1", note("finding", "pending"))
    assert D.sort_folder(s, d) == d                                  # a finding stays at the top level
    (d / "rng_triage.md").write_text(note("loose_fit", "not reproducible"))
    d = D.sort_folder(s, d)
    assert d == s / "screen_artefacts" / "p1" and d.is_dir()
    (d / "rng_triage.md").write_text(note("disclosed_use"))
    d = D.sort_folder(s, d)
    assert d == s / "likely_innocent" / "p1"                         # between groups
    (d / "rng_triage.md").write_text(note("borderline", "pending"))
    d = D.sort_folder(s, d)
    assert d == s / "p1" and D.is_finding(d)                         # and back to the top level
    assert len((tmp_path / "out" / "moves.tsv").read_text().splitlines()) == 3


def test_the_prompts_use_the_verdict_and_keep_the_rereview_hook(D):
    body = D.prompt_body("triage_agent.md")
    assert D.SKIP_EXISTING in body
    for name in ("triage_agent.md", "reproduction_repo_agent.md"):
        text = D.prompt_body(name)
        assert "Verdict: <" in text and all(f"`{v}`" in text for v in T.VERDICTS), name
        assert "Category:" not in text and "Artefact type" not in text and "category A" not in text, name


def gate(d: Path) -> str:
    return subprocess.run([sys.executable, str(HERE / "scripts" / "check_repo.py"), str(d), "--no-run"],
                          capture_output=True, text=True).stdout


@pytest.mark.parametrize("text, ok", [
    (note("finding", "pending"), True), (note("disclosed_use"), True), (note("loose_fit", "not reproducible"), True),
    (note("finding", "not reproducible"), True),
    ("# Triage: x\n\nCategory: C\nDecision: pending\nArtefact type: none\n", False),     # the old format
    (note("finding", "pending") + "Category: C\n", False),                               # a leftover letter line
    ("# Triage: x\n\nVerdict: plot jitter\nDecision: note only\n", False),
    (note("plot_jitter", "repo"), False),                                                # a repo is for a finding
])
def test_gate_wants_one_verdict_line(tmp_path, text, ok):
    d = paper(tmp_path, "p", text)
    out = gate(d)
    assert ("RESULT: PASS" in out) == ok, out
