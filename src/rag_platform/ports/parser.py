"""Document parser port."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from rag_platform.domain.parsing import ParsedDocument


class ParserInfo(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    fingerprint: str = Field(min_length=1)


class DocumentParser(Protocol):
    def info(self) -> ParserInfo: ...

    def supports(self, mime_type: str) -> bool: ...

    def parse(self, data: bytes, mime_type: str) -> ParsedDocument:
        """Parse bytes into structural blocks. CPU-bound, so callers run it in a thread.

        Contract: deterministic; raises ParseError for content it cannot read and
        UnsupportedMediaError for a type it does not handle; never returns executable
        content or hidden active content; records suspicious text as warnings.
        """
        ...
