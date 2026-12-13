"""Chat model port."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol

from rag_platform.domain.chat import ChatRequest, ChatResult, ModelInfo


class ChatModel(Protocol):
    def info(self) -> ModelInfo: ...

    async def complete(self, request: ChatRequest) -> ChatResult:
        """Contract: honours max_output_tokens, raises ModelTimeoutError on timeout,
        and reports the model identity it actually used."""
        ...

    def stream(self, request: ChatRequest) -> AsyncIterator[str]:
        """Yield text fragments whose concatenation equals `complete(request).text`."""
        ...
