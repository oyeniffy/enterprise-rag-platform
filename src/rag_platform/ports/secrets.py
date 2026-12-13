"""Secret access port."""

from __future__ import annotations

from typing import Protocol

from pydantic import SecretStr


class SecretProvider(Protocol):
    async def get(self, name: str) -> SecretStr:
        """Return the secret or raise SecretNotFoundError.

        Contract: names match `^[A-Z][A-Z0-9_]{0,63}$`; values never appear in errors,
        repr output or logs.
        """
        ...
