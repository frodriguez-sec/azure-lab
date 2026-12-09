"""Checks against a real Redis and a real PostgreSQL.

These run only when REDIS_URL and DATABASE_URL are set. Each test uses its own
stream name and its own database schema, and removes them afterwards, so
nothing else in the database is touched.
"""

import asyncio
import os
import uuid
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
import redis.asyncio as redis

from app.queueing import RedisQueue
from app.shapes import Track
from app.store import PostgresStore

REDIS_URL = os.environ.get("REDIS_URL", "")
DATABASE_URL = os.environ.get("DATABASE_URL", "")

pytestmark = pytest.mark.skipif(
    not (REDIS_URL and DATABASE_URL), reason="REDIS_URL and DATABASE_URL are not set"
)

NOON = datetime(2026, 12, 8, 12, 0, 0, tzinfo=UTC)


def track(track_id: str = "a1b2c3", seconds: int = 0, lat: float = 40.0) -> Track:
    return Track(
        track_id=track_id,
        source="aircraft",
        observed_at=NOON + timedelta(seconds=seconds),
        lat=lat,
        lon=-100.0,
        altitude_m=9000.0,
        speed_mps=200.0,
        heading_deg=90.0,
    )


async def with_queue(check, max_batches: int = 100):
    stream = f"test-{uuid.uuid4().hex}"
    queue = RedisQueue(REDIS_URL, max_batches, stream)
    await queue.setup()
    try:
        await check(queue, stream)
    finally:
        await queue.close()
        cleanup = redis.from_url(REDIS_URL)
        await cleanup.delete(stream, f"{stream}:counters")
        await cleanup.aclose()


async def with_store(check):
    schema = f"test_{uuid.uuid4().hex}"
    admin = await asyncpg.connect(DATABASE_URL)
    await admin.execute(f"CREATE SCHEMA {schema}")
    store = PostgresStore(DATABASE_URL, schema)
    await store.setup()
    try:
        await check(store)
    finally:
        await store.close()
        await admin.execute(f"DROP SCHEMA {schema} CASCADE")
        await admin.close()


def test_queue_hands_back_what_was_put_in_and_empties_when_confirmed():
    async def check(queue, _stream):
        assert await queue.put([track()])
        entries = await queue.get()
        assert [batch[0].track_id for _id, batch in entries] == ["a1b2c3"]
        assert await queue.depth() == 1  # still held until confirmed
        await queue.done([entry_id for entry_id, _batch in entries])
        assert await queue.depth() == 0

    asyncio.run(with_queue(check))


def test_full_queue_refuses_a_batch():
    async def check(queue, _stream):
        assert await queue.put([track()])
        assert await queue.put([track()])
        assert not await queue.put([track()])

    asyncio.run(with_queue(check, max_batches=2))


def test_batch_not_confirmed_is_handed_out_again_after_a_restart():
    async def check(queue, stream):
        await queue.put([track()])
        first = await queue.get()  # taken, then the worker "crashes" before confirming
        restarted = RedisQueue(REDIS_URL, 100, stream)
        again = await restarted.get()
        await restarted.close()
        assert [entry_id for entry_id, _ in again] == [entry_id for entry_id, _ in first]

    asyncio.run(with_queue(check))


def test_writing_the_same_batch_twice_stores_it_once():
    async def check(store):
        batch = [track(seconds=0), track(seconds=1), track("d4e5f6")]
        await store.write(batch)
        await store.write(batch)
        assert await store.count_positions() == 3
        assert await store.count_objects() == 2

    asyncio.run(with_store(check))


def test_an_older_report_never_replaces_a_newer_one():
    async def check(store):
        await store.write([track(seconds=10, lat=40.5)])
        await store.write([track(seconds=0, lat=40.0)])
        latest = await store.latest(source=None, limit=10)
        assert [t.lat for t in latest] == [40.5]
        assert await store.count_positions() == 2  # both are kept as history

    asyncio.run(with_store(check))


def test_latest_can_be_filtered_by_source():
    async def check(store):
        drone = track("SIM000000001").model_copy(update={"source": "drone"})
        await store.write([track(), drone])
        assert [t.track_id for t in await store.latest("drone", 10)] == ["SIM000000001"]

    asyncio.run(with_store(check))
