"""Every JobQueue adapter must pass these: at-least-once delivery with dead-lettering."""

from __future__ import annotations

from collections.abc import Callable

from rag_platform.ports.job_queue import JobQueue
from tests.contracts.conftest import FakeClock

MakeQueue = Callable[..., JobQueue]


async def test_enqueue_is_idempotent_by_key(make_queue: MakeQueue) -> None:
    queue = make_queue()
    first = await queue.enqueue("ingest", {"document_id": "d1"}, "key-1")
    second = await queue.enqueue("ingest", {"document_id": "d1"}, "key-1")
    assert first.job_id == second.job_id


async def test_lease_hides_the_job(make_queue: MakeQueue) -> None:
    queue = make_queue()
    await queue.enqueue("ingest", {}, "key-1")
    leased = await queue.lease(30)
    assert leased is not None and leased.attempts == 1
    assert await queue.lease(30) is None


async def test_expired_lease_is_delivered_again(make_queue: MakeQueue, clock: FakeClock) -> None:
    queue = make_queue()
    await queue.enqueue("ingest", {}, "key-1")
    first = await queue.lease(10)
    clock.advance(11)
    second = await queue.lease(10)
    assert first is not None and second is not None
    assert second.job_id == first.job_id
    assert second.attempts == 2


async def test_ack_finishes_the_job(make_queue: MakeQueue, clock: FakeClock) -> None:
    queue = make_queue()
    await queue.enqueue("ingest", {}, "key-1")
    job = await queue.lease(10)
    assert job is not None
    await queue.ack(job.job_id)
    clock.advance(60)
    assert await queue.lease(10) is None


async def test_ack_of_unknown_or_finished_jobs_is_a_no_op(make_queue: MakeQueue) -> None:
    queue = make_queue()
    await queue.ack("never-existed")
    await queue.enqueue("ingest", {}, "key-1")
    job = await queue.lease(10)
    assert job is not None
    await queue.ack(job.job_id)
    await queue.ack(job.job_id)


async def test_nack_makes_the_job_available_immediately(make_queue: MakeQueue) -> None:
    queue = make_queue()
    await queue.enqueue("ingest", {}, "key-1")
    job = await queue.lease(300)
    assert job is not None
    await queue.nack(job.job_id, "transient failure")
    again = await queue.lease(300)
    assert again is not None and again.attempts == 2


async def test_jobs_are_delivered_oldest_first(make_queue: MakeQueue) -> None:
    queue = make_queue()
    for number in range(3):
        await queue.enqueue("ingest", {"n": str(number)}, f"key-{number}")
    order = []
    for _ in range(3):
        job = await queue.lease(30)
        assert job is not None
        order.append(job.payload["n"])
    assert order == ["0", "1", "2"]


async def test_repeated_nacks_dead_letter_the_job(make_queue: MakeQueue) -> None:
    queue = make_queue(max_attempts=3)
    await queue.enqueue("ingest", {}, "key-1")
    for _ in range(3):
        job = await queue.lease(30)
        assert job is not None
        await queue.nack(job.job_id, "always failing")
    assert await queue.lease(30) is None
    dead = await queue.dead_letters()
    assert [item.idempotency_key for item in dead] == ["key-1"]


async def test_repeated_lease_expiry_dead_letters_the_job(
    make_queue: MakeQueue, clock: FakeClock
) -> None:
    queue = make_queue(max_attempts=2)
    await queue.enqueue("ingest", {}, "key-1")
    for _ in range(2):
        assert await queue.lease(10) is not None
        clock.advance(11)
    assert await queue.lease(10) is None
    assert len(await queue.dead_letters()) == 1


async def test_nack_with_a_delay_hides_the_job_until_it_passes(
    make_queue: MakeQueue, clock: FakeClock
) -> None:
    queue = make_queue()
    await queue.enqueue("ingest", {}, "key-1")
    job = await queue.lease(300)
    assert job is not None
    await queue.nack(job.job_id, "throttled", retry_after_s=30)
    assert await queue.lease(300) is None
    clock.advance(29)
    assert await queue.lease(300) is None
    clock.advance(2)
    again = await queue.lease(300)
    assert again is not None and again.attempts == 2
