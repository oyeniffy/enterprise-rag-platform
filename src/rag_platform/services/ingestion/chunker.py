"""Deterministic, structure-aware chunking (ADR-003).

Defaults: target 700 tokens, hard maximum 900, overlap 80. A heading stays with its opening
paragraph. A table is one chunk when it fits; otherwise it is split by row with its header
repeated. Lists are kept together when they fit. No model is called, so results are
reproducible and the settings are part of the ingestion fingerprint.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from rag_platform.domain.parsing import Block, BlockKind, ChunkDraft, ParsedDocument
from rag_platform.services.ingestion.tokens import APPROX_TOKENIZER_VERSION, count_tokens

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_LIST_START = re.compile(r"^[ \t]*([-*+]|\d{1,3}[.)])[ \t]+\S")
_TABLE_SEPARATOR = re.compile(r"^[ \t]*\|?[ \t]*:?-{2,}")


@dataclass(frozen=True)
class ChunkerConfig:
    target_tokens: int = 700
    max_tokens: int = 900
    overlap_tokens: int = 80

    def __post_init__(self) -> None:
        if not 0 < self.overlap_tokens < self.target_tokens <= self.max_tokens:
            raise ValueError("need 0 < overlap < target <= max")

    def fingerprint(self) -> str:
        return (
            f"chunker:v1:t{self.target_tokens}:m{self.max_tokens}:o{self.overlap_tokens}"
            f":tok={APPROX_TOKENIZER_VERSION}"
        )


@dataclass
class _Unit:
    text: str
    start: int
    end: int
    heading_path: tuple[str, ...]
    standalone: bool = False
    tokens: int = field(init=False)

    def __post_init__(self) -> None:
        self.tokens = count_tokens(self.text)


def _split_words(text: str, limit: int) -> list[str]:
    pieces: list[str] = []
    current: list[str] = []
    for word in text.split():
        candidate = " ".join([*current, word])
        if current and count_tokens(candidate) > limit:
            pieces.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        pieces.append(" ".join(current))
    return pieces


def _split_text(text: str, target: int, limit: int) -> list[str]:
    """Split on sentence boundaries into pieces near `target`, never above `limit`."""
    pieces: list[str] = []
    current = ""
    for sentence in _SENTENCE_END.split(text.strip()):
        if count_tokens(sentence) > limit:
            if current:
                pieces.append(current)
                current = ""
            pieces.extend(_split_words(sentence, limit))
            continue
        candidate = f"{current} {sentence}".strip()
        if current and count_tokens(candidate) > target:
            pieces.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces


def _list_items(text: str) -> list[str]:
    items: list[list[str]] = []
    for line in text.split("\n"):
        if _LIST_START.match(line) or not items:
            items.append([line])
        else:
            items[-1].append(line)
    return ["\n".join(item) for item in items]


def _pack_lines(lines: list[str], target: int, limit: int, header: list[str]) -> list[str]:
    pieces: list[str] = []
    current = list(header)
    body = 0
    for line in lines:
        candidate = "\n".join([*current, line])
        if body and count_tokens(candidate) > target:
            pieces.append("\n".join(current))
            current = [*header, line]
            body = 1
        else:
            current.append(line)
            body += 1
    if body:
        pieces.append("\n".join(current))
    # a single row can still be too large; fall back to words for those pieces only
    result: list[str] = []
    for piece in pieces:
        result.extend([piece] if count_tokens(piece) <= limit else _split_words(piece, limit))
    return result


def _units_for(
    block: Block, prefix: str, prefix_start: int, prefix_end: int, config: ChunkerConfig
) -> list[_Unit]:
    """Turn one content block (plus any headings waiting to be attached) into sized units."""
    path = block.heading_path
    lead = f"{prefix}\n\n" if prefix else ""
    full = f"{lead}{block.text}"
    start = prefix_start if prefix else block.start_offset
    standalone = False
    if block.kind is BlockKind.TABLE:
        standalone = True
        if count_tokens(full) <= config.max_tokens:
            return [_Unit(full, start, block.end_offset, path, standalone=True)]
        lines = block.text.split("\n")
        header = lines[:2] if len(lines) > 1 and _TABLE_SEPARATOR.match(lines[1]) else lines[:1]
        pieces = _pack_lines(lines[len(header) :], config.target_tokens, config.max_tokens, header)
    elif count_tokens(full) <= config.max_tokens:
        return [_Unit(full, start, block.end_offset, path)]
    elif block.kind is BlockKind.LIST:
        standalone = True  # split lists keep clean item boundaries, so no overlap prefix
        pieces = _pack_lines(_list_items(block.text), config.target_tokens, config.max_tokens, [])
    else:
        pieces = _split_text(block.text, config.target_tokens, config.max_tokens)
    units = [
        _Unit(piece, block.start_offset, block.end_offset, path, standalone) for piece in pieces
    ]
    if prefix and units:
        merged = f"{lead}{units[0].text}"
        if count_tokens(merged) <= config.max_tokens:
            units[0] = _Unit(merged, prefix_start, block.end_offset, path, standalone)
        else:  # the hard maximum wins over keeping the heading attached
            units.insert(0, _Unit(prefix, prefix_start, prefix_end, path))
    return units


def _build_units(document: ParsedDocument, config: ChunkerConfig) -> list[_Unit]:
    units: list[_Unit] = []
    pending: list[Block] = []
    for block in document.blocks:
        if block.kind is BlockKind.HEADING:
            pending.append(block)
            continue
        prefix = "\n\n".join(heading.text for heading in pending)
        prefix_start = pending[0].start_offset if pending else block.start_offset
        prefix_end = pending[-1].end_offset if pending else block.start_offset
        units.extend(_units_for(block, prefix, prefix_start, prefix_end, config))
        pending = []
    if pending:
        text = "\n\n".join(heading.text for heading in pending)
        units.append(
            _Unit(text, pending[0].start_offset, pending[-1].end_offset, pending[-1].heading_path)
        )
    return units


def _tail(text: str, overlap_tokens: int) -> str:
    words = text.split()
    taken: list[str] = []
    for word in reversed(words):
        if count_tokens(" ".join([word, *taken])) > overlap_tokens:
            break
        taken.insert(0, word)
    return " ".join(taken)


def _fit_prefix(tail: str, body: str, limit: int) -> str:
    words = tail.split()
    while words and count_tokens(" ".join(words)) + count_tokens(body) + 1 > limit:
        words.pop(0)
    return " ".join(words)


def chunk_document(
    document: ParsedDocument, config: ChunkerConfig | None = None
) -> list[ChunkDraft]:
    config = config or ChunkerConfig()
    drafts: list[ChunkDraft] = []
    current: list[_Unit] = []
    current_tokens = 0
    previous_tail = ""

    def emit(units: list[_Unit], text: str) -> None:
        drafts.append(
            ChunkDraft(
                ordinal=len(drafts),
                text=text,
                token_count=count_tokens(text),
                heading_path=units[0].heading_path,
                start_offset=units[0].start,
                end_offset=units[-1].end,
            )
        )

    def flush() -> None:
        nonlocal current, current_tokens, previous_tail
        if not current:
            return
        body = "\n\n".join(unit.text for unit in current)
        prefix = _fit_prefix(previous_tail, body, config.max_tokens) if previous_tail else ""
        emit(current, f"{prefix}\n\n{body}" if prefix else body)
        previous_tail = _tail(body, config.overlap_tokens)
        current, current_tokens = [], 0

    for unit in _build_units(document, config):
        if unit.standalone:
            flush()
            previous_tail = ""
            emit([unit], unit.text)
            continue
        if current and current_tokens + unit.tokens > config.target_tokens:
            flush()
        current.append(unit)
        current_tokens += unit.tokens
    flush()
    return drafts
