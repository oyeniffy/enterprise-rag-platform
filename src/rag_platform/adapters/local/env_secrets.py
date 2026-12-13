"""Secrets from environment variables (`RAG_SECRET_<NAME>`), for the local profile."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping

from pydantic import SecretStr

from rag_platform.ports.errors import InvalidRequestError, SecretNotFoundError

_NAME = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")


class EnvSecretProvider:
    def __init__(self, env: Mapping[str, str] | None = None, prefix: str = "RAG_SECRET_") -> None:
        self._env = env if env is not None else os.environ
        self._prefix = prefix

    async def get(self, name: str) -> SecretStr:
        if not _NAME.fullmatch(name):
            raise InvalidRequestError("invalid secret name")
        value = self._env.get(f"{self._prefix}{name}")
        if not value:
            raise SecretNotFoundError(f"secret {name} is not configured")
        return SecretStr(value)

    def __repr__(self) -> str:
        return "EnvSecretProvider(<redacted>)"
