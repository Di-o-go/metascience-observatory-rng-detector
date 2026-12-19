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

## 0.7.0 — 2026-12-19

- Stata mt64 `runiformint(a,b)` is a screen family. `stata_mt64:uniform:int<m>` holds, for each
  output `runiformint()` keeps, `2^k u / n` (`stata.runiformint_stream_from_raw`), so a column of
  `runiformint(a, a+n-1)` is `a + floor(n x)`: a floor image the ordered matcher already handles, as it
  does `floor()` of `runiform()`. A range and its doubles keep the same outputs (1-3, 1-6, 1-12 are one
  stream), so five families cover the common ranges: m = 3, 5, 7, 11, 25 (dice 1-6, Likert 1-5 and 1-7,
  0-10, 1-10, 1-100, 0-99, 1-50, ...). A range of a power of two needed none: it is the uniform stream.
  The replay script writes the `runiformint(a, b)` call. Five more shards in an index built from this
  release; earlier indexes do not hold them. kiss32 `runiformint()` is still not reimplemented.
- A runiformint() stream rescales a subset of the same seed's runiform() draws, so an order-free match
  of runiform() values also fits it. Such a hit is dropped when the uniform stream of the same seed
  already explains overlapping values of the sequence (`screen._drop_runiformint_echoes`).
- Whole-number columns are found by the coarse correlation scan, which covers the shortlist seeds
  without `--deep` or `--gpu`; a `.dta` file's native pass covers every seed.

## 0.6.1 — 2026-12-14

- `rngdetect export-workbench` (and `summary`) no longer fail on a run made with
  `--margin-bits auto`: the run folder's `margin.json` was read as a per-file result. Results are
  unchanged.

## 0.6.0 — 2026-12-14

- Raster figures are off by default in `rngdetect screen` and `rngdetect extract`: image files
  (PNG, JPEG, TIFF, BMP, WebP, GIF) in a folder are not screened, and images embedded in PDFs
  are not read. `--raster` (or `screen_file(..., raster=True)`) turns both on. A result's
  `options.raster` records the choice, and the run log says how many image files were left out.
- Why: marker detection in images is tested on generated plots and one published JPEG known in
  advance (10.1057/s41599-025-04878-w, Fig. 2); no screen has found a paper through it. That
  case, and any earlier `pdf_image` or `raster` hit, now needs `--raster` to be reproduced.
- The corpus screens never read raster figures and are unchanged.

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
- Stata mt64 `runiformint(a,b)` reimplemented (`stata.mt64_runiformint`, `runiformint_from_raw`): `a` plus the
  top `ceil(log2(b-a+1))` bits of each 64-bit output, skipping outputs out of range. Equal to the Stata 19 export
  on all 15 series; `rngdetect stata-check` now reports it. Not yet a screen family; kiss32 not done.
- Stata mt64 `runiform()` corrected: Stata sets the lowest of the 53 bits (`((x >> 11) | 1) * 2^-53`), so
  half of our values were 2^-53 too low. Below every matching tolerance; indexes need no rebuild.
- Stata mt64 `rnormal()` is generated natively (`stata.mt64_rnormal`, `rnormal_from_raw` for a draw that
  starts anywhere in a session): Knuth's Algorithm M with 31 cells of width 1/8, worked out from the
  Stata 19 export; within 5e-14 of all 35 million exported draws. kiss32 `rnormal()` still needs the export.
- Stata `rnormal()` is indexed (`stata_mt64:normal`, `stata_kiss32:normal`, 1,104 seeds each, main and
  decoy index) from a Stata 19 export; `scripts/stata_export.do` replaces `stata_export_rnormal.do`,
  with `scripts/make_stata_package.py` and `rngdetect stata-check`. The reference index was rebuilt
  with the seed list it had before (1,105 seeds): the MATLAB export lacks seeds 3141 and 1701.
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
