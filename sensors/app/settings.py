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
    # How to sign in to PostgreSQL.
    #   password  the address holds the password, or the database asks for none
    #   entra     no password exists: present a token from Entra ID (in Azure)
    database_sign_in: str = "password"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            queue_max_batches=int(os.environ.get("QUEUE_MAX_BATCHES", "200")),
            store_delay_ms=float(os.environ.get("STORE_DELAY_MS", "0")),
            redis_url=os.environ.get("REDIS_URL", ""),
            database_url=os.environ.get("DATABASE_URL", ""),
            database_sign_in=os.environ.get("DATABASE_SIGN_IN", "password"),
        )

    @property
    def in_memory(self) -> bool:
        if bool(self.redis_url) != bool(self.database_url):
            raise ValueError("Set both REDIS_URL and DATABASE_URL, or neither.")
        return not self.redis_url

    def build(self) -> tuple[MemoryQueue | RedisQueue, MemoryStore | PostgresStore]:
        if self.in_memory:
            return MemoryQueue(self.queue_max_batches), MemoryStore()
        return RedisQueue(self.redis_url, self.queue_max_batches), self.build_store()

    def build_store(self) -> PostgresStore:
        if self.database_sign_in == "password":
            return PostgresStore(self.database_url)
        if self.database_sign_in == "entra":
            # Imported here so the Azure packages load only when they are used.
            from app.entra import EntraToken

            # With a token, this role has only the permissions the setup job
            # gave it. It may not make tables, so it does not try.
            return PostgresStore(self.database_url, password=EntraToken(), create_tables=False)
        raise ValueError("DATABASE_SIGN_IN must be 'password' or 'entra'.")
