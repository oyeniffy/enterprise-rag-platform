"""Every Embedder adapter must pass these."""

from __future__ import annotations

import math
from collections.abc import Callable

from rag_platform.ports.embedder import Embedder


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return 0.0 if norm == 0 else dot / norm


async def test_output_dimension_matches_info(make_embedder: Callable[[int], Embedder]) -> None:
    embedder = make_embedder(32)
    vectors = await embedder.embed(["alpha beta", "gamma"])
    assert len(vectors) == 2
    assert all(len(vector) == embedder.info().dimension == 32 for vector in vectors)


async def test_embedding_is_deterministic(make_embedder: Callable[[int], Embedder]) -> None:
    embedder = make_embedder(64)
    first = await embedder.embed(["the same text"])
    second = await embedder.embed(["the same text"])
    assert first == second


async def test_empty_input_returns_empty_list(make_embedder: Callable[[int], Embedder]) -> None:
    assert await make_embedder(64).embed([]) == []


async def test_values_are_finite(make_embedder: Callable[[int], Embedder]) -> None:
    vectors = await make_embedder(64).embed(["kubernetes", ""])
    assert all(math.isfinite(value) for vector in vectors for value in vector)


async def test_fingerprint_is_present_and_dimension_specific(
    make_embedder: Callable[[int], Embedder],
) -> None:
    small, large = make_embedder(32).info(), make_embedder(64).info()
    assert small.fingerprint and large.fingerprint
    assert small.fingerprint != large.fingerprint


async def test_related_text_is_closer_than_unrelated(
    make_embedder: Callable[[int], Embedder],
) -> None:
    embedder = make_embedder(256)
    anchor, related, unrelated = await embedder.embed(
        [
            "kubernetes cluster autoscaling",
            "kubernetes cluster upgrade",
            "chocolate cake recipe",
        ]
    )
    assert _cosine(anchor, related) > _cosine(anchor, unrelated)
