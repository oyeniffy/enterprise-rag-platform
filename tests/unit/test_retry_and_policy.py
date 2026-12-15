"""Backoff, upload validation and the access-control rules."""

from __future__ import annotations

import pytest

from rag_platform.domain.identity import Principal
from rag_platform.ports.errors import (
    AuthorizationError,
    InvalidRequestError,
    PayloadTooLargeError,
    UnsupportedMediaError,
)
from rag_platform.services.ingestion.policy import (
    acl_revision,
    require_knowledge_owner,
    resolve_acl,
)
from rag_platform.services.ingestion.retry import backoff_delay
from rag_platform.services.ingestion.validation import IngestionLimits, validate_upload

LIMITS = IngestionLimits(max_document_bytes=1000)
OWNER = Principal(
    subject="owner",
    tenant_id="tenant-a",
    group_ids=frozenset({"staff", "eng"}),
    roles=frozenset({"knowledge_owner"}),
)


@pytest.mark.parametrize(
    ("attempt", "expected"),
    [(1, 1.0), (2, 2.0), (3, 4.0), (6, 32.0), (9, 256.0), (10, 300.0), (20, 300.0)],
)
def test_backoff_ceiling_doubles_and_is_capped_at_five_minutes(
    attempt: int, expected: float
) -> None:
    assert backoff_delay(attempt, base_s=1.0, cap_s=300.0, rng=lambda: 1.0) == expected


def test_backoff_uses_full_jitter() -> None:
    assert backoff_delay(4, base_s=1.0, cap_s=300.0, rng=lambda: 0.0) == 0.0
    assert backoff_delay(4, base_s=1.0, cap_s=300.0, rng=lambda: 0.5) == 4.0


def test_valid_text_passes() -> None:
    validate_upload(b"hello world", "text/plain", LIMITS)
    validate_upload("café".encode(), "text/markdown", LIMITS)


@pytest.mark.parametrize(
    ("data", "mime", "error"),
    [
        (b"", "text/plain", InvalidRequestError),
        (b"x" * 1001, "text/plain", PayloadTooLargeError),
        (b"hello", "application/pdf", UnsupportedMediaError),
        (b"MZ\x90\x00 fake exe", "text/plain", UnsupportedMediaError),
        (b"\x7fELF binary", "text/plain", UnsupportedMediaError),
        (b"#!/bin/sh\nrm -rf /", "text/plain", UnsupportedMediaError),
        (b"has\x00nul", "text/plain", UnsupportedMediaError),
        (b"\xff\xfe\xfa", "text/plain", UnsupportedMediaError),
    ],
)
def test_unacceptable_uploads_are_rejected(data: bytes, mime: str, error: type[Exception]) -> None:
    with pytest.raises(error):
        validate_upload(data, mime, LIMITS)


def test_errors_never_echo_the_content() -> None:
    with pytest.raises(UnsupportedMediaError) as caught:
        validate_upload(b"#!/bin/sh secret-payload", "text/plain", LIMITS)
    assert "secret-payload" not in str(caught.value)


def test_the_knowledge_owner_role_is_required() -> None:
    require_knowledge_owner(OWNER)
    with pytest.raises(AuthorizationError):
        require_knowledge_owner(OWNER.model_copy(update={"roles": frozenset({"reader"})}))


def test_no_acl_means_the_uploader_alone() -> None:
    assert resolve_acl(OWNER, None) == frozenset({"u:owner"})
    assert resolve_acl(OWNER, []) == frozenset({"u:owner"})


def test_an_uploader_may_grant_themselves_and_their_own_groups() -> None:
    assert resolve_acl(OWNER, ["g:staff", "u:owner"]) == frozenset({"g:staff", "u:owner"})


@pytest.mark.parametrize("entry", ["g:finance", "u:someone-else", "g:*", "u:"])
def test_access_cannot_be_widened_beyond_the_uploaders_reach(entry: str) -> None:
    with pytest.raises((AuthorizationError, InvalidRequestError)):
        resolve_acl(OWNER, ["g:staff", entry])


@pytest.mark.parametrize("entry", ["staff", "x:staff", "g:has space", "g:" + "a" * 200])
def test_malformed_entries_are_rejected(entry: str) -> None:
    with pytest.raises(InvalidRequestError):
        resolve_acl(OWNER, [entry])


def test_the_acl_revision_depends_on_content_not_order() -> None:
    assert acl_revision(frozenset({"g:a", "u:b"})) == acl_revision(frozenset({"u:b", "g:a"}))
    assert acl_revision(frozenset({"g:a"})) != acl_revision(frozenset({"g:a", "u:b"}))
