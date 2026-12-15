"""A fully wired ingestion stack on local adapters, with a controllable clock and failures."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from rag_platform.adapters.local.filesystem_blob import FilesystemBlobStore
from rag_platform.adapters.local.hash_embedder import HashEmbedder
from rag_platform.adapters.local.memory_index import InMemoryVectorIndex
from rag_platform.adapters.local.memory_metadata import InMemoryMetadataStore
from rag_platform.adapters.local.memory_queue import InMemoryJobQueue
from rag_platform.adapters.local.text_parser import TextParser
from rag_platform.domain.identity import Principal
from rag_platform.domain.retrieval import IndexedChunk
from rag_platform.ports.embedder import Embedder, EmbedderInfo
from rag_platform.ports.errors import TransientError
from rag_platform.ports.parser import DocumentParser
from rag_platform.services.ingestion.chunker import ChunkerConfig
from rag_platform.services.ingestion.service import IngestionService
from rag_platform.services.ingestion.validation import IngestionLimits
from rag_platform.services.ingestion.worker import IngestionWorker
from rag_platform.services.retrieval import RetrievalService
from tests.contracts.conftest import FakeClock

DIMENSION = 64
TENANT = "tenant-a"
OWNER = Principal(
    subject="owner",
    tenant_id=TENANT,
    group_ids=frozenset({"staff"}),
    roles=frozenset({"knowledge_owner"}),
)
READER = Principal(subject="reader", tenant_id=TENANT, group_ids=frozenset({"staff"}))
OUTSIDER = Principal(subject="outsider", tenant_id=TENANT, group_ids=frozenset({"other"}))
OTHER_TENANT_OWNER = Principal(
    subject="owner",
    tenant_id="tenant-b",
    group_ids=frozenset({"staff"}),
    roles=frozenset({"knowledge_owner"}),
)

DOC = (
    b"# Guide\n\nAzure Kubernetes Service runs the platform.\n\n"
    b"## Security\n\nWorkload identity removes stored secrets.\n"
)


class FlakyEmbedder:
    """Wraps the real local embedder and raises queued errors before succeeding."""

    def __init__(self, failures: Sequence[Exception] = (), always: Exception | None = None) -> None:
        self._inner = HashEmbedder(DIMENSION)
        self._failures = list(failures)
        self._always = always
        self.batch_sizes: list[int] = []

    def info(self) -> EmbedderInfo:
        return self._inner.info()

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.batch_sizes.append(len(texts))
        if self._always is not None:
            raise self._always
        if self._failures:
            raise self._failures.pop(0)
        return await self._inner.embed(texts)


class FlakyIndex(InMemoryVectorIndex):
    """Writes succeed, but the acknowledgement 'is lost' (an error is raised afterwards)."""

    def __init__(self, *, dimension: int, fingerprint: str) -> None:
        super().__init__(dimension=dimension, fingerprint=fingerprint)
        self.fail_upserts = 0

    async def upsert(self, chunks: Sequence[IndexedChunk]) -> None:
        await super().upsert(chunks)
        if self.fail_upserts > 0:
            self.fail_upserts -= 1
            raise TransientError("simulated index outage")


@dataclass
class Harness:
    clock: FakeClock
    blobs: FilesystemBlobStore
    metadata: InMemoryMetadataStore
    index: InMemoryVectorIndex
    queue: InMemoryJobQueue
    service: IngestionService
    worker: IngestionWorker
    retrieval: RetrievalService


def build_harness(
    tmp_path: Path,
    *,
    embedder: Embedder | None = None,
    index: InMemoryVectorIndex | None = None,
    parsers: Sequence[DocumentParser] | None = None,
    max_attempts: int = 8,
    chunker: ChunkerConfig | None = None,
    parse_timeout_s: float = 60.0,
    embed_batch_size: int = 64,
    limits: IngestionLimits | None = None,
    rng: Callable[[], float] = lambda: 1.0,
) -> Harness:
    clock = FakeClock()
    embedder = embedder or HashEmbedder(DIMENSION)
    info = embedder.info()
    index = index or InMemoryVectorIndex(dimension=info.dimension, fingerprint=info.fingerprint)
    blobs = FilesystemBlobStore(tmp_path / "blobs")
    metadata = InMemoryMetadataStore()
    queue = InMemoryJobQueue(max_attempts=max_attempts, clock=clock)
    parsers = parsers or [TextParser()]
    chunker = chunker or ChunkerConfig()
    service = IngestionService(
        blobs=blobs,
        metadata=metadata,
        queue=queue,
        parsers=parsers,
        embedder=embedder,
        chunker=chunker,
        limits=limits or IngestionLimits(),
    )
    worker = IngestionWorker(
        queue=queue,
        blobs=blobs,
        metadata=metadata,
        index=index,
        embedder=embedder,
        parsers=parsers,
        chunker=chunker,
        max_attempts=max_attempts,
        parse_timeout_s=parse_timeout_s,
        embed_batch_size=embed_batch_size,
        rng=rng,
    )
    retrieval = RetrievalService(embedder=embedder, index=index, metadata=metadata)
    return Harness(clock, blobs, metadata, index, queue, service, worker, retrieval)


async def drain(harness: Harness) -> int:
    """Run the worker until no job is ready right now; returns how many jobs it handled."""
    handled = 0
    while await harness.worker.run_once():
        handled += 1
        assert handled < 100, "worker did not settle"
    return handled


async def submit(
    harness: Harness,
    data: bytes = DOC,
    *,
    principal: Principal = OWNER,
    key: str = "guide.md",
    acl: list[str] | None = None,
    mime: str = "text/markdown",
):  # type: ignore[no-untyped-def]
    return await harness.service.submit(
        principal,
        source_id="wiki",
        external_key=key,
        mime_type=mime,
        data=data,
        acl=["g:staff"] if acl is None else acl,
    )


class LossyIndex(InMemoryVectorIndex):
    """Silently drops the last chunk of every write, as a misbehaving index might."""

    async def upsert(self, chunks: Sequence[IndexedChunk]) -> None:
        await super().upsert(list(chunks)[:-1] if len(chunks) > 1 else chunks)


class HookedEmbedder(FlakyEmbedder):
    """Runs a callback while embedding, to simulate something happening mid-ingestion."""

    def __init__(self) -> None:
        super().__init__()
        self.hook: Callable[[], object] | None = None

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if self.hook is not None:
            hook, self.hook = self.hook, None
            result = hook()
            if hasattr(result, "__await__"):
                await result  # type: ignore[misc]
        return await super().embed(texts)
