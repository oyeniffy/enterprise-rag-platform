"""Safe retrieval: tenant and principal filters in the index, rechecked at the source of truth."""

from __future__ import annotations

from pathlib import Path

from rag_platform.domain.documents import Chunk
from rag_platform.domain.retrieval import IndexedChunk
from tests.helpers import embed
from tests.services.harness import (
    DIMENSION,
    OTHER_TENANT_OWNER,
    OUTSIDER,
    OWNER,
    READER,
    build_harness,
    drain,
    submit,
)


async def test_only_permitted_callers_find_a_document(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    await submit(h, acl=["g:staff"])
    await drain(h)
    assert await h.retrieval.retrieve(READER, "workload identity")
    assert await h.retrieval.retrieve(OWNER, "workload identity")
    assert await h.retrieval.retrieve(OUTSIDER, "workload identity") == []


async def test_other_tenants_never_see_it(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    await submit(h)
    await drain(h)
    assert await h.retrieval.retrieve(OTHER_TENANT_OWNER, "workload identity") == []


async def test_stale_index_entries_are_discarded_by_the_recheck(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    old = await submit(h, b"# Notes\n\nThe OLDMARKER policy applies.\n")
    await drain(h)
    await submit(h, b"# Notes\n\nThe NEWMARKER policy applies.\n")
    await drain(h)
    stale_text = "The OLDMARKER policy applies."
    stale = Chunk.build(
        document_id=old.document_id,
        version_id=old.version_id,
        tenant_id="tenant-a",
        ordinal=0,
        text=stale_text,
        principals=frozenset({"g:staff"}),
    )
    await h.index.upsert(  # simulate index lag: the superseded entry is back
        [
            IndexedChunk(
                chunk=stale,
                vector=await embed(stale_text, DIMENSION),
                embedding_fingerprint=h.index.fingerprint,
            )
        ]
    )
    texts = " ".join(item.text for item in await h.retrieval.retrieve(READER, "policy applies"))
    assert "NEWMARKER" in texts and "OLDMARKER" not in texts


async def test_the_result_count_is_limited(tmp_path: Path) -> None:
    h = build_harness(tmp_path)
    for number in range(5):
        await submit(
            h,
            f"# Doc {number}\n\nShared azure content number {number}.\n".encode(),
            key=f"{number}.md",
        )
    await drain(h)
    assert len(await h.retrieval.retrieve(READER, "shared azure content", top_k=3)) == 3
