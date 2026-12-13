"""The agent prompts and scripts run on any Linux or macOS machine: no path of one computer in them,
and `run_repo_agents.prompt_body` fills this machine's interpreter and checkout into every prompt."""

import importlib.util
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
#: A home folder (Linux, macOS), a conda install or a Dropbox folder named in the text. (The gates'
#: own local-path patterns, such as `(/home/|/Users/|Dropbox/)`, name no folder and do not match.)
MACHINE_PATH = re.compile(r"/home/[a-z]|/Users/[A-Za-z]|anaconda3|miniconda3|Dropbox/[A-Za-z]")
#: The placeholders each driver fills, beside the MACHINE ones that `prompt_body` fills for all.
FILLED = {
    "triage_agent.md": {"{FOLDERS}", "{AI_NAME}", "{TODAY}"},
    "reproduction_repo_agent.md": {"{PAPER_FOLDER}", "{PUSH}", "{PRIOR_TRIAGE}", "{AI_NAME}",
                                   "{COMMIT_TRAILER}", "{SCREEN_DIR}"},
    "recipe_fix_agent.md": {"{REPO}", "{SCRATCH}", "{PROBLEM}"},
    "overlay_backfill_agent.md": {"{REPO}", "{PAPER_FOLDER}", "{TEMPLATE}", "{SCRATCH}"},
    "reuse_triage_agent.md": {"{FOLDER}", "{AI_NAME}"},
}


@pytest.fixture(scope="module")
def D():
    spec = importlib.util.spec_from_file_location("run_repo_agents_p", HERE / "scripts" / "run_repo_agents.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_no_machine_paths_in_prompts_scripts_or_docs():
    files = subprocess.run(["git", "-C", str(HERE), "ls-files", "prompts", "scripts", "rngdetect", "docs",
                            "README.md"], capture_output=True, text=True, check=True).stdout.split()
    bad = [f"{f}:{i}" for f in files if f.endswith((".md", ".py", ".sh", ".txt"))
           for i, line in enumerate((HERE / f).read_text(errors="replace").splitlines(), 1)
           if MACHINE_PATH.search(line)]
    assert not bad, "paths of one machine: " + ", ".join(bad)


@pytest.mark.parametrize("name", sorted(FILLED))
def test_prompt_body_fills_this_machine(D, name):
    body = D.prompt_body(name)
    assert "{PYTHON}" not in body and "{RNGDETECT_REPO}" not in body
    left = set(re.findall(r"\{[A-Z_]+\}", body)) - FILLED[name]
    assert not left, f"{name}: placeholders no driver fills: {sorted(left)}"


def test_interpreter_is_the_running_one_unless_set(D, monkeypatch):
    assert D.PY == sys.executable or D.PY == __import__("os").environ.get("RNGDETECT_PYTHON")
    body = D.prompt_body("triage_agent.md")
    assert f"cd {shlex.quote(str(HERE))} && {shlex.quote(D.PY)} scripts/check_repo.py" in body


def test_paths_with_spaces_are_quoted(D, monkeypatch):
    monkeypatch.setitem(D.MACHINE, "{RNGDETECT_REPO}", shlex.quote("/Volumes/My Disk/rngdetect"))
    assert "cd '/Volumes/My Disk/rngdetect' && " in D.prompt_body("triage_agent.md")
