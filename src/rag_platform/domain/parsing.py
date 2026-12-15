"""Parsed documents and chunk drafts: the data that flows between parser and chunker."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class BlockKind(StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST = "list"
    TABLE = "table"


class Block(BaseModel):
    """One structural unit of a document.

    Offsets are character offsets into the normalized text. For a heading, `text` is the
    heading title and the offsets cover the whole source line.
    """

    model_config = ConfigDict(frozen=True)

    kind: BlockKind
    text: str = Field(min_length=1)
    heading_path: tuple[str, ...] = ()
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)


class ParsedDocument(BaseModel):
    model_config = ConfigDict(frozen=True)

    title: str | None = None
    blocks: tuple[Block, ...] = ()
    warnings: tuple[str, ...] = ()


class ChunkDraft(BaseModel):
    model_config = ConfigDict(frozen=True)

    ordinal: int = Field(ge=0)
    text: str = Field(min_length=1)
    token_count: int = Field(ge=1)
    heading_path: tuple[str, ...] = ()
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)
