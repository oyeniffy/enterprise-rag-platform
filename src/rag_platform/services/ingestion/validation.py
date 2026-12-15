"""Upload validation: size, declared type versus actual bytes, and executable content."""

from __future__ import annotations

from dataclasses import dataclass

from rag_platform.ports.errors import (
    InvalidRequestError,
    PayloadTooLargeError,
    UnsupportedMediaError,
)

SUPPORTED_MIME_TYPES = frozenset({"text/plain", "text/markdown"})
_EXECUTABLE_MAGIC = (
    b"MZ",  # Windows executables
    b"\x7fELF",  # Linux executables
    b"\xfe\xed\xfa",  # Mach-O
    b"\xcf\xfa\xed\xfe",  # Mach-O 64-bit
    b"\xca\xfe\xba\xbe",  # Mach-O universal or Java class
    b"#!",  # scripts
)


@dataclass(frozen=True)
class IngestionLimits:
    max_document_bytes: int = 10_000_000  # the design allows up to 100 MB in production


def validate_upload(data: bytes, mime_type: str, limits: IngestionLimits) -> None:
    """Raise a typed error for anything the platform must not ingest. Never echoes content."""
    if not data:
        raise InvalidRequestError("the document is empty")
    if len(data) > limits.max_document_bytes:
        raise PayloadTooLargeError("the document exceeds the size limit")
    if mime_type not in SUPPORTED_MIME_TYPES:
        raise UnsupportedMediaError("unsupported media type")
    if data.startswith(_EXECUTABLE_MAGIC):
        raise UnsupportedMediaError("executable content is not accepted")
    if b"\x00" in data:
        raise UnsupportedMediaError("the content is not text")
    try:
        data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise UnsupportedMediaError("the content is not valid UTF-8 text") from None
