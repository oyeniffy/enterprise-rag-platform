"""Object storage port."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from rag_platform.domain.documents import SHA256_PATTERN
from rag_platform.domain.identity import TENANT_ID_PATTERN


class BlobRef(BaseModel):
    """Content-addressed reference. The patterns also make path traversal impossible."""

    model_config = ConfigDict(frozen=True)

    tenant_id: str = Field(pattern=TENANT_ID_PATTERN)
    sha256: str = Field(pattern=SHA256_PATTERN)
    size: int = Field(ge=0)


class BlobStore(Protocol):
    async def put(self, tenant_id: str, data: bytes) -> BlobRef:
        """Immutable write keyed by content hash; writing the same bytes twice is a no-op."""
        ...

    async def get(self, ref: BlobRef) -> bytes:
        """Raises NotFoundError (including across tenants) or IntegrityError."""
        ...

    async def exists(self, ref: BlobRef) -> bool: ...

    async def delete(self, ref: BlobRef) -> None:
        """Idempotent."""
        ...
