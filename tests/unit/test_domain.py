"""Domain rules: the version state machine, chunk identity and mandatory filters."""

from __future__ import annotations

import hashlib
import itertools

import pytest
from pydantic import ValidationError

from rag_platform.domain.chat import ChatRequest
from rag_platform.domain.documents import Chunk, VersionState, make_chunk_id
from rag_platform.domain.identity import Principal
from rag_platform.domain.retrieval import SearchRequest
from tests.helpers import STAFF, TENANT_A, make_chunk

PIPELINE = [
    VersionState.DISCOVERED,
    VersionState.PARSED,
    VersionState.CHUNKED,
    VersionState.EMBEDDED,
    VersionState.INDEXED,
    VersionState.PUBLISHED,
]


def test_every_state_has_transition_rules() -> None:
    for state in VersionState:
        assert isinstance(state.can_transition_to(VersionState.FAILED), bool)


def test_the_happy_path_is_allowed_step_by_step() -> None:
    for current, following in itertools.pairwise(PIPELINE):
        assert current.can_transition_to(following)


def test_steps_cannot_be_skipped_or_reversed() -> None:
    assert not VersionState.DISCOVERED.can_transition_to(VersionState.INDEXED)
    assert not VersionState.INDEXED.can_transition_to(VersionState.PARSED)
    assert not VersionState.PUBLISHED.can_transition_to(VersionState.INDEXED)


def test_tombstoned_is_terminal() -> None:
    assert all(not VersionState.TOMBSTONED.can_transition_to(state) for state in VersionState)


def test_failed_versions_can_be_replayed_or_tombstoned_only() -> None:
    allowed = {state for state in VersionState if VersionState.FAILED.can_transition_to(state)}
    assert allowed == {VersionState.DISCOVERED, VersionState.TOMBSTONED}


def test_published_can_only_be_superseded_or_tombstoned() -> None:
    allowed = {state for state in VersionState if VersionState.PUBLISHED.can_transition_to(state)}
    assert allowed == {VersionState.SUPERSEDED, VersionState.TOMBSTONED}


def test_chunk_ids_are_deterministic_and_depend_on_every_input() -> None:
    base = make_chunk_id("doc", "v1", 0)
    assert base == make_chunk_id("doc", "v1", 0)
    assert len({base, make_chunk_id("doc2", "v1", 0), make_chunk_id("doc", "v2", 0)}) == 3
    assert make_chunk_id("doc", "v1", 1) != base


def test_chunk_build_computes_the_content_hash() -> None:
    chunk = make_chunk("hello")
    assert chunk.content_hash == hashlib.sha256(b"hello").hexdigest()
    assert chunk.chunk_id == make_chunk_id("doc-1", "v1", 0)


def test_a_chunk_needs_at_least_one_principal() -> None:
    with pytest.raises(ValidationError):
        Chunk.build(
            document_id="d",
            version_id="v",
            tenant_id=TENANT_A,
            ordinal=0,
            text="text",
            principals=frozenset(),
        )


def test_principal_ids_combine_user_and_groups() -> None:
    principal = Principal(subject="u1", tenant_id=TENANT_A, group_ids=frozenset({"a", "b"}))
    assert principal.principal_ids == frozenset({"u:u1", "g:a", "g:b"})


@pytest.mark.parametrize("tenant", ["", "../evil", "has space", "-leading", "x" * 65])
def test_unsafe_tenant_ids_are_rejected(tenant: str) -> None:
    with pytest.raises(ValidationError):
        Principal(subject="u1", tenant_id=tenant)


@pytest.mark.parametrize("top_k", [0, 201])
def test_top_k_is_bounded(top_k: int) -> None:
    with pytest.raises(ValidationError):
        SearchRequest(
            tenant_id=TENANT_A,
            principals=STAFF,
            query_text="q",
            query_vector=[0.1],
            top_k=top_k,
        )


def test_chat_request_bounds() -> None:
    with pytest.raises(ValidationError):
        ChatRequest.model_validate(
            {"messages": [{"role": "user", "content": "hi"}], "max_output_tokens": 0}
        )
    with pytest.raises(ValidationError):
        ChatRequest.model_validate(
            {"messages": [{"role": "user", "content": "hi"}], "timeout_s": 0}
        )
