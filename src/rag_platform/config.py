"""Runtime settings. Secrets are never settings: they come from a SecretProvider."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RAG_", extra="ignore")

    profile: Literal["local", "azure"] = "local"
    environment: str = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    data_dir: Path = Path("data")
    embedding_dimension: int = Field(default=256, ge=8, le=4096)
    auth_issuer: str = "rag-platform-dev"
    auth_audience: str = "rag-platform-api"
