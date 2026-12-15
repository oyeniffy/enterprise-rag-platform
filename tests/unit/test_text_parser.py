"""Behaviour specific to the local text parser."""

from __future__ import annotations

from rag_platform.adapters.local.text_parser import TextParser
from rag_platform.domain.parsing import BlockKind


def parse(text: str | bytes, mime: str = "text/markdown"):  # type: ignore[no-untyped-def]
    data = text if isinstance(text, bytes) else text.encode()
    return TextParser().parse(data, mime)


def test_hash_signs_in_plain_text_are_not_headings() -> None:
    doc = parse("# not a heading\n\nbody", "text/plain")
    assert all(block.kind is BlockKind.PARAGRAPH for block in doc.blocks)
    assert doc.title is None


def test_a_code_fence_is_kept_as_one_block() -> None:
    doc = parse("Intro\n\n```python\nprint('# not a heading')\n\nx = 1\n```\n\nAfter")
    fences = [block for block in doc.blocks if block.text.startswith("```")]
    assert len(fences) == 1
    assert "x = 1" in fences[0].text and fences[0].text.endswith("```")


def test_an_unclosed_fence_runs_to_the_end_without_crashing() -> None:
    doc = parse("```\nnever closed\nstill code")
    assert len(doc.blocks) == 1


def test_a_byte_order_mark_and_windows_newlines_are_normalised() -> None:
    doc = parse(b"\xef\xbb\xbf# Title\r\n\r\nLine one\r\nLine two\r\n")
    assert doc.title == "Title"
    assert "\r" not in "".join(block.text for block in doc.blocks)


def test_control_characters_are_removed() -> None:
    doc = parse("clean\x07 text\x1b here", "text/plain")
    assert doc.blocks[0].text == "clean text here"


def test_a_list_keeps_its_continuation_lines() -> None:
    doc = parse("- first item\n  continues here\n- second item")
    assert len(doc.blocks) == 1 and doc.blocks[0].kind is BlockKind.LIST
    assert "continues here" in doc.blocks[0].text


def test_a_heading_closes_the_previous_block() -> None:
    doc = parse("paragraph text\n# New heading\nmore text")
    assert [block.kind for block in doc.blocks] == [
        BlockKind.PARAGRAPH,
        BlockKind.HEADING,
        BlockKind.PARAGRAPH,
    ]


def test_heading_levels_reset_the_path() -> None:
    doc = parse("# A\n## B\n### C\n## D\ntext")
    assert doc.blocks[-1].heading_path == ("A", "D")


def test_clean_documents_have_no_warnings() -> None:
    assert parse("Just an ordinary note about quarterly planning.").warnings == ()
