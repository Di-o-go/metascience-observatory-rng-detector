"""Raster figures (image files, images embedded in PDFs) are read only on request.

Marker detection in images is tested on generated plots and one published figure known in
advance; no screen has found a paper through it. `rngdetect screen` leaves it off unless
`--raster` is given (2026-12-14).
"""

import numpy as np
import pytest

from rngdetect import cli, screen
from rngdetect.sources import pdf_vector, registry


@pytest.fixture(scope="module")
def figure_files(tmp_path_factory):
    """One scatter of 30 seeded points, as a PNG and as a PDF."""
    import matplotlib
    matplotlib.use("agg")
    import matplotlib.pyplot as plt
    d = tmp_path_factory.mktemp("raster_default")
    np.random.seed(42)
    fig, ax = plt.subplots(figsize=(4, 3))
    ax.scatter(np.random.normal(0, 1, 30), np.random.normal(0, 1, 30), s=12)
    files = {"png_sparse": str(d / "fig.png"), "pdf": str(d / "fig.pdf")}
    fig.savefig(files["png_sparse"], dpi=300)
    fig.savefig(files["pdf"])
    plt.close(fig)
    return files, None


def test_image_file_gives_no_sequences_unless_raster_is_on(figure_files):
    files, _ = figure_files
    assert registry.RASTER is False
    assert registry.extract(files["png_sparse"]) == []
    registry.set_raster(True)
    assert registry.extract(files["png_sparse"])


def test_pdf_images_are_read_only_with_raster(figure_files, monkeypatch):
    files, _ = figure_files
    seen = []
    monkeypatch.setattr(pdf_vector, "extract", lambda p, include_images=True, **k: seen.append(include_images) or [])
    registry.extract(files["pdf"])
    registry.set_raster(True)
    registry.extract(files["pdf"])
    assert seen == [False, True]


def test_collect_paths_leaves_out_images_of_a_folder(tmp_path):
    paper = tmp_path / "paper"
    (paper / "panels").mkdir(parents=True)
    for name in ("a.pdf", "data.csv", "fig.PNG", "panels/xref1.png", "panels/xref2.jpg"):
        (paper / name).write_bytes(b"x")
    skipped = []
    kept = screen.collect_paths([str(paper)], raster=False, skipped=skipped)
    assert sorted(p[len(str(paper)) + 1:] for p in kept) == ["a.pdf", "data.csv"]
    assert sorted(p[len(str(paper)) + 1:] for p in skipped) == ["fig.PNG", "panels/xref1.png", "panels/xref2.jpg"]
    assert len(screen.collect_paths([str(paper)])) == 5                    # raster=True keeps every file
    assert screen.collect_paths([str(paper / "fig.PNG")], raster=False) == [str(paper / "fig.PNG")]   # named by hand


def test_screen_file_records_the_raster_option(figure_files, small_index_dir):
    files, _ = figure_files
    screen._INDEX = None
    res = screen.screen_file(files["png_sparse"], small_index_dir, matchers=("ordered",))
    assert res["error"] is None and res["n_sequences"] == 0 and res["options"]["raster"] is False
    res = screen.screen_file(files["png_sparse"], small_index_dir, matchers=("ordered",), raster=True)
    assert res["error"] is None and res["n_sequences"] > 0 and res["options"]["raster"] is True


def test_screen_paths_says_how_many_images_it_left_out(figure_files, small_index_dir, tmp_path):
    files, _ = figure_files
    folder = tmp_path / "paper"
    folder.mkdir()
    (folder / "fig.png").write_bytes(open(files["png_sparse"], "rb").read())
    (folder / "t.csv").write_text("x\n" + "\n".join(str(i * 7 % 11) for i in range(30)))
    lines = []
    screen._INDEX = None
    screen.screen_paths([str(folder)], tmp_path / "out", jobs=1, index_dir=small_index_dir, nice=0,
                        matchers=("ordered",), log=lines.append)
    assert any("1 image files not screened" in ln and "--raster" in ln for ln in lines)
    assert [p.name for p in (tmp_path / "out").glob("*.json")][0].startswith("t.csv")
    assert len(list((tmp_path / "out").glob("*.json"))) == 1


def test_cli_passes_the_raster_flag(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(screen, "screen_paths", lambda inputs, out, **kw: seen.append(kw["raster"]))
    cli.main(["screen", str(tmp_path), "--out", str(tmp_path / "o")])
    cli.main(["screen", str(tmp_path), "--out", str(tmp_path / "o"), "--raster"])
    assert seen == [False, True]
