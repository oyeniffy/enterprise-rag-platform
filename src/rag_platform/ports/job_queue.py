"""Work queue port with at-least-once delivery."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field


class Job(BaseModel):
    model_config = ConfigDict(frozen=True)

    job_id: str
    kind: str = Field(min_length=1)
    payload: dict[str, str]
    idempotency_key: str = Field(min_length=1)
    attempts: int = Field(default=0, ge=0)


class JobQueue(Protocol):
    async def enqueue(self, kind: str, payload: dict[str, str], idempotency_key: str) -> Job:
        """Enqueuing the same idempotency key again returns the existing job."""
        ...

    async def lease(self, visibility_timeout_s: float) -> Job | None:
        """Hand out the oldest ready job and hide it for the timeout. A job whose lease
        expires is delivered again (at-least-once), so handlers must be idempotent."""
        ...

    async def ack(self, job_id: str) -> None:
        """Mark done. Acknowledging an unknown or finished job is a no-op."""
        ...

    async def nack(self, job_id: str, reason: str, retry_after_s: float = 0.0) -> None:
        """Make the job ready again after `retry_after_s`; dead-letter it after too many
        attempts."""
        ...

    async def dead_letters(self) -> list[Job]: ...
