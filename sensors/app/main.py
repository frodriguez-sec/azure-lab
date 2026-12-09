"""Ingest service for position reports from aircraft and drones.

The purpose is to emulate a real-time sensor feed and find where the service
bends under load. Senders post batches. The service checks each batch, converts
it to one internal shape, places it on a queue with a fixed limit and answers
straight away. A worker takes batches off the queue and writes them to the
store.

When the store is slow, the queue fills. Once it is full the service answers
503 so senders slow down. It never accepts work it cannot hold.

It runs two ways, chosen by settings.py:
  in memory            one process, nothing else needed
  Redis + PostgreSQL   the queue and the store live outside the process, and
                       the worker runs separately (python -m app.worker)
"""

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from typing import Literal

from fastapi import FastAPI, HTTPException

from app import worker
from app.settings import Settings
from app.shapes import AircraftDocument, DroneBatch, Track, aircraft_to_tracks, drones_to_tracks


async def enqueue(queue, tracks: list[Track], skipped: int) -> dict:
    """Queue one converted batch, or refuse it if the queue is full."""
    if skipped:
        await queue.add("skipped", skipped)
    if tracks:
        if not await queue.put(tracks):
            await queue.add("refused", len(tracks))
            raise HTTPException(
                status_code=503,
                detail="Queue is full. Send again shortly.",
                headers={"Retry-After": "1"},
            )
        await queue.add("received", len(tracks))
    return {"accepted": len(tracks), "skipped_no_position": skipped}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        queue, store = settings.build()
        await queue.setup()
        await store.setup()
        app.state.queue, app.state.store = queue, store
        # In memory, the worker has to live in this process to reach the queue.
        task = None
        if settings.in_memory:
            task = asyncio.create_task(worker.run(queue, store, settings.store_delay_ms))
        yield
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        await queue.close()
        await store.close()

    app = FastAPI(title="Track ingest", lifespan=lifespan)

    @app.post("/aircraft", status_code=202)
    async def post_aircraft(document: AircraftDocument) -> dict:
        tracks, skipped = aircraft_to_tracks(document)
        return await enqueue(app.state.queue, tracks, skipped)

    @app.post("/drones", status_code=202)
    async def post_drones(batch: DroneBatch) -> dict:
        tracks, skipped = drones_to_tracks(batch, received_at=datetime.now(UTC))
        return await enqueue(app.state.queue, tracks, skipped)

    @app.get("/tracks/latest")
    async def latest_tracks(
        source: Literal["aircraft", "drone"] | None = None, limit: int = 100
    ) -> list[Track]:
        return await app.state.store.latest(source, max(1, min(limit, 1000)))

    @app.get("/stats")
    async def stats() -> dict:
        counters = await app.state.queue.counters()
        return {
            "received": counters.get("received", 0),
            "skipped_no_position": counters.get("skipped", 0),
            "refused": counters.get("refused", 0),
            "stored": counters.get("stored", 0),
            "queue_depth_batches": await app.state.queue.depth(),
            "queue_max_batches": settings.queue_max_batches,
            "objects_tracked": await app.state.store.count_objects(),
            "mode": "memory" if settings.in_memory else "redis+postgresql",
        }

    @app.get("/healthz")
    async def healthz() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
