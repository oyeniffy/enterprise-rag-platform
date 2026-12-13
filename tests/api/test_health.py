from __future__ import annotations

import dataclasses
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from rag_platform.adapters.local.memory_index import InMemoryVectorIndex
from rag_platform.api.app import create_app
from rag_platform.bootstrap import Container
from rag_platform.config import Settings


def test_liveness(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_reports_every_check(client: TestClient) -> None:
    response = client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"] == {
        "embedder_matches_index": "ok",
        "blob_store": "ok",
        "job_queue": "ok",
    }


@pytest.fixture
def mismatched_client(settings: Settings, container: Container) -> Iterator[TestClient]:
    wrong_index = InMemoryVectorIndex(dimension=8, fingerprint="some-other-model")
    broken = dataclasses.replace(container, vector_index=wrong_index)
    with TestClient(create_app(settings, broken), raise_server_exceptions=False) as test_client:
        yield test_client


def test_readiness_fails_when_the_embedder_and_index_disagree(
    mismatched_client: TestClient,
) -> None:
    response = mismatched_client.get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["embedder_matches_index"] == "error"


def test_liveness_still_works_when_not_ready(mismatched_client: TestClient) -> None:
    assert mismatched_client.get("/healthz").status_code == 200
