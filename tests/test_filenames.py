from pathlib import Path

from local_llm_paper_indexer.filenames import clean_slug, make_pdf_filename, unique_path


def test_clean_slug_removes_bad_characters():
    assert clean_slug("Deep Learning: Organoids / Imaging?") == "deep-learning-organoids-imaging"


def test_make_pdf_filename_with_year():
    assert make_pdf_filename(2024, "Deep Learning Organoids") == "2024 - deep-learning-organoids.pdf"


def test_make_pdf_filename_without_year():
    assert make_pdf_filename(None, "Deep Learning Organoids") == (
        "unknown-year - deep-learning-organoids.pdf"
    )


def test_unique_path_returns_original_if_free(tmp_path: Path):
    path = tmp_path / "paper.pdf"
    assert unique_path(path) == path


def test_unique_path_adds_number_if_exists(tmp_path: Path):
    path = tmp_path / "paper.pdf"
    path.write_text("dummy")
    assert unique_path(path).name == "paper (2).pdf"
