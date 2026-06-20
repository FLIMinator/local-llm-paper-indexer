from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from local_llm_paper_indexer.schema import PdfMetadata


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)

    return digest.hexdigest()


def init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as con:
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS pdf_metadata (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sha256 TEXT UNIQUE NOT NULL,
                original_filename TEXT NOT NULL,
                original_path TEXT NOT NULL,
                new_filename TEXT,
                new_path TEXT,
                title TEXT NOT NULL,
                abstract TEXT NOT NULL,
                year INTEGER,
                filename_slug TEXT NOT NULL,
                confidence REAL NOT NULL,
                review_needed INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def is_known_pdf(db_path: Path, sha256: str) -> bool:
    with sqlite3.connect(db_path) as con:
        row = con.execute(
            "SELECT id FROM pdf_metadata WHERE sha256 = ?",
            (sha256,),
        ).fetchone()

    return row is not None


def insert_pdf_metadata(
    db_path: Path,
    *,
    sha256: str,
    original_path: Path,
    new_path: Path | None,
    metadata: PdfMetadata,
) -> None:
    with sqlite3.connect(db_path) as con:
        con.execute(
            """
            INSERT OR REPLACE INTO pdf_metadata (
                sha256,
                original_filename,
                original_path,
                new_filename,
                new_path,
                title,
                abstract,
                year,
                filename_slug,
                confidence,
                review_needed
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sha256,
                original_path.name,
                str(original_path),
                new_path.name if new_path else None,
                str(new_path) if new_path else None,
                metadata.title,
                metadata.abstract,
                metadata.year,
                metadata.filename_slug,
                metadata.confidence,
                int(metadata.review_needed),
            ),
        )
