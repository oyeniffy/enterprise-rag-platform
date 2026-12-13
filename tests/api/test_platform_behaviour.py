"""Request ids, headers, the error envelope, logging hygiene and production settings."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from rag_platform.api.app import create_app
from rag_platform.api.logging_setup import JsonFormatter, redact
from rag_platform.bootstrap import Container
from rag_platform.config import Settings


class _Body(BaseModel):
    limit: int


def _add_probe_routes(app: FastAPI) -> None:
    async def echo(body: _Body) -> dict[str, int]:
        return {"limit": body.limit}

    async def boom() -> None:
        raise RuntimeError("boom-internal-detail")

    app.add_api_route("/v1/probe/echo", echo, methods=["POST"])
    app.add_api_route("/v1/probe/boom", boom, methods=["GET"])


@pytest.fixture
def probe_client(app: FastAPI) -> TestClient:
    _add_probe_routes(app)
    return TestClient(app, raise_server_exceptions=False)


def test_security_headers_and_request_id_on_every_response(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert len(response.headers["x-request-id"]) >= 8


def test_a_well_formed_request_id_is_kept(client: TestClient) -> None:
    response = client.get("/healthz", headers={"X-Request-ID": "trace-abc-12345"})
    assert response.headers["x-request-id"] == "trace-abc-12345"


@pytest.mark.parametrize("value", ["short", "has spaces in it!!", "x" * 200, "new\nline-injection"])
def test_a_malformed_request_id_is_replaced(client: TestClient, value: str) -> None:
    try:
        response = client.get("/healthz", headers={"X-Request-ID": value})
    except Exception:  # some clients refuse to send illegal header values at all
        pytest.skip("client refused to send the header")
    assert response.headers["x-request-id"] != value


def test_unknown_routes_use_the_error_envelope(client: TestClient) -> None:
    response = client.get("/no/such/route")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "http_404"
    assert error["request_id"] == response.headers["x-request-id"]


def test_validation_errors_never_echo_the_input(probe_client: TestClient) -> None:
    response = probe_client.post("/v1/probe/echo", json={"limit": "secret-value-xyz"})
    assert response.status_code == 422
    assert "secret-value-xyz" not in response.text
    assert response.json()["error"]["code"] == "validation_error"


def test_unhandled_errors_are_generic_and_traceable(probe_client: TestClient) -> None:
    response = probe_client.get("/v1/probe/boom")
    assert response.status_code == 500
    assert "boom-internal-detail" not in response.text
    error = response.json()["error"]
    assert error["code"] == "internal_error"
    assert error["request_id"] == response.headers["x-request-id"]


def test_tokens_never_reach_the_logs(
    client: TestClient, issue_token: Callable[..., str], caplog: pytest.LogCaptureFixture
) -> None:
    token = issue_token()
    with caplog.at_level(logging.INFO, logger="rag_platform.access"):
        client.get("/v1/whoami", headers={"Authorization": f"Bearer {token}"})
    assert any(record.getMessage() == "request completed" for record in caplog.records)
    assert token not in caplog.text


def test_redaction_masks_bearer_values_and_jwts() -> None:
    jwt_like = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1MSJ9.c2lnbmF0dXJl"
    cleaned = redact(f"Authorization: Bearer abc.def.ghi and also {jwt_like}")
    assert "abc.def.ghi" not in cleaned
    assert jwt_like not in cleaned


def test_log_lines_are_json_with_a_request_id() -> None:
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "hello", None, None)
    parsed = json.loads(JsonFormatter().format(record))
    assert parsed["message"] == "hello"
    assert "request_id" in parsed


def test_api_docs_are_hidden_in_production(settings: Settings, container: Container) -> None:
    prod = settings.model_copy(update={"environment": "prod"})
    with TestClient(create_app(prod, container), raise_server_exceptions=False) as prod_client:
        assert prod_client.get("/docs").status_code == 404
        assert prod_client.get("/openapi.json").status_code == 404


def test_api_docs_are_available_in_dev(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
