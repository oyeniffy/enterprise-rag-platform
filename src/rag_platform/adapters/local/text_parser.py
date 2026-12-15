"""Local parser for plain text and Markdown. Structure-aware, deterministic, no dependencies."""

from __future__ import annotations

import re
import unicodedata

from rag_platform.domain.parsing import Block, BlockKind, ParsedDocument
from rag_platform.ports.errors import ParseError, UnsupportedMediaError
from rag_platform.ports.parser import ParserInfo

_SUPPORTED = frozenset({"text/plain", "text/markdown"})
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t#]*$")
_LIST_ITEM = re.compile(r"^[ \t]*([-*+]|\d{1,3}[.)])[ \t]+\S")
_TABLE_ROW = re.compile(r"^[ \t]*\|")
_FENCE = re.compile(r"^[ \t]*(```|~~~)")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SUSPICIOUS = re.compile(
    r"(ignore (all |any )?(previous|prior|above) instructions"
    r"|disregard (all |any )?(previous|prior|above)"
    r"|you are now |reveal (your |the )?system prompt)",
    re.IGNORECASE,
)


class TextParser:
    """Reads UTF-8 text. Headings, paragraphs, lists, tables and code fences become blocks."""

    def info(self) -> ParserInfo:
        return ParserInfo(name="local-text", version="1", fingerprint="parser:local-text:v1")

    def supports(self, mime_type: str) -> bool:
        return mime_type in _SUPPORTED

    def parse(self, data: bytes, mime_type: str) -> ParsedDocument:
        if not self.supports(mime_type):
            raise UnsupportedMediaError("unsupported media type")
        try:
            raw = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ParseError("document is not valid UTF-8 text") from None
        if "\x00" in raw:
            raise ParseError("document contains binary content")
        text = unicodedata.normalize("NFC", raw).replace("\r\n", "\n").replace("\r", "\n")
        text = _CONTROL.sub("", text)
        markdown = mime_type == "text/markdown"
        blocks, title = self._blocks(text, markdown)
        warnings = ("suspicious_instruction_text",) if _SUSPICIOUS.search(text) else ()
        return ParsedDocument(title=title, blocks=tuple(blocks), warnings=warnings)

    def _blocks(self, text: str, markdown: bool) -> tuple[list[Block], str | None]:
        lines: list[tuple[int, str]] = []
        position = 0
        for line in text.split("\n"):
            lines.append((position, line))
            position += len(line) + 1

        blocks: list[Block] = []
        path: list[tuple[int, str]] = []  # (heading level, title)
        title: str | None = None
        index = 0

        def current_path() -> tuple[str, ...]:
            return tuple(name for _, name in path)

        def emit(kind: BlockKind, first: int, last: int) -> None:
            start = lines[first][0]
            end = lines[last][0] + len(lines[last][1])
            body = text[start:end].rstrip()
            if body:
                blocks.append(
                    Block(
                        kind=kind,
                        text=body,
                        heading_path=current_path(),
                        start_offset=start,
                        end_offset=start + len(body),
                    )
                )

        while index < len(lines):
            line = lines[index][1]
            if not line.strip():
                index += 1
                continue
            if markdown and (match := _HEADING.match(line)):
                level, name = len(match.group(1)), match.group(2).strip()
                while path and path[-1][0] >= level:
                    path.pop()
                path.append((level, name))
                if title is None and level == 1:
                    title = name
                start = lines[index][0]
                blocks.append(
                    Block(
                        kind=BlockKind.HEADING,
                        text=name,
                        heading_path=current_path(),
                        start_offset=start,
                        end_offset=start + len(line.rstrip()),
                    )
                )
                index += 1
                continue
            first = index
            if markdown and _FENCE.match(line):
                fence = _FENCE.match(line)
                marker = fence.group(1) if fence else "```"
                index += 1
                while index < len(lines) and not lines[index][1].lstrip().startswith(marker):
                    index += 1
                index = min(index + 1, len(lines))
                emit(BlockKind.PARAGRAPH, first, index - 1)
            elif markdown and _TABLE_ROW.match(line):
                while index < len(lines) and _TABLE_ROW.match(lines[index][1]):
                    index += 1
                emit(BlockKind.TABLE, first, index - 1)
            elif markdown and _LIST_ITEM.match(line):
                index += 1
                while index < len(lines) and lines[index][1].strip():
                    if _HEADING.match(lines[index][1]) or _TABLE_ROW.match(lines[index][1]):
                        break
                    index += 1
                emit(BlockKind.LIST, first, index - 1)
            else:
                index += 1
                while index < len(lines) and lines[index][1].strip():
                    nxt = lines[index][1]
                    if markdown and (
                        _HEADING.match(nxt) or _FENCE.match(nxt) or _TABLE_ROW.match(nxt)
                    ):
                        break
                    index += 1
                emit(BlockKind.PARAGRAPH, first, index - 1)
        return blocks, title
