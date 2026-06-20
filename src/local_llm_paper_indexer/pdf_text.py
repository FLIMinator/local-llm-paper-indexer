from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader


def extract_pdf_text(path: Path, max_pages: int = 4) -> str:
    reader = PdfReader(str(path))

    chunks: list[str] = []

    metadata = reader.metadata
    if metadata and metadata.title:
        chunks.append(f"PDF metadata title: {metadata.title}")

    for page_number, page in enumerate(reader.pages[:max_pages], start=1):
        text = page.extract_text() or ""
        text = text.strip()

        if text:
            chunks.append(f"\n--- PAGE {page_number} ---\n{text}")

    return "\n".join(chunks).strip()
