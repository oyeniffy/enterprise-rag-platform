"""Chat model request and result types."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatMessage(BaseModel):
    model_config = ConfigDict(frozen=True)

    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class ChatRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    messages: list[ChatMessage] = Field(min_length=1)
    max_output_tokens: int = Field(default=350, ge=1, le=4096)
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    timeout_s: float = Field(default=30.0, gt=0)


class ModelInfo(BaseModel):
    """Identifies the exact model so every run and evaluation can record it."""

    model_config = ConfigDict(frozen=True)

    provider: str = Field(min_length=1)
    deployment: str = Field(min_length=1)
    version: str = Field(min_length=1)


class ChatResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    model: ModelInfo
    finish_reason: Literal["stop", "length"]
