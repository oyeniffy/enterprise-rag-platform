"""In-memory queue with at-least-once delivery, visibility timeouts and dead-lettering."""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from rag_platform.ports.job_queue import Job


@dataclass
class _Entry:
    job: Job
    visible_at: float
    state: str = "ready"  # ready | done | dead


class InMemoryJobQueue:
    def __init__(
        self, *, max_attempts: int = 5, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._max_attempts = max_attempts
        self._clock = clock
        self._entries: dict[str, _Entry] = {}
        self._by_key: dict[str, str] = {}
        self._lock = asyncio.Lock()

    async def enqueue(self, kind: str, payload: dict[str, str], idempotency_key: str) -> Job:
        async with self._lock:
            existing_id = self._by_key.get(idempotency_key)
            if existing_id is not None:
                return self._entries[existing_id].job
            job = Job(
                job_id=uuid.uuid4().hex,
                kind=kind,
                payload=dict(payload),
                idempotency_key=idempotency_key,
            )
            self._entries[job.job_id] = _Entry(job=job, visible_at=self._clock())
            self._by_key[idempotency_key] = job.job_id
            return job

    def _sweep(self, now: float) -> None:
        for entry in self._entries.values():
            if (
                entry.state == "ready"
                and entry.visible_at <= now
                and entry.job.attempts >= self._max_attempts
            ):
                entry.state = "dead"

    async def lease(self, visibility_timeout_s: float) -> Job | None:
        async with self._lock:
            now = self._clock()
            self._sweep(now)
            for entry in self._entries.values():
                if entry.state != "ready" or entry.visible_at > now:
                    continue
                entry.job = entry.job.model_copy(update={"attempts": entry.job.attempts + 1})
                entry.visible_at = now + visibility_timeout_s
                return entry.job
            return None

    async def ack(self, job_id: str) -> None:
        async with self._lock:
            entry = self._entries.get(job_id)
            if entry is not None and entry.state == "ready":
                entry.state = "done"

    async def nack(self, job_id: str, reason: str, retry_after_s: float = 0.0) -> None:
        async with self._lock:
            entry = self._entries.get(job_id)
            if entry is None or entry.state != "ready":
                return
            entry.visible_at = self._clock() + max(0.0, retry_after_s)
            if entry.job.attempts >= self._max_attempts:
                entry.state = "dead"

    async def dead_letters(self) -> list[Job]:
        async with self._lock:
            self._sweep(self._clock())
            return [entry.job for entry in self._entries.values() if entry.state == "dead"]
