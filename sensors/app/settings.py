"""Settings, read once at start-up from the environment."""

import os
from dataclasses import dataclass

from app.queueing import MemoryQueue, RedisQueue
from app.store import MemoryStore, PostgresStore


@dataclass
class Settings:
    # How many batches may wait for the store before new ones are refused.
    queue_max_batches: int = 200
    # Pretend each batch takes this long to store. Used to test a slow store.
    store_delay_ms: float = 0.0
    # Where Redis and PostgreSQL are. Leave both empty to keep everything in memory.
    redis_url: str = ""
    database_url: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            queue_max_batches=int(os.environ.get("QUEUE_MAX_BATCHES", "200")),
            store_delay_ms=float(os.environ.get("STORE_DELAY_MS", "0")),
            redis_url=os.environ.get("REDIS_URL", ""),
            database_url=os.environ.get("DATABASE_URL", ""),
        )

    @property
    def in_memory(self) -> bool:
        if bool(self.redis_url) != bool(self.database_url):
            raise ValueError("Set both REDIS_URL and DATABASE_URL, or neither.")
        return not self.redis_url

    def build(self) -> tuple[MemoryQueue | RedisQueue, MemoryStore | PostgresStore]:
        if self.in_memory:
            return MemoryQueue(self.queue_max_batches), MemoryStore()
        return (
            RedisQueue(self.redis_url, self.queue_max_batches),
            PostgresStore(self.database_url),
        )
