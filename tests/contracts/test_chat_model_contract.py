"""Every ChatModel adapter must pass these."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from rag_platform.domain.chat import ChatMessage, ChatRequest
from rag_platform.ports.chat_model import ChatModel
from rag_platform.ports.errors import ModelTimeoutError


def _request(**overrides: object) -> ChatRequest:
    params: dict[str, object] = {
        "messages": [
            ChatMessage(role="system", content="Answer only from the evidence."),
            ChatMessage(role="user", content="Evidence [1]: the sky is blue. Why is it blue?"),
        ]
    }
    params.update(overrides)
    return ChatRequest.model_validate(params)


async def test_info_identifies_the_model(make_chat_model: Callable[..., ChatModel]) -> None:
    info = make_chat_model().info()
    assert info.provider and info.deployment and info.version


async def test_result_reports_the_model_actually_used(
    make_chat_model: Callable[..., ChatModel],
) -> None:
    model = make_chat_model()
    result = await model.complete(_request())
    assert result.model == model.info()
    assert result.text


async def test_output_is_limited_by_max_output_tokens(
    make_chat_model: Callable[..., ChatModel],
) -> None:
    result = await make_chat_model().complete(_request(max_output_tokens=3))
    assert result.output_tokens <= 3
    assert result.finish_reason == "length"


async def test_temperature_zero_is_deterministic(
    make_chat_model: Callable[..., ChatModel],
) -> None:
    model = make_chat_model()
    first = await model.complete(_request(temperature=0.0))
    second = await model.complete(_request(temperature=0.0))
    assert first.text == second.text


async def test_stream_concatenation_equals_complete(
    make_chat_model: Callable[..., ChatModel],
) -> None:
    model = make_chat_model()
    complete = await model.complete(_request())
    streamed = "".join([fragment async for fragment in model.stream(_request())])
    assert streamed == complete.text


async def test_slow_call_raises_model_timeout(make_chat_model: Callable[..., ChatModel]) -> None:
    slow = make_chat_model(delay_s=0.5)
    with pytest.raises(ModelTimeoutError):
        await slow.complete(_request(timeout_s=0.01))


def test_request_without_messages_is_rejected() -> None:
    with pytest.raises(ValueError, match="messages"):
        ChatRequest.model_validate({"messages": []})
