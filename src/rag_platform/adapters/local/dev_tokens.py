"""Signed static development tokens (HS256). Never accepted outside the local profile."""

from __future__ import annotations

import time
from collections.abc import Iterable

import jwt
from pydantic import SecretStr, ValidationError

from rag_platform.domain.identity import Principal
from rag_platform.ports.errors import AuthenticationError, ConfigurationError

_MIN_SECRET_BYTES = 32
_REQUIRED_CLAIMS = ["exp", "iat", "sub", "iss", "aud", "tid"]


class DevTokenValidator:
    def __init__(self, *, secret: SecretStr, issuer: str, audience: str, profile: str) -> None:
        if profile != "local":
            raise ConfigurationError("development tokens are only allowed in the local profile")
        if len(secret.get_secret_value().encode()) < _MIN_SECRET_BYTES:
            raise ConfigurationError(f"development token secret must be {_MIN_SECRET_BYTES}+ bytes")
        self._secret = secret
        self._issuer = issuer
        self._audience = audience

    async def validate(self, token: str) -> Principal:
        try:
            claims = jwt.decode(
                token,
                self._secret.get_secret_value(),
                algorithms=["HS256"],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": _REQUIRED_CLAIMS},
            )
            return Principal(
                subject=str(claims["sub"]),
                tenant_id=str(claims["tid"]),
                group_ids=frozenset(map(str, claims.get("groups", []))),
                roles=frozenset(map(str, claims.get("roles", []))),
            )
        except (jwt.InvalidTokenError, ValidationError, TypeError):
            # One generic message: never reveal why a token was rejected.
            raise AuthenticationError("invalid token") from None


def issue_dev_token(
    *,
    secret: SecretStr,
    subject: str,
    tenant_id: str,
    issuer: str,
    audience: str,
    groups: Iterable[str] = (),
    roles: Iterable[str] = (),
    ttl_s: int = 3600,
    now: float | None = None,
) -> str:
    issued_at = int(now if now is not None else time.time())
    claims = {
        "sub": subject,
        "tid": tenant_id,
        "iss": issuer,
        "aud": audience,
        "iat": issued_at,
        "exp": issued_at + ttl_s,
        "groups": list(groups),
        "roles": list(roles),
    }
    return jwt.encode(claims, secret.get_secret_value(), algorithm="HS256")
