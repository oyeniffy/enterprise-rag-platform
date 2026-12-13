"""Deterministic chat model for unit tests, CI and the mock profile.

It cites the first evidence marker (`[1]`, `[2]`...) found in the prompt, which lets the
whole RAG pipeline run end to end without a real model. It says nothing about answer
quality.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator

from rag_platform.domain.chat import ChatRequest, ChatResult, ModelInfo
from rag_platform.ports.errors import ModelTimeoutError

_MARKER = re.compile(r"\[(\d+)\]")


class MockChatModel:
    def __init__(
        self, *, delay_s: float = 0.0, deployment: str = "mock-chat", version: str = "1"
    ) -> None:
        self._delay_s = delay_s
        self._info = ModelInfo(provider="local", deployment=deployment, version=version)

    def info(self) -> ModelInfo:
        return self._info

    async def _generate(self, request: ChatRequest) -> tuple[list[str], int, bool]:
        try:
            await asyncio.wait_for(asyncio.sleep(self._delay_s), timeout=request.timeout_s)
        except TimeoutError as exc:
            raise ModelTimeoutError("model call exceeded its timeout") from exc
        prompt = "\n".join(message.content for message in request.messages)
        markers = _MARKER.findall(prompt)
        if markers:
            text = f"Mock answer based on the provided evidence [{markers[0]}]."
        else:
            text = "Mock answer: no evidence markers were provided."
        words = text.split()
        truncated = len(words) > request.max_output_tokens
        return words[: request.max_output_tokens], len(prompt.split()), truncated

    async def complete(self, request: ChatRequest) -> ChatResult:
        words, input_tokens, truncated = await self._generate(request)
        return ChatResult(
            text=" ".join(words),
            input_tokens=input_tokens,
            output_tokens=len(words),
            model=self._info,
            finish_reason="length" if truncated else "stop",
        )

    async def stream(self, request: ChatRequest) -> AsyncIterator[str]:
        words, _, _ = await self._generate(request)
        for position, word in enumerate(words):
            yield word if position == 0 else f" {word}"
