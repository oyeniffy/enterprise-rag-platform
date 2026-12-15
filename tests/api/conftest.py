"""API test fixtures: a real container built from the local adapters, no mocks of our own code."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from rag_platform.adapters.local.dev_tokens import issue_dev_token
from rag_platform.adapters.local.env_secrets import EnvSecretProvider
from rag_platform.api.app import create_app
from rag_platform.bootstrap import Container, build_container
from rag_platform.config import Settings

SECRET = "t" * 48


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        environment="dev",
        log_level="WARNING",
        worker_poll_interval_s=0.01,
        max_request_bytes=4096,
    )


@pytest.fixture
def container(settings: Settings) -> Container:
    secrets = EnvSecretProvider(env={"RAG_SECRET_DEV_TOKEN_SECRET": SECRET})
    return asyncio.run(build_container(settings, secrets=secrets))


@pytest.fixture
def app(settings: Settings, container: Container) -> FastAPI:
    return create_app(settings, container)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def issue_token(settings: Settings) -> Callable[..., str]:
    def issue(**overrides: object) -> str:
        params: dict[str, object] = {
            "secret": SecretStr(SECRET),
            "subject": "user-1",
            "tenant_id": "tenant-a",
            "issuer": settings.auth_issuer,
            "audience": settings.auth_audience,
            "groups": ["g1"],
            "roles": ["reader"],
        }
        params.update(overrides)
        return issue_dev_token(**params)  # type: ignore[arg-type]

    return issue
