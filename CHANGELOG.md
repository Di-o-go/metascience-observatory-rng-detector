# Changelog

The version is `__version__` in `rngdetect/__init__.py`, also declared in `pyproject.toml`
(`tests/test_tool_stamp.py` fails if they disagree). Every screening result records it in
`provenance.tool` (`tool-stamp/1`: the release, the full commit, whether the package had
uncommitted edits, and a hash of its code). Bump it by hand:

- **MAJOR**: an output or export schema changed in a way that breaks a reader.
- **MINOR**: the same file or paper may now produce different matches or findings (a new
  generator, reader, matcher, threshold or index content).
- **PATCH**: a fix that provably leaves results unchanged.

Two results with the same MAJOR.MINOR differ because of the papers, not the detector.

## 0.5.0 — 2026-12-14

- `rngdetect screen` finds a block of rounded values that does not start its column. The
  correlation scan for coarse columns aligned only the leading values, at stream positions at or
  after the column's first value; it now also aligns sliding windows (32 values, at most 24 per
  column). Its evidence counts the windows tried, so a coarse hit on a column of 64 or more
  values scores up to 4.6 bits lower than before.
- Mixed-precision columns: a run of 20 or more cells with fewer decimals than the rest of the
  column is also matched on its own at its own precision (`extra.block_precision` on the hit).
  Before, the column's finest cells set a tolerance no rounded block could meet.
- The CPU correlation scan uses FFTs (about 2 s per coarse column on the shortlist, was about 9 s).
- Case: Source Data of 10.1038/s41586-026-10464-0, Fig. 2d, 10 degree column
  (`tests/test_mid_column_blocks.py`). The corpus screens (fused GPU scan) are unchanged.

## 0.4.0 — 2026-12-13

- Seed 1701 added to the default seed list (1,107 seeds). An index built from this release
  contains it; indexes built earlier do not, and no screen before this release searched it.

## 0.3.0 — 2026-12-11

- Seed 3141 added to the default seed list (1,106 seeds). An index built from this release
  contains it; indexes built earlier do not, and no screen before this release searched it.

## 0.2.0 — 2026-12-10

The first bump since the package was created on 2026-11-07; 0.1.0 was stamped on every
result in between, so it does not identify the code. For those results, the commit and
code hash (where recorded) do. Changes that alter results, from the commit history:

- Readers for R, SPSS, Stata, SAS, MATLAB, xlsb, Word tables and archives; arXiv source
  packages (TeX tables, plotted numbers, data files); Europe PMC tables, PMC supplementary
  sheets and PDF tables.
- Generators: Excel VBA `Rnd`/`Randomize` and the Analysis ToolPak, SPSS (from an SPSS
  export), Stata and SPSS default seeds, legacy MATLAB v5/v4 with `randi`/`randperm`.
- Matching: GPU fingerprint lookup and fused matcher, evidence-margin setting, a
  native-generator pass per file type, the post-match block rule for plot jitter.
- PDF table findings anchored to the matched cells and every matched column.
- Screening results carry `tool-stamp/1` in `provenance.tool`.
