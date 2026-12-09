"""The queue between the endpoints and the store.

Two versions with the same methods:

MemoryQueue lives inside the service's own process. It needs nothing else
running and loses its contents on restart. Used for tests and quick runs.

RedisQueue keeps batches in a Redis stream. The service and the worker can
then be separate processes, and a restart of either loses nothing.

Delivery is "at least once": if the worker stops after writing a batch but
before confirming it, Redis hands that batch out again. The store is built so
that writing the same batch twice changes nothing (see store.py).
"""

import asyncio
from collections import Counter

import redis.asyncio as redis
from pydantic import TypeAdapter

from app.shapes import Track

TRACK_LIST = TypeAdapter(list[Track])

# One queue entry: the identifier the queue gave it, and the batch it holds.
Entry = tuple[str, list[Track]]


class MemoryQueue:
    def __init__(self, max_batches: int) -> None:
        self._queue: asyncio.Queue = asyncio.Queue(max_batches)
        self._counters: Counter = Counter()
        self._next_id = 0

    async def setup(self) -> None:
        pass

    async def put(self, tracks: list[Track]) -> bool:
        """Add a batch. Returns False if the queue is full."""
        try:
            self._next_id += 1
            self._queue.put_nowait((str(self._next_id), tracks))
        except asyncio.QueueFull:
            return False
        return True

    async def get(self) -> list[Entry]:
        """Wait up to a second for work. Returns an empty list if none came."""
        try:
            return [await asyncio.wait_for(self._queue.get(), timeout=1)]
        except TimeoutError:
            return []

    async def done(self, entry_ids: list[str]) -> None:
        pass

    async def depth(self) -> int:
        return self._queue.qsize()

    async def add(self, counter: str, amount: int) -> None:
        self._counters[counter] += amount

    async def counters(self) -> dict[str, int]:
        return dict(self._counters)

    async def close(self) -> None:
        pass


class RedisQueue:
    GROUP = "store"
    CONSUMER = "worker-1"

    def __init__(self, url: str, max_batches: int, stream: str = "tracks") -> None:
        self._redis = redis.from_url(url)
        self._max_batches = max_batches
        self._stream = stream
        self._counter_key = f"{stream}:counters"
        # After a restart, first collect batches handed out earlier and never confirmed.
        self._recovering = True

    async def setup(self) -> None:
        try:
            await self._redis.xgroup_create(self._stream, self.GROUP, id="0", mkstream=True)
        except redis.ResponseError as error:
            if "BUSYGROUP" not in str(error):  # the group already exists
                raise

    async def put(self, tracks: list[Track]) -> bool:
        """Add a batch. Returns False if the queue is full.

        The length check and the add are two steps, so several senders at once
        can overshoot the limit by a few batches. The limit is there to stop
        unbounded growth, and a small overshoot does not defeat that.
        """
        if await self._redis.xlen(self._stream) >= self._max_batches:
            return False
        await self._redis.xadd(self._stream, {"batch": TRACK_LIST.dump_json(tracks)})
        return True

    async def get(self) -> list[Entry]:
        """Wait up to a second for work. Returns an empty list if none came."""
        if self._recovering:
            # "0" asks for batches this worker was given before and never confirmed.
            entries = await self._read("0")
            if entries:
                return entries
            self._recovering = False
        # ">" asks for batches nobody has been given yet.
        return await self._read(">")

    async def _read(self, start: str) -> list[Entry]:
        reply = await self._redis.xreadgroup(
            self.GROUP, self.CONSUMER, {self._stream: start}, count=20, block=1000
        )
        return [
            (entry_id.decode(), TRACK_LIST.validate_json(fields[b"batch"]))
            for _stream, items in reply or []
            for entry_id, fields in items
        ]

    async def done(self, entry_ids: list[str]) -> None:
        """Confirm batches are safely stored, and remove them from the stream."""
        if entry_ids:
            await self._redis.xack(self._stream, self.GROUP, *entry_ids)
            await self._redis.xdel(self._stream, *entry_ids)

    async def depth(self) -> int:
        return await self._redis.xlen(self._stream)

    async def add(self, counter: str, amount: int) -> None:
        await self._redis.hincrby(self._counter_key, counter, amount)

    async def counters(self) -> dict[str, int]:
        raw = await self._redis.hgetall(self._counter_key)
        return {name.decode(): int(value) for name, value in raw.items()}

    async def close(self) -> None:
        await self._redis.aclose()
