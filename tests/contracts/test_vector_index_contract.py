"""Every VectorIndex adapter must pass these. The filters are the security boundary."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from rag_platform.domain.retrieval import IndexedChunk, SearchRequest
from rag_platform.ports.errors import EmbeddingMismatchError
from rag_platform.ports.vector_index import VectorIndex
from tests.helpers import STAFF, TENANT_A, TENANT_B, indexed, make_chunk, search_request

MakeIndex = Callable[..., VectorIndex]


async def test_upsert_is_idempotent(make_index: MakeIndex) -> None:
    index = make_index()
    items = [await indexed(make_chunk("azure kubernetes cluster", ordinal=0))]
    await index.upsert(items)
    await index.upsert(items)
    results = await index.search(await search_request("azure kubernetes cluster"))
    assert len(results) == 1


async def test_other_tenants_chunks_are_never_returned(make_index: MakeIndex) -> None:
    index = make_index()
    await index.upsert([await indexed(make_chunk("shared words here", tenant=TENANT_A))])
    results = await index.search(await search_request("shared words here", tenant=TENANT_B))
    assert results == []


async def test_principal_filter_is_enforced(make_index: MakeIndex) -> None:
    index = make_index()
    secret = make_chunk("confidential salary data", principals=frozenset({"g:hr"}))
    await index.upsert([await indexed(secret)])
    denied = await index.search(
        await search_request("confidential salary data", principals=frozenset({"u:someone"}))
    )
    allowed = await index.search(
        await search_request("confidential salary data", principals=frozenset({"g:hr"}))
    )
    assert denied == []
    assert [candidate.chunk_id for candidate in allowed] == [secret.chunk_id]


async def test_a_search_cannot_be_built_without_filters() -> None:
    with pytest.raises(ValidationError):
        SearchRequest(
            tenant_id=TENANT_A,
            principals=frozenset(),
            query_text="x",
            query_vector=[0.1],
        )
    with pytest.raises(ValidationError):
        SearchRequest(
            tenant_id="",
            principals=STAFF,
            query_text="x",
            query_vector=[0.1],
        )


async def test_wrong_vector_dimension_is_rejected(make_index: MakeIndex) -> None:
    index = make_index(dimension=64)
    bad = IndexedChunk(
        chunk=make_chunk("some text"), vector=[0.1] * 8, embedding_fingerprint="fp-1"
    )
    with pytest.raises(EmbeddingMismatchError):
        await index.upsert([bad])


async def test_wrong_embedding_fingerprint_is_rejected(make_index: MakeIndex) -> None:
    index = make_index(fingerprint="fp-1")
    with pytest.raises(EmbeddingMismatchError):
        await index.upsert([await indexed(make_chunk("some text"), fingerprint="other")])


async def test_wrong_query_dimension_is_rejected(make_index: MakeIndex) -> None:
    index = make_index(dimension=64)
    request = SearchRequest(
        tenant_id=TENANT_A, principals=STAFF, query_text="x", query_vector=[0.1] * 8
    )
    with pytest.raises(EmbeddingMismatchError):
        await index.search(request)


async def test_results_are_ordered_and_limited(make_index: MakeIndex) -> None:
    index = make_index()
    texts = [
        "azure kubernetes cluster autoscaling",
        "kubernetes pod scheduling",
        "chocolate cake recipe",
        "azure openai deployment",
        "network policy default deny",
    ]
    await index.upsert([await indexed(make_chunk(t, ordinal=i)) for i, t in enumerate(texts)])
    results = await index.search(await search_request("azure kubernetes cluster", top_k=3))
    assert len(results) == 3
    scores = [candidate.score for candidate in results]
    assert scores == sorted(scores, reverse=True)


async def test_relevant_chunk_ranks_first(make_index: MakeIndex) -> None:
    index = make_index(dimension=256)
    texts = ["azure kubernetes cluster autoscaling", "chocolate cake recipe", "football results"]
    await index.upsert(
        [await indexed(make_chunk(t, ordinal=i), dimension=256) for i, t in enumerate(texts)]
    )
    request = await search_request("azure kubernetes cluster", dimension=256)
    results = await index.search(request)
    assert results[0].text == "azure kubernetes cluster autoscaling"


async def test_delete_version_removes_chunks_and_is_idempotent(make_index: MakeIndex) -> None:
    index = make_index()
    await index.upsert(
        [
            await indexed(make_chunk("alpha beta", version="v1", ordinal=0)),
            await indexed(make_chunk("alpha gamma", version="v1", ordinal=1)),
            await indexed(make_chunk("alpha delta", version="v2", ordinal=0)),
        ]
    )
    assert await index.delete_version(TENANT_A, "v1") == 2
    assert await index.delete_version(TENANT_A, "v1") == 0
    remaining = await index.search(await search_request("alpha"))
    assert [candidate.version_id for candidate in remaining] == ["v2"]


async def test_delete_does_not_cross_tenants(make_index: MakeIndex) -> None:
    index = make_index()
    await index.upsert([await indexed(make_chunk("alpha beta", tenant=TENANT_A))])
    assert await index.delete_version(TENANT_B, "v1") == 0
    assert len(await index.search(await search_request("alpha beta"))) == 1


async def test_count_version_matches_what_was_indexed(make_index: MakeIndex) -> None:
    index = make_index()
    await index.upsert(
        [
            await indexed(make_chunk("alpha", version="v1", ordinal=0)),
            await indexed(make_chunk("beta", version="v1", ordinal=1)),
            await indexed(make_chunk("gamma", version="v2", ordinal=0)),
        ]
    )
    assert await index.count_version(TENANT_A, "v1") == 2
    assert await index.count_version(TENANT_A, "v2") == 1
    assert await index.count_version(TENANT_B, "v1") == 0
    await index.delete_version(TENANT_A, "v1")
    assert await index.count_version(TENANT_A, "v1") == 0
