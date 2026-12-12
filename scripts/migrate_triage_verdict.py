"""One-off (2026-12-12): rewrite every RNG triage note from `Category` + `Artefact type` to one
`Verdict` line (rngdetect/report/triage_note.py), then move each folder to its verdict's group.

    python scripts/migrate_triage_verdict.py PROJECTS_ROOT [--apply]

Without --apply it only prints the counts. Originals go to runs/verdict_migration_20261212/notes_before/,
and every note's old and new values to runs/verdict_migration_20261212/rng_notes.csv.
"""
import collections
import csv
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rngdetect.report import triage_note as T  # noqa: E402

ROOT = Path(sys.argv[1]).resolve()
APPLY = "--apply" in sys.argv
OUT = Path(__file__).resolve().parents[1] / "runs" / "verdict_migration_20261212"
PROJECTS = ("rng_europepmc_screen", "rng_europepmc_screen_pdfs", "rng_ground_truth")
CAT = re.compile(r"^(\**)Category(\**:?\**)[ \t]*([ABC])\b[^\n]*$", re.M | re.I)
TYPE = re.compile(r"^[-*\s]*\**Artefact type:?\**:?\s*`?(plot_jitter|graphic_element|loose_fit|other_innocent|"
                  r"disclosed_use|none)\b[^\n]*\n?", re.M | re.I)


def folders(screen: Path):
    for d in sorted(screen.iterdir()):
        if not d.is_dir() or d.is_symlink():
            continue
        if (d / "metadata.json").exists():
            yield d
        else:
            yield from (e for e in sorted(d.iterdir()) if e.is_dir() and not e.is_symlink() and (e / "metadata.json").exists())


rows, counts, problems = [], collections.Counter(), []
for proj in PROJECTS:
    screen = ROOT / proj
    if not screen.is_dir():
        continue
    for d in folders(screen):
        p = d / T.NAME
        if not p.exists():
            continue
        t = p.read_text(errors="replace")
        was = "" if d.parent == screen else d.parent.name
        if T.parse(t)[0]:                                     # already migrated
            verdict, cat, typ = T.parse(t)[0], "", ""
        else:
            c, a = CAT.search(t), TYPE.search(t)
            cat, typ = (c.group(3).upper() if c else None), (a.group(1).lower() if a else None)
            if cat == "A" and typ and typ != "none":
                verdict = typ
            elif cat in ("B", "C") and typ in (None, "none"):
                verdict = "borderline" if cat == "B" else "finding"
            else:
                problems.append((proj, d.name, cat, typ))
                continue
            new = CAT.sub(lambda m: f"{m.group(1)}Verdict{m.group(2)} {verdict}", t, count=1)
            new = TYPE.sub("", new, count=1)
            assert T.parse(new)[0] == verdict, (d, verdict)
            if APPLY:
                bk = OUT / "notes_before" / proj
                bk.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, bk / f"{d.name}.md")
                p.write_text(new)
        dest_group = T.group(verdict)
        now = was
        if dest_group != was:
            dest = screen / dest_group / d.name if dest_group else screen / d.name
            if dest.exists():
                problems.append((proj, d.name, "move blocked", str(dest)))
            elif APPLY:
                dest.parent.mkdir(exist_ok=True)
                shutil.move(str(d), str(dest))
                with open(OUT.parent / "repo_agents" / "moves.tsv", "a") as fh:
                    fh.write(f"{datetime.now().isoformat(timespec='seconds')}\t{d}\t{dest}\n")
                now = dest_group
            else:
                now = dest_group
        counts[(proj, verdict, was or "top", now or "top")] += 1
        rows.append((proj, d.name, cat, typ, verdict, was or "top", now or "top"))

for k, n in sorted(counts.items()):
    print(f"{n:5d}  {k[0]:28s} {k[1]:16s} {k[2]:17s} -> {k[3]}")
print(len(rows), "notes;", sum(1 for r in rows if r[5] != r[6]), "folder moves;", len(problems), "problems")
for x in problems:
    print("  PROBLEM", x)
if APPLY:
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "rng_notes.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["project", "paper", "old_category", "old_artefact_type", "verdict", "folder_before", "folder_after"])
        w.writerows(rows)
