"""The verdict of a paper's triage note (`rng_triage.md`), read in one place.

A note's first lines are

    # Triage: <paper title>

    Verdict: <one of VERDICTS>
    Decision: <repo | note only | not reproducible | pending>

The verdict is the whole classification, after a first triage and after a re-review alike, and
the paper's folder follows from it (`group`). It replaced the A/B/C category, the artefact type
and the screen-artefact line on 2026-12-12.
"""

from __future__ import annotations

import re
from pathlib import Path

#: What each verdict means; the prompts carry the full definitions.
VERDICTS = {
    "finding": "presented as measured data or reported results, with no disclosure that the values were generated",
    "borderline": "unclear or weakly disclosed: random algorithm inputs the paper does not explain, or "
                  "imputed values the table does not mark",
    "disclosed_use": "the paper states, or makes evident, that the values are simulated, synthetic or random",
    "other_innocent": "innocent for another reason",
    "plot_jitter": "random spread of dots in a plot, or a jitter column",
    "graphic_element": "layout positions, legends, schematics, icons, demonstration figures",
    "loose_fit": "a chance match: a short series, near-constant, mostly-zero, ID or small-integer columns",
}
FINDINGS = ("finding", "borderline")
INNOCENT_GROUP = "likely_innocent"
ARTEFACT_GROUP = "screen_artefacts"
_GROUP = {"finding": "", "borderline": "", "disclosed_use": INNOCENT_GROUP, "other_innocent": INNOCENT_GROUP,
          "plot_jitter": ARTEFACT_GROUP, "graphic_element": ARTEFACT_GROUP, "loose_fit": ARTEFACT_GROUP}
DECISIONS = ("repo", "note only", "not reproducible", "pending")

VERDICT_RE = re.compile(r"^[-*\s]*\**Verdict:?\**:?\s*`?(" + "|".join(VERDICTS) + r")\b", re.M | re.I)
DECISION_RE = re.compile(r"^[-*\s]*\**Decision\**:?\**\s*(" + "|".join(DECISIONS) + r")", re.M | re.I)
NAME = "rng_triage.md"


def parse(text: str) -> tuple[str | None, str | None]:
    """(verdict, decision) of a note's text; None for a line that is missing or not understood."""
    v, d = VERDICT_RE.search(text), DECISION_RE.search(text)
    return (v.group(1).lower() if v else None), (d.group(1).lower() if d else None)


def read(paper_dir: Path) -> tuple[str | None, str | None]:
    """(verdict, decision) of the paper folder's note; (None, None) without a note."""
    p = Path(paper_dir) / NAME
    return parse(p.read_text(errors="replace")) if p.exists() else (None, None)


def is_finding(verdict: str | None) -> bool:
    return verdict in FINDINGS


def group(verdict: str | None) -> str | None:
    """The folder a verdict sorts into: "" (the project's top level), INNOCENT_GROUP or
    ARTEFACT_GROUP; None without a verdict."""
    return _GROUP.get(verdict) if verdict else None
