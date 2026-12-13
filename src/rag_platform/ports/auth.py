"""Token validation port."""

from __future__ import annotations

from typing import Protocol

from rag_platform.domain.identity import Principal


class TokenValidator(Protocol):
    async def validate(self, token: str) -> Principal:
        """Return the caller or raise AuthenticationError.

        Contract: issuer, audience, signature, expiry and tenant are all checked, and
        the error never reveals why a token was rejected.
        """
        ...
