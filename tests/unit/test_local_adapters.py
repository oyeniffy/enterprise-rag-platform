"""Behaviour that is specific to the local adapters (the shared rules live in contracts/)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from rag_platform.adapters.local.dev_tokens import DevTokenValidator, issue_dev_token
from rag_platform.adapters.local.env_secrets import EnvSecretProvider
from rag_platform.adapters.local.filesystem_blob import FilesystemBlobStore
from rag_platform.adapters.local.hash_embedder import HashEmbedder
from rag_platform.adapters.local.memory_metadata import InMemoryMetadataStore
from rag_platform.adapters.local.mock_chat import MockChatModel
from rag_platform.domain.chat import ChatMessage, ChatRequest
from rag_platform.domain.documents import VersionState
from rag_platform.ports.errors import ConfigurationError, IntegrityError
from tests.helpers import STAFF, TENANT_A, make_document, make_version

SECRET = SecretStr("s" * 40)


def test_hash_embedder_rejects_tiny_dimensions() -> None:
    with pytest.raises(ValueError, match="at least 8"):
        HashEmbedder(4)


async def test_hash_embedder_returns_a_zero_vector_for_empty_text() -> None:
    vector = (await HashEmbedder(16).embed([""]))[0]
    assert vector == [0.0] * 16


async def test_hash_embedder_vectors_are_unit_length() -> None:
    vector = (await HashEmbedder(64).embed(["some words to embed"]))[0]
    assert sum(value * value for value in vector) == pytest.approx(1.0)


async def test_mock_chat_cites_the_first_evidence_marker() -> None:
    request = ChatRequest(
        messages=[ChatMessage(role="user", content="[2] first evidence [3] second evidence")]
    )
    assert "[2]" in (await MockChatModel().complete(request)).text


async def test_mock_chat_says_so_when_there_is_no_evidence() -> None:
    request = ChatRequest(messages=[ChatMessage(role="user", content="no markers here")])
    assert "no evidence" in (await MockChatModel().complete(request)).text


async def test_blob_tampering_is_detected(tmp_path: Path) -> None:
    store = FilesystemBlobStore(tmp_path)
    ref = await store.put(TENANT_A, b"original content")
    stored = tmp_path / TENANT_A / ref.sha256[:2] / ref.sha256
    stored.write_bytes(b"tampered content")
    with pytest.raises(IntegrityError):
        await store.get(ref)


async def test_unsafe_tenant_ids_cannot_reach_the_filesystem(tmp_path: Path) -> None:
    store = FilesystemBlobStore(tmp_path)
    with pytest.raises(ValidationError):
        await store.put("../escape", b"data")
    assert not any(tmp_path.parent.glob("escape*"))


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
async def test_blobs_are_not_world_readable(tmp_path: Path) -> None:
    store = FilesystemBlobStore(tmp_path)
    ref = await store.put(TENANT_A, b"private")
    stored = tmp_path / TENANT_A / ref.sha256[:2] / ref.sha256
    assert stored.stat().st_mode & 0o077 == 0


def test_dev_tokens_are_refused_outside_the_local_profile() -> None:
    with pytest.raises(ConfigurationError):
        DevTokenValidator(secret=SECRET, issuer="i", audience="a", profile="azure")


def test_dev_token_secrets_must_be_long_enough() -> None:
    with pytest.raises(ConfigurationError):
        DevTokenValidator(secret=SecretStr("short"), issuer="i", audience="a", profile="local")


async def test_issued_tokens_validate_and_the_secret_stays_out_of_repr() -> None:
    validator = DevTokenValidator(secret=SECRET, issuer="i", audience="a", profile="local")
    token = issue_dev_token(
        secret=SECRET,
        subject="u1",
        tenant_id=TENANT_A,
        issuer="i",
        audience="a",
        groups=["g1"],
        roles=["admin"],
    )
    principal = await validator.validate(token)
    assert principal.group_ids == frozenset({"g1"})
    assert principal.roles == frozenset({"admin"})
    assert SECRET.get_secret_value() not in repr(validator)


def test_secret_provider_repr_is_redacted() -> None:
    provider = EnvSecretProvider(env={"RAG_SECRET_KEY": "value-that-must-not-leak"})
    assert "value-that-must-not-leak" not in repr(provider)


async def test_authorization_denies_a_published_version_that_is_not_the_active_pointer() -> None:
    """Defence in depth: even if state were corrupted, the recheck must still say no."""
    store = InMemoryMetadataStore()
    await store.upsert_document(make_document())
    await store.put_version(make_version("v1"), STAFF)
    for state in (
        VersionState.PARSED,
        VersionState.CHUNKED,
        VersionState.EMBEDDED,
        VersionState.INDEXED,
    ):
        await store.transition_version(TENANT_A, "v1", state)
    await store.publish_version(TENANT_A, "doc-1", "v1")
    assert await store.authorize_versions(TENANT_A, STAFF, ["v1"]) == frozenset({"v1"})

    key = (TENANT_A, "doc-1")
    store._documents[key] = store._documents[key].model_copy(update={"active_version_id": "other"})
    assert await store.authorize_versions(TENANT_A, STAFF, ["v1"]) == frozenset()
