from __future__ import annotations

import time
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_whoami_with_a_valid_token(client: TestClient, issue_token: Callable[..., str]) -> None:
    response = client.get("/v1/whoami", headers=_bearer(issue_token()))
    assert response.status_code == 200
    assert response.json() == {
        "subject": "user-1",
        "tenant_id": "tenant-a",
        "group_count": 1,
        "roles": ["reader"],
    }


def test_missing_token_is_401_with_a_challenge(client: TestClient) -> None:
    response = client.get("/v1/whoami")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["error"]["code"] == "authentication_failed"


@pytest.mark.parametrize("header", ["Basic dXNlcjpwYXNz", "Bearer", "Bearer not-a-jwt", "garbage"])
def test_malformed_credentials_are_401(client: TestClient, header: str) -> None:
    response = client.get("/v1/whoami", headers={"Authorization": header})
    assert response.status_code == 401


def test_rejections_are_indistinguishable(
    client: TestClient, issue_token: Callable[..., str]
) -> None:
    now = int(time.time())
    tokens = [
        issue_token(audience="someone-else"),
        issue_token(issuer="someone-else"),
        issue_token(now=now - 7200, ttl_s=3600),
        "not-a-jwt",
    ]
    bodies = []
    for token in tokens:
        response = client.get("/v1/whoami", headers=_bearer(token))
        assert response.status_code == 401
        body = response.json()["error"]
        bodies.append((body["code"], body["message"]))
    assert len(set(bodies)) == 1


def test_a_token_for_an_unsafe_tenant_is_rejected(
    client: TestClient, issue_token: Callable[..., str]
) -> None:
    response = client.get("/v1/whoami", headers=_bearer(issue_token(tenant_id="../evil")))
    assert response.status_code == 401
