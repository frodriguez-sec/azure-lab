"""The worker: takes batches off the queue and writes them to the store.

With Redis and PostgreSQL it runs as its own process, apart from the service:

    python -m app.worker

A batch is confirmed to the queue only after the store has it. If the worker
stops in between, the queue hands the batch out again and the store ignores
the repeat.
"""

import asyncio

from app.settings import Settings


async def run(queue, store, store_delay_ms: float = 0.0) -> None:
    while True:
        entries = await queue.get()
        if not entries:
            continue
        tracks = [track for _entry_id, batch in entries for track in batch]
        if store_delay_ms:
            await asyncio.sleep(store_delay_ms * len(entries) / 1000)
        await store.write(tracks)
        await queue.done([entry_id for entry_id, _batch in entries])
        await queue.add("stored", len(tracks))


async def main() -> None:
    settings = Settings.from_env()
    if settings.in_memory:
        raise SystemExit("Nothing to do: with no REDIS_URL the service runs its own worker.")
    queue, store = settings.build()
    await queue.setup()
    await store.setup()
    print("worker started")
    await run(queue, store, settings.store_delay_ms)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        # Ctrl-C. A batch in progress was not confirmed, so the queue gives it out again.
        print("worker stopped")
