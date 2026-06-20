from __future__ import annotations

import json

import requests

from local_llm_paper_indexer.schema import PdfMetadata


def infer_metadata_with_ollama(
    text: str,
    *,
    base_url: str = "http://localhost:11434",
    model: str = "llama3.1:latest",
    max_chars: int = 12_000,
    timeout: int = 120,
) -> PdfMetadata:
    schema = PdfMetadata.model_json_schema()

    prompt = f"""
Extract bibliographic metadata from the beginning of this PDF.

Return JSON matching this schema:
{json.dumps(schema, indent=2)}

Rules:
- Do not invent details.
- Use the exact title if visible.
- Use the exact abstract if visible.
- If no abstract is visible, write a concise 2-4 sentence summary.
- filename_slug should be 4-10 words, lowercase, filename-safe, and should not include the year.
- Set confidence from 0 to 1.
- Set review_needed to true if title, abstract, or year is uncertain.
- Return JSON only.

PDF text:
{text[:max_chars]}
"""

    response = requests.post(
        f"{base_url.rstrip('/')}/api/chat",
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "format": schema,
            "stream": False,
            "options": {"temperature": 0},
        },
        timeout=timeout,
    )
    response.raise_for_status()

    payload = response.json()
    content = payload["message"]["content"]
    parsed = json.loads(content)

    return PdfMetadata.model_validate(parsed)
