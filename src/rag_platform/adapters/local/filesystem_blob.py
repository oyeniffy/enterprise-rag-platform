"""Content-addressed blob store on the local filesystem."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import os
import tempfile
from pathlib import Path

from rag_platform.ports.blob_store import BlobRef
from rag_platform.ports.errors import IntegrityError, NotFoundError


class FilesystemBlobStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def _path(self, tenant_id: str, sha256: str) -> Path:
        # tenant_id and sha256 are validated by BlobRef's patterns, so no traversal is possible.
        return self._root / tenant_id / sha256[:2] / sha256

    async def put(self, tenant_id: str, data: bytes) -> BlobRef:
        digest = hashlib.sha256(data).hexdigest()
        ref = BlobRef(tenant_id=tenant_id, sha256=digest, size=len(data))
        await asyncio.to_thread(self._write, self._path(tenant_id, digest), data)
        return ref

    @staticmethod
    def _write(path: Path, data: bytes) -> None:
        if path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            Path(tmp_name).chmod(0o600)
            Path(tmp_name).replace(path)
        finally:
            with contextlib.suppress(FileNotFoundError):
                Path(tmp_name).unlink()

    async def get(self, ref: BlobRef) -> bytes:
        path = self._path(ref.tenant_id, ref.sha256)
        try:
            data = await asyncio.to_thread(path.read_bytes)
        except FileNotFoundError as exc:
            raise NotFoundError("blob not found") from exc
        if hashlib.sha256(data).hexdigest() != ref.sha256:
            raise IntegrityError("stored blob does not match its content hash")
        return data

    async def exists(self, ref: BlobRef) -> bool:
        return await asyncio.to_thread(self._path(ref.tenant_id, ref.sha256).is_file)

    async def delete(self, ref: BlobRef) -> None:
        path = self._path(ref.tenant_id, ref.sha256)
        await asyncio.to_thread(lambda: path.unlink(missing_ok=True))
