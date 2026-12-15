"""End to end over HTTP: upload, wait for the background worker, search, delete."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator

from fastapi.testclient import TestClient

DOC = {
    "source_id": "wiki",
    "external_key": "guide.md",
    "mime_type": "text/markdown",
    "content": "# Guide\n\nAzure Kubernetes Service runs the platform.\n\n"
    "## Security\n\nWorkload identity removes stored secrets.\n",
    "acl": ["g:staff"],
}


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _wait_for(
    client: TestClient, headers: dict[str, str], document_id: str, version_id: str
) -> dict[str, object]:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        body = client.get(
            f"/v1/documents/{document_id}/versions/{version_id}", headers=headers
        ).json()
        if body["state"] in {"published", "failed"}:
            return dict(body)
        time.sleep(0.02)
    raise AssertionError("the worker did not finish in time")


def _owner(issue_token: Callable[..., str], **overrides: object) -> dict[str, str]:
    params: dict[str, object] = {"roles": ["knowledge_owner"], "groups": ["staff"]}
    params.update(overrides)
    return _auth(issue_token(**params))


def test_upload_search_delete_round_trip(
    client: TestClient, issue_token: Callable[..., str]
) -> None:
    owner = _owner(issue_token)
    reader = _auth(issue_token(subject="reader", groups=["staff"], roles=[]))

    accepted = client.post("/v1/documents", json=DOC, headers=owner)
    assert accepted.status_code == 202
    ids = accepted.json()
    assert ids["state"] == "discovered" and ids["unchanged"] is False

    final = _wait_for(client, owner, ids["document_id"], ids["version_id"])
    assert final["state"] == "published" and final["failure_reason"] is None
    document = client.get(f"/v1/documents/{ids['document_id']}", headers=owner).json()
    assert document["active_version_id"] == ids["version_id"]

    found = client.post("/v1/search", json={"query": "workload identity secrets"}, headers=reader)
    assert found.status_code == 200
    passages = found.json()["results"]
    assert passages and any("Workload identity" in item["text"] for item in passages)
    assert all(item["document_id"] == ids["document_id"] for item in passages)

    again = client.post("/v1/documents", json=DOC, headers=owner).json()
    assert again["unchanged"] is True and again["version_id"] == ids["version_id"]

    deleted = client.delete(f"/v1/documents/{ids['document_id']}", headers=owner)
    assert deleted.status_code == 202
    gone = client.post("/v1/search", json={"query": "workload identity secrets"}, headers=reader)
    assert gone.json()["results"] == []


def test_search_respects_who_is_asking(client: TestClient, issue_token: Callable[..., str]) -> None:
    owner = _owner(issue_token)
    ids = client.post("/v1/documents", json=DOC, headers=owner).json()
    _wait_for(client, owner, ids["document_id"], ids["version_id"])
    query = {"query": "workload identity secrets"}
    outsider = _auth(issue_token(subject="eve", groups=["other"], roles=[]))
    other_tenant = _auth(issue_token(tenant_id="tenant-b", groups=["staff"], roles=[]))
    assert client.post("/v1/search", json=query, headers=outsider).json()["results"] == []
    assert client.post("/v1/search", json=query, headers=other_tenant).json()["results"] == []


def test_ingestion_requires_authentication_and_the_owner_role(
    client: TestClient, issue_token: Callable[..., str]
) -> None:
    assert client.post("/v1/documents", json=DOC).status_code == 401
    assert client.post("/v1/search", json={"query": "x"}).status_code == 401
    reader = _auth(issue_token(roles=["reader"], groups=["staff"]))
    response = client.post("/v1/documents", json=DOC, headers=reader)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_access_cannot_be_granted_beyond_the_callers_groups(
    client: TestClient, issue_token: Callable[..., str]
) -> None:
    response = client.post(
        "/v1/documents", json={**DOC, "acl": ["g:finance"]}, headers=_owner(issue_token)
    )
    assert response.status_code == 403


def test_bad_input_is_rejected_with_the_standard_envelope(
    client: TestClient, issue_token: Callable[..., str]
) -> None:
    owner = _owner(issue_token)
    assert (
        client.post(
            "/v1/documents", json={**DOC, "mime_type": "application/pdf"}, headers=owner
        ).status_code
        == 422
    )
    assert (
        client.post("/v1/documents", json={**DOC, "content": ""}, headers=owner).status_code == 422
    )
    script = client.post(
        "/v1/documents", json={**DOC, "content": "#!/bin/sh\nrm -rf /"}, headers=owner
    )
    assert script.status_code == 415
    assert script.json()["error"]["code"] == "unsupported_media_type"
    assert client.post("/v1/search", json={"query": ""}, headers=owner).status_code == 422
    assert (
        client.post("/v1/search", json={"query": "x", "top_k": 99}, headers=owner).status_code
        == 422
    )


def test_oversized_bodies_are_refused_early(
    client: TestClient, issue_token: Callable[..., str]
) -> None:
    response = client.post(
        "/v1/documents", json={**DOC, "content": "x" * 10_000}, headers=_owner(issue_token)
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"
    assert "x" * 50 not in response.text


def test_ids_in_the_path_are_validated(client: TestClient, issue_token: Callable[..., str]) -> None:
    owner = _owner(issue_token)
    assert client.get("/v1/documents/not-an-id", headers=owner).status_code == 422
    assert client.get(f"/v1/documents/{'0' * 32}", headers=owner).status_code == 404
    assert client.delete(f"/v1/documents/{'0' * 32}", headers=owner).status_code == 404


def test_a_document_from_another_tenant_is_not_found(
    client: TestClient, issue_token: Callable[..., str]
) -> None:
    owner = _owner(issue_token)
    ids = client.post("/v1/documents", json=DOC, headers=owner).json()
    other = _owner(issue_token, tenant_id="tenant-b")
    assert client.get(f"/v1/documents/{ids['document_id']}", headers=other).status_code == 404
    assert client.delete(f"/v1/documents/{ids['document_id']}", headers=other).status_code == 404


def test_a_document_with_no_text_ends_as_failed_with_a_reason(
    client: TestClient, issue_token: Callable[..., str]
) -> None:
    owner = _owner(issue_token)
    ids = client.post(
        "/v1/documents",
        json={**DOC, "mime_type": "text/plain", "content": "   \n  "},
        headers=owner,
    ).json()
    final = _wait_for(client, owner, ids["document_id"], ids["version_id"])
    assert final["state"] == "failed" and final["failure_reason"] == "PermanentError"


def test_a_body_with_no_declared_length_is_still_limited(
    client: TestClient, issue_token: Callable[..., str]
) -> None:
    def endless_chunks() -> Iterator[bytes]:
        for _ in range(200):  # 200 x 100 bytes is well over the 4096-byte test limit
            yield b"x" * 100

    headers = {**_owner(issue_token), "Content-Type": "application/json"}
    response = client.post("/v1/documents", content=endless_chunks(), headers=headers)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"
