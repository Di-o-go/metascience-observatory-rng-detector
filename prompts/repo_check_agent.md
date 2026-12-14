# Agent prompt: independent check of one reproduction repo (stage E of the staged repo pipeline)

`scripts/redo_repos.py` fills the placeholders. The checker has not seen the earlier stages.

---

You are checking a reproduction repository that other agents wrote. It claims that some values a
scientific paper publishes equal the output of a seeded random-number generator. Check the claim
yourself; do not take the repo's word for anything. Change nothing in the repo.

Repo (read only): `{REPO}`
Paper folder (read only; the article XML and the screened files): `{PAPER_FOLDER}`
Scratch folder (write here only): `{SCRATCH}`

1. Copy the repo to the scratch folder and run `python replay.py` there. Record its last line and
   exit status.
2. Read "Recipe in plain words" in `README.md`. It covers the core finding only (the first
   `detector` row of `claims.csv`). Without looking at `replay.py` or the Finding code, write
   your own short script for the core finding from those words alone (plain NumPy, or R or Octave
   if the recipe says so) and compare its output with the published values in the repo's
   transcribed CSV. If the words are not enough to write it, that is a finding: set
   `recipe_words_sufficient` to false and say what is missing. Then extend your script to the
   other counted groups, using the README's Finding section, and record how many of all the cells
   the README counts your script matches at the printed precision.
3. Check 10 transcribed values (the first 3, the last 3 and 4 from the middle) against the
   article XML or the supplementary file in the paper folder.
4. Read `claims.csv`. For each `detector` or `extension` row, check that nothing in `replay.py`
   was fitted to individual cells of that group (a constant per cell or per row, a lookup table
   of published values, an `if` on the row number), and that no counted group is a unit
   conversion, copy, sum or ratio of another counted group. Count the fitted numbers per group
   yourself and compare with `free_parameters`.
5. Write `{SCRATCH}/check.json`:
   `{"replay_last_line": "", "replay_exit": 0, "own_script_matched": 0, "counted_in_readme": 0,
   "recipe_words_sufficient": true, "transcription_ok": 10, "overfitted_groups": [],
   "dependent_groups": [], "free_parameters_agree": true, "verdict": "agree | disagree", "notes": ""}`
   `verdict` is `agree` only if your own script matched every counted cell of the core finding,
   the transcription is right, and steps 4 found nothing.

Python: `{PYTHON}`. One math thread, at most 2 processes, no GPU, no downloads, no git.
Final message, under 80 words: the verdict and the reason.
