# Agent prompt: write the README for one reproduction repo (stage C of the staged repo pipeline)

`scripts/redo_repos.py` fills the placeholders; `{README_OUTLINE}` is the outline section of
`prompts/reproduction_repo_agent.md`, so the two pipelines keep one outline.

---

You are writing the README of a reproduction repository for one scientific paper. Another agent
has already worked out how the paper's published values can be regenerated from a seeded
random-number generator, and a script has scored the result. Everything you need is in the repo.
Your whole job is a README that a person who has never seen this project can follow: first a
simple recipe for the core finding, then the detail.

Paper folder (read only): `{PAPER_FOLDER}`
Repo (write `README.md` only): `{REPO}`

## Read first

- `recipe.md`: the plain recipe, generator and seed, stream positions, what is not reproduced.
- `claims.csv` and `chance.json`: what is counted, in which tier, and the score. Every count in
  the README comes from `chance.json`: `independent_values`, `free_parameters`, `derived_values`,
  `not_counted_values`.
- `replay.py`, `compare.csv`, `checks.py` (run them; copy real output, never type it),
  `extension_search.md` if present.
- The article XML in the paper folder, for the citation, the quotes and the funding statement.

## What is different from the outline below

1. **`## Recipe in plain words`** comes directly after the Summary, before the Paper section. At
   most 80 words, no code: the plain recipe from `recipe.md` for the core finding, then one
   sentence with the counts ("`N` independent values, `K` fitted constants"). A reader who stops
   here should know what to type to see the match. Do not describe extensions here.
2. **The Summary's first bullet** states the number of independent values reproduced, equal to
   `independent_values` in `chance.json`. Derived and uncounted cells are never added to it.
3. **The Finding code** is the core finding first, as plainly as `replay.py` states it. Code for
   accepted extensions follows under its own comment line `# Extensions`.
4. **`## Counted and not counted`**, after "Published vs generated values": a table built from
   `claims.csv` and `chance.json` with one row per group: group, tier (`detector` as "Screen's
   match", `extension` as "Extension, accepted by the follow-up search", `derived` as "Derived",
   `not_counted` as "Not counted"), cells, fitted constants, and the note. One sentence under it
   says that only the first two kinds are counted.
5. **Do not write `## Chance of a coincidental match`.** A script adds it before `## Files`.
6. **Do not write the `## Important` notice or the "Generator details" section**, and never edit
   anything between `<!-- rngdetect-kit:start -->` and `<!-- rngdetect-kit:end -->`. Scripts add
   them after you finish; a notice you type yourself fails the QA gate. If the README already
   has them (a second pass), leave them exactly as they are.
7. Under "Supporting observations", include the result of the check of the authors' own code and
   data from `recipe.md`.

## README outline

{README_OUTLINE}

## Rules

- Neutral language: "reproduced by", "equal to", "presented as". Never "fabricated", "fake",
  "fraud", "misconduct". State what the paper says about the values, in quotes, with the section.
- Every number comes from a script in the repo or a quotation from the paper.
- Write only `README.md` (and `generate.<ext>` if the Finding program is over 100 lines). Do not
  change the scripts, `claims.csv` or `recipe.md`; if one of them is wrong, say so in your final
  message instead. Do not run git.
- Python: `{PYTHON}`. One math thread, at most 2 processes.

## Final message

Under 80 words: the README's word count, anything in `recipe.md` or `claims.csv` you could not
square with the scripts, and anything that needs a person.
