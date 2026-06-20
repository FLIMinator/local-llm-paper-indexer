from __future__ import annotations

from local_llm_paper_indexer.llm_client import first_n_words


def test_first_n_words_limits_text():
    text = "one two three four five"
    assert first_n_words(text, 3) == "one two three"


def test_first_n_words_keeps_short_text():
    text = "one two"
    assert first_n_words(text, 1000) == "one two"


def test_first_n_words_zero_returns_original_text():
    text = "one two three"
    assert first_n_words(text, 0) == text


def test_first_n_words_none_returns_original_text():
    text = "one two three"
    assert first_n_words(text, None) == text


def test_first_n_words_normalizes_whitespace_when_trimming():
    text = "one\n\ntwo\tthree   four"
    assert first_n_words(text, 3) == "one two three"
