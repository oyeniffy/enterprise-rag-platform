"""Every TokenValidator adapter must pass these. Rejections never explain themselves."""

from __future__ import annotations

import base64
import json
import time
from collections.abc import Callable
from typing import Any

import pytest

from rag_platform.ports.auth import TokenValidator
from rag_platform.ports.errors import AuthenticationError

Auth = tuple[TokenValidator, Callable[..., str]]


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _tamper_payload(token: str, **changes: Any) -> str:
    header, payload, signature = token.split(".")
    padded = payload + "=" * (-len(payload) % 4)
    claims = json.loads(base64.urlsafe_b64decode(padded))
    claims.update(changes)
    return f"{header}.{_b64(json.dumps(claims).encode())}.{signature}"


def _alg_none(**claims: Any) -> str:
    header = _b64(json.dumps({"alg": "none", "typ": "JWT"}).encode())
    payload = _b64(json.dumps(claims).encode())
    return f"{header}.{payload}."


async def test_valid_token_yields_the_principal(auth: Auth) -> None:
    validator, issue = auth
    principal = await validator.validate(issue())
    assert principal.subject == "user-1"
    assert principal.tenant_id == "tenant-a"
    assert principal.group_ids == frozenset({"g1", "g2"})
    assert principal.roles == frozenset({"reader"})
    assert principal.principal_ids == frozenset({"u:user-1", "g:g1", "g:g2"})


async def test_every_rejection_gives_the_same_message(auth: Auth) -> None:
    validator, issue = auth
    now = int(time.time())
    bad_tokens = {
        "garbage": "not-a-jwt",
        "empty": "",
        "expired": issue(iat=now - 7200, exp=now - 3600),
        "wrong audience": issue(aud="someone-else"),
        "wrong issuer": issue(iss="someone-else"),
        "missing tenant": issue(tid=None),
        "missing subject": issue(sub=None),
        "invalid tenant": issue(tid="../evil"),
        "tampered payload": _tamper_payload(issue(), tid="tenant-evil"),
        "alg none": _alg_none(
            sub="user-1", tid="tenant-a", iss="x", aud="y", iat=now, exp=now + 3600
        ),
    }
    messages = set()
    for label, token in bad_tokens.items():
        with pytest.raises(AuthenticationError) as caught:
            await validator.validate(token)
        messages.add(str(caught.value))
        assert label  # keeps parametrisation readable in failures
    assert len(messages) == 1
