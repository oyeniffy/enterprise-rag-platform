"""Chunking rules from ADR-003."""

from __future__ import annotations

import random

import pytest

from rag_platform.adapters.local.text_parser import TextParser
from rag_platform.domain.parsing import ParsedDocument
from rag_platform.services.ingestion.chunker import ChunkerConfig, chunk_document
from rag_platform.services.ingestion.tokens import count_tokens

SMALL = ChunkerConfig(target_tokens=40, max_tokens=60, overlap_tokens=8)


def parse(text: str, mime: str = "text/markdown") -> ParsedDocument:
    return TextParser().parse(text.encode(), mime)


def sentences(count: int, prefix: str = "word") -> str:
    return " ".join(f"This is {prefix} sentence number {n} about azure." for n in range(count))


def test_an_empty_document_has_no_chunks() -> None:
    assert chunk_document(parse("   \n\n")) == []


def test_a_heading_stays_with_its_first_paragraph() -> None:
    chunks = chunk_document(parse("# Setup\n\nInstall the tool first."))
    assert len(chunks) == 1
    assert chunks[0].text.startswith("Setup")
    assert "Install the tool first." in chunks[0].text


def test_consecutive_headings_attach_to_the_next_content() -> None:
    chunks = chunk_document(parse("# A\n\n## B\n\nBody text."))
    assert len(chunks) == 1
    assert chunks[0].text.splitlines()[0] == "A"
    assert "B" in chunks[0].text and "Body text." in chunks[0].text


def test_a_trailing_heading_is_not_lost() -> None:
    chunks = chunk_document(parse("Intro text.\n\n# The end"))
    assert any("The end" in chunk.text for chunk in chunks)


def test_a_table_that_fits_is_one_whole_chunk() -> None:
    table = "| name | value |\n|---|---|\n| a | 1 |\n| b | 2 |"
    chunks = chunk_document(parse(f"Before.\n\n{table}\n\nAfter."), SMALL)
    holder = [chunk for chunk in chunks if "| a | 1 |" in chunk.text]
    assert len(holder) == 1
    assert table in holder[0].text


def test_a_large_table_is_split_by_row_with_the_header_repeated() -> None:
    rows = "\n".join(f"| row{n} | value number {n} |" for n in range(60))
    table = f"| name | value |\n|---|---|\n{rows}"
    chunks = chunk_document(parse(table), SMALL)
    assert len(chunks) > 1
    for chunk in chunks:
        assert chunk.text.startswith("| name | value |\n|---|---|")
        assert chunk.token_count <= SMALL.max_tokens
    seen = "\n".join(chunk.text for chunk in chunks)
    assert all(f"| row{n} |" in seen for n in range(60))


def test_a_list_that_fits_stays_together() -> None:
    chunks = chunk_document(parse("- one\n- two\n- three"), SMALL)
    assert len(chunks) == 1
    assert chunks[0].text == "- one\n- two\n- three"


def test_a_large_list_is_split_between_items() -> None:
    items = "\n".join(f"- item number {n} with some words" for n in range(40))
    chunks = chunk_document(parse(items), SMALL)
    assert len(chunks) > 1
    assert all(chunk.token_count <= SMALL.max_tokens for chunk in chunks)
    for chunk in chunks:
        assert all(line.startswith("- ") for line in chunk.text.splitlines() if line.strip())


def test_a_long_paragraph_splits_on_sentences_within_the_limit() -> None:
    chunks = chunk_document(parse(sentences(40), "text/plain"), SMALL)
    assert len(chunks) > 1
    assert all(chunk.token_count <= SMALL.max_tokens for chunk in chunks)


def test_a_single_endless_sentence_is_split_by_words() -> None:
    chunks = chunk_document(parse(" ".join(["alpha"] * 500), "text/plain"), SMALL)
    assert len(chunks) > 1
    assert all(chunk.token_count <= SMALL.max_tokens for chunk in chunks)


def test_consecutive_text_chunks_overlap() -> None:
    chunks = chunk_document(parse(sentences(40), "text/plain"), SMALL)
    first_tail = chunks[0].text.split()[-3:]
    assert " ".join(first_tail) in chunks[1].text


def test_chunks_are_ordered_and_consistent() -> None:
    chunks = chunk_document(
        parse(f"# T\n\n{sentences(60)}\n\n## U\n\n{sentences(30, 'extra')}"), SMALL
    )
    assert [chunk.ordinal for chunk in chunks] == list(range(len(chunks)))
    for chunk in chunks:
        assert chunk.token_count == count_tokens(chunk.text)
        assert chunk.start_offset <= chunk.end_offset
        assert chunk.text.strip() == chunk.text


def test_chunking_is_deterministic() -> None:
    doc = parse(f"# T\n\n{sentences(80)}\n\n- a\n- b\n\n| x |\n|---|\n| 1 |")
    assert chunk_document(doc, SMALL) == chunk_document(doc, SMALL)


def test_default_limits_hold_for_a_large_document() -> None:
    chunks = chunk_document(parse(sentences(3000), "text/plain"))
    assert len(chunks) > 3
    assert max(chunk.token_count for chunk in chunks) <= 900


@pytest.mark.parametrize("seed", range(12))
def test_the_hard_maximum_never_breaks_on_mixed_content(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311 - deterministic test data
    parts: list[str] = []
    for index in range(rng.randint(5, 25)):
        kind = rng.choice(["h", "p", "l", "t", "big"])
        if kind == "h":
            parts.append(f"{'#' * rng.randint(1, 3)} Heading {index}")
        elif kind == "p":
            parts.append(sentences(rng.randint(1, 15), f"p{index}"))
        elif kind == "l":
            parts.append(
                "\n".join(
                    f"- item {n} {'word ' * rng.randint(1, 12)}" for n in range(rng.randint(1, 30))
                )
            )
        elif kind == "t":
            body = "\n".join(
                f"| r{n} | {'cell ' * rng.randint(1, 8)} |" for n in range(rng.randint(1, 40))
            )
            parts.append(f"| a | b |\n|---|---|\n{body}")
        else:
            parts.append(" ".join(["token"] * rng.randint(100, 400)))
    chunks = chunk_document(parse("\n\n".join(parts)), SMALL)
    assert chunks
    assert all(chunk.token_count <= SMALL.max_tokens for chunk in chunks)


def test_config_is_validated() -> None:
    with pytest.raises(ValueError, match="overlap"):
        ChunkerConfig(target_tokens=100, max_tokens=90, overlap_tokens=10)
    with pytest.raises(ValueError, match="overlap"):
        ChunkerConfig(target_tokens=100, max_tokens=120, overlap_tokens=100)


def test_the_fingerprint_changes_with_every_setting() -> None:
    base = ChunkerConfig()
    variants = {
        base.fingerprint(),
        ChunkerConfig(target_tokens=600).fingerprint(),
        ChunkerConfig(max_tokens=950).fingerprint(),
        ChunkerConfig(overlap_tokens=60).fingerprint(),
    }
    assert len(variants) == 4
