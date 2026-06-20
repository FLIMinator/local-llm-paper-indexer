from __future__ import annotations

import re
from pathlib import Path


def clean_slug(text: str, max_len: int = 90) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text[:max_len].strip("-") or "untitled-document"


def make_pdf_filename(year: int | None, slug: str) -> str:
    year_text = str(year) if year else "unknown-year"
    return f"{year_text} - {clean_slug(slug)}.pdf"


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path

    for i in range(2, 10_000):
        candidate = path.with_name(f"{path.stem} ({i}){path.suffix}")
        if not candidate.exists():
            return candidate

    raise RuntimeError(f"Could not find unique path for {path}")
