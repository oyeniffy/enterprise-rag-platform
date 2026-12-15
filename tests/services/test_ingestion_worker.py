"""The worker: publishing, retries, failures, replays and deletion."""

from __future__ import annotations

import time
from pathlib import Path

from rag_platform.adapters.local.hash_embedder import HashEmbedder
from rag_platform.adapters.local.memory_index import InMemoryVectorIndex
from rag_platform.adapters.local.text_parser import TextParser
from rag_platform.domain.documents import VersionState
from rag_platform.domain.parsing import ParsedDocument
from rag_platform.ports.blob_store import BlobRef
from rag_platform.ports.errors import PermanentError, TransientError
from rag_platform.ports.parser import ParserInfo
from rag_platform.services.ingestion.chunker import ChunkerConfig
from tests.services.harness import (
    DIMENSION,
    DOC,
    OWNER,
    READER,
    FlakyEmbedder,
    FlakyIndex,
    HookedEmbedder,
    LossyIndex,
    build_harness,
    drain,
    submit,
)

TENANT = "tenant-a"


async def state_of(h, version_id: str) -> VersionState:  # type: ignore[no-untyped-def]
    return (await h.metadata.get_version(TENANT, version_id)).state


async def test_a_document_goes_from_submitted_to_searchable(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    result = await submit(h)
    assert await drain(h) == 1
    assert await state_of(h, result.version_id) is VersionState.PUBLISHED
    document = await h.metadata.get_document(TENANT, result.document_id)
    assert document.active_version_id == result.version_id
    found = await h.retrieval.retrieve(READER, "workload identity stored secrets")
    assert found and any("Workload identity" in item.text for item in found)


async def test_an_update_replaces_the_old_version_everywhere(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    old = await submit(h, b"# Notes\n\nThe OLDMARKER policy applies to everyone.\n")
    await drain(h)
    new = await submit(h, b"# Notes\n\nThe NEWMARKER policy applies to everyone.\n")
    await drain(h)
    assert await state_of(h, old.version_id) is VersionState.SUPERSEDED
    assert await state_of(h, new.version_id) is VersionState.PUBLISHED
    assert await h.index.count_version(TENANT, old.version_id) == 0
    texts = " ".join(item.text for item in await h.retrieval.retrieve(READER, "policy applies"))
    assert "NEWMARKER" in texts and "OLDMARKER" not in texts


async def test_a_changed_acl_takes_effect_with_the_new_version(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    await submit(h, acl=["u:owner"])
    await drain(h)
    assert await h.retrieval.retrieve(READER, "workload identity") == []
    await submit(h, acl=["g:staff"])
    await drain(h)
    assert await h.retrieval.retrieve(READER, "workload identity")


async def test_a_transient_failure_is_retried_with_backoff_and_retry_after(
    tmp_path: Path,
) -> None:
    embedder = FlakyEmbedder(
        failures=[TransientError("throttled", retry_after_s=10), TransientError()]
    )
    h = build_harness(tmp_path, embedder=embedder)
    result = await submit(h)
    assert await drain(h) == 1
    assert await state_of(h, result.version_id) is VersionState.CHUNKED  # nothing visible yet
    h.clock.advance(9)  # the provider asked for 10 seconds
    assert await drain(h) == 0
    h.clock.advance(1.5)
    assert await drain(h) == 1  # second failure: backoff for attempt 2 is 2 s
    h.clock.advance(1.9)
    assert await drain(h) == 0
    h.clock.advance(0.2)
    assert await drain(h) == 1
    assert await state_of(h, result.version_id) is VersionState.PUBLISHED


async def test_a_permanent_failure_is_recorded_and_not_retried(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    result = await submit(h, b"   \n \n", mime="text/plain")
    assert await drain(h) == 1
    version = await h.metadata.get_version(TENANT, result.version_id)
    assert version.state is VersionState.FAILED
    assert version.failure_reason == "PermanentError"
    assert await h.queue.dead_letters() == []
    h.clock.advance(1000)
    assert await drain(h) == 0


async def test_exhausted_retries_fail_the_version_and_dead_letter_the_job(
    tmp_path: Path,
) -> None:
    h = build_harness(
        tmp_path, embedder=FlakyEmbedder(always=TransientError("down")), max_attempts=3
    )
    result = await submit(h)
    for _ in range(3):
        await drain(h)
        h.clock.advance(400)
    version = await h.metadata.get_version(TENANT, result.version_id)
    assert version.state is VersionState.FAILED
    assert version.failure_reason == "retries_exhausted:TransientError"
    dead = await h.queue.dead_letters()
    assert len(dead) == 1
    assert "Workload identity" not in str(dead[0])  # identifiers only, never content


async def test_a_half_ingested_version_is_never_visible(tmp_path: Path) -> None:
    index = FlakyIndex(dimension=DIMENSION, fingerprint=HashEmbedder(DIMENSION).info().fingerprint)
    index.fail_upserts = 1
    h = build_harness(tmp_path, index=index)
    result = await submit(h)
    await drain(h)
    assert await state_of(h, result.version_id) is VersionState.EMBEDDED
    assert await index.count_version(TENANT, result.version_id) > 0  # chunks are in the index...
    assert await h.retrieval.retrieve(OWNER, "workload identity") == []  # ...but invisible
    h.clock.advance(5)
    await drain(h)  # the retry is idempotent
    assert await state_of(h, result.version_id) is VersionState.PUBLISHED
    assert await h.retrieval.retrieve(READER, "workload identity")


async def test_a_failed_version_can_be_replayed_by_resubmitting(tmp_path: Path) -> None:
    h = build_harness(tmp_path, embedder=FlakyEmbedder(failures=[PermanentError("bad batch")]))
    first = await submit(h)
    await drain(h)
    assert await state_of(h, first.version_id) is VersionState.FAILED
    again = await submit(h)
    assert again.version_id == first.version_id
    assert again.state is VersionState.DISCOVERED
    await drain(h)
    version = await h.metadata.get_version(TENANT, first.version_id)
    assert version.state is VersionState.PUBLISHED and version.failure_reason is None


async def test_deleting_before_the_worker_runs_leaves_nothing_behind(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    result = await submit(h)
    await h.service.delete(OWNER, result.document_id)
    await drain(h)  # the ingest job sees a tombstoned version; the purge job runs
    assert await state_of(h, result.version_id) is VersionState.TOMBSTONED
    assert await h.index.count_version(TENANT, result.version_id) == 0
    assert await h.retrieval.retrieve(OWNER, "workload identity") == []


async def test_deletion_removes_access_immediately_and_is_idempotent(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    result = await submit(h)
    await drain(h)
    assert await h.retrieval.retrieve(READER, "workload identity")
    await h.service.delete(OWNER, result.document_id)
    assert await h.index.count_version(TENANT, result.version_id) > 0  # not purged yet...
    assert await h.retrieval.retrieve(READER, "workload identity") == []  # ...but already gone
    await h.service.delete(OWNER, result.document_id)  # a second delete is harmless
    await drain(h)
    assert await h.index.count_version(TENANT, result.version_id) == 0


async def test_the_same_content_can_be_uploaded_again_after_deletion(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    first = await submit(h)
    await drain(h)
    await h.service.delete(OWNER, first.document_id)
    await drain(h)
    second = await submit(h)
    assert second.document_id == first.document_id
    assert second.version_id != first.version_id
    await drain(h)
    assert await h.retrieval.retrieve(READER, "workload identity")


async def test_embedding_happens_in_batches(tmp_path: Path) -> None:
    embedder = FlakyEmbedder()
    h = build_harness(
        tmp_path,
        embedder=embedder,
        embed_batch_size=8,
        chunker=ChunkerConfig(target_tokens=20, max_tokens=30, overlap_tokens=4),
    )
    text = " ".join(f"Sentence number {n} talks about azure." for n in range(60))
    result = await submit(h, text.encode(), mime="text/plain")
    await drain(h)
    assert len(embedder.batch_sizes) >= 3
    assert max(embedder.batch_sizes) <= 8
    assert await h.index.count_version(TENANT, result.version_id) == sum(embedder.batch_sizes)


async def test_a_missing_source_object_is_a_permanent_failure(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    result = await submit(h)
    version = await h.metadata.get_version(TENANT, result.version_id)
    await h.blobs.delete(BlobRef(tenant_id=TENANT, sha256=version.source_sha256, size=0))
    await drain(h)
    failed = await h.metadata.get_version(TENANT, result.version_id)
    assert failed.state is VersionState.FAILED and failed.failure_reason == "PermanentError"


async def test_an_index_that_does_not_match_the_embedder_fails_permanently(tmp_path: Path) -> None:
    wrong = InMemoryVectorIndex(dimension=8, fingerprint="some-other-model")
    h = build_harness(tmp_path, index=wrong)
    result = await submit(h)
    await drain(h)
    failed = await h.metadata.get_version(TENANT, result.version_id)
    assert failed.state is VersionState.FAILED
    assert failed.failure_reason == "EmbeddingMismatchError"


class _SlowParser:
    def info(self) -> ParserInfo:
        return ParserInfo(name="slow", version="1", fingerprint="parser:slow:v1")

    def supports(self, mime_type: str) -> bool:
        return mime_type == "text/plain"

    def parse(self, data: bytes, mime_type: str) -> ParsedDocument:
        time.sleep(0.4)
        return TextParser().parse(data, mime_type)


async def test_a_parser_that_hangs_is_cut_off(tmp_path: Path) -> None:
    h = build_harness(tmp_path, parsers=[_SlowParser()], parse_timeout_s=0.05)
    result = await submit(h, b"hello there world", mime="text/plain")
    await drain(h)
    failed = await h.metadata.get_version(TENANT, result.version_id)
    assert failed.state is VersionState.FAILED and failed.failure_reason == "PermanentError"


async def test_an_unknown_job_kind_is_dropped_not_retried(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    await h.queue.enqueue("mystery", {}, "key-1")
    assert await h.worker.run_once() is True
    assert await h.queue.dead_letters() == []
    h.clock.advance(1000)
    assert await h.worker.run_once() is False


async def test_replaying_a_finished_job_changes_nothing(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    result = await submit(h)
    await drain(h)
    before = await h.index.count_version(TENANT, result.version_id)
    await h.queue.enqueue(
        "ingest_version",
        {
            "tenant_id": TENANT,
            "document_id": result.document_id,
            "version_id": result.version_id,
            "sha256": "0" * 64,
            "size": "1",
            "mime_type": "text/markdown",
        },
        "duplicate-delivery",
    )
    await drain(h)
    assert await h.index.count_version(TENANT, result.version_id) == before
    assert await state_of(h, result.version_id) is VersionState.PUBLISHED


async def test_a_second_upload_of_a_big_document_only_publishes_once(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    one = await submit(h, DOC * 3)
    two = await submit(h, DOC * 3)
    assert one.version_id == two.version_id
    assert await drain(h) == 1


async def test_a_version_is_not_published_if_the_index_lost_chunks(tmp_path: Path) -> None:
    info = HashEmbedder(DIMENSION).info()
    lossy = LossyIndex(dimension=info.dimension, fingerprint=info.fingerprint)
    h = build_harness(
        tmp_path,
        index=lossy,
        max_attempts=2,
        chunker=ChunkerConfig(target_tokens=20, max_tokens=30, overlap_tokens=4),
    )
    text = " ".join(f"Sentence number {n} talks about azure." for n in range(30))
    result = await submit(h, text.encode(), mime="text/plain")
    for _ in range(2):
        await drain(h)
        h.clock.advance(400)
    version = await h.metadata.get_version(TENANT, result.version_id)
    assert version.state is VersionState.FAILED
    assert version.failure_reason == "retries_exhausted:TransientError"
    assert await h.retrieval.retrieve(OWNER, "sentence azure") == []


async def test_a_delete_during_ingestion_wins(tmp_path: Path) -> None:
    embedder = HookedEmbedder()
    h = build_harness(tmp_path, embedder=embedder)
    result = await submit(h)
    embedder.hook = lambda: h.service.delete(OWNER, result.document_id)
    await drain(h)
    assert await state_of(h, result.version_id) is VersionState.TOMBSTONED
    assert await h.index.count_version(TENANT, result.version_id) == 0
    assert await h.retrieval.retrieve(OWNER, "workload identity") == []
