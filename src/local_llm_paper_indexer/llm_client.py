from __future__ import annotations

import json

import requests
from pydantic import ValidationError

from local_llm_paper_indexer.schema import PdfMetadata


class OllamaError(RuntimeError):
    """Raised when Ollama returns an error or malformed response."""


def first_n_words(text: str, max_words: int | None) -> str:
    """
    Return the first N whitespace-separated words from text.

    If max_words is None or <= 0, return the original text.
    """
    if max_words is None or max_words <= 0:
        return text

    words = text.split()
    return " ".join(words[:max_words])


def infer_metadata_with_ollama(
    text: str,
    *,
    base_url: str = "http://localhost:11434",
    model: str = "llama3.1:latest",
    max_words: int = 1000,
    timeout: int = 120,
) -> PdfMetadata:
    """
    Infer structured PDF metadata using a local Ollama chat endpoint.

    The extracted PDF text is trimmed to max_words before being sent to the LLM.
    This keeps local inference faster and makes benchmark runs more reproducible.
    """
    schema = PdfMetadata.model_json_schema()
    trimmed_text = first_n_words(text, max_words)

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
{trimmed_text}
"""

    url = f"{base_url.rstrip('/')}/api/chat"

    try:
        response = requests.post(
            url,
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "format": schema,
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise OllamaError(
            f"Could not connect to Ollama at {url}. Is Ollama running?"
        ) from exc

    if response.status_code >= 400:
        raise OllamaError(
            f"Ollama returned HTTP {response.status_code} from {url}.\n"
            f"Response body:\n{response.text}\n\n"
            "Common fixes:\n"
            f"- Check Ollama is running: curl {base_url.rstrip('/')}/api/tags\n"
            f"- Check the model exists: ollama list\n"
            f"- Pull the model: ollama pull {model}"
        )

    try:
        payload = response.json()
    except json.JSONDecodeError as exc:
        raise OllamaError(f"Ollama returned non-JSON response:\n{response.text}") from exc

    try:
        content = payload["message"]["content"]
    except KeyError as exc:
        raise OllamaError(f"Ollama response did not contain message.content:\n{payload}") from exc

    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        raise OllamaError(f"LLM response was not valid JSON:\n{content}") from exc

    try:
        return PdfMetadata.model_validate(parsed)
    except ValidationError as exc:
        raise OllamaError(f"LLM response did not match PdfMetadata schema:\n{parsed}") from exc
