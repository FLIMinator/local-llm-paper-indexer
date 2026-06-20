from __future__ import annotations

from pydantic import BaseModel, Field


class PdfMetadata(BaseModel):
    title: str = Field(min_length=1)
    abstract: str = Field(min_length=1)
    year: int | None = Field(default=None, ge=1800, le=2100)
    filename_slug: str = Field(min_length=1)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    review_needed: bool = True
