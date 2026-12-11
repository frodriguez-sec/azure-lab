"""Checks of the sign-in choice. The Entra ID side is replaced by a stand-in,
so these need no Azure. The last two need a PostgreSQL to connect to."""

import asyncio
import os
import uuid
from collections import namedtuple

import asyncpg
import pytest

from app.entra import POSTGRESQL_SCOPE, EntraToken
from app.settings import Settings
from app.store import PostgresStore

DATABASE_URL = os.environ.get("DATABASE_URL", "")
needs_database = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL is not set")

Token = namedtuple("Token", "token")


class StandInCredential:
    def __init__(self) -> None:
        self.asked_for: list[str] = []
        self.closed = False

    async def get_token(self, scope: str) -> Token:
        self.asked_for.append(scope)
        return Token(f"token-{len(self.asked_for)}")

    async def close(self) -> None:
        self.closed = True


def test_token_is_requested_for_postgresql_each_time_it_is_needed():
    async def check():
        credential = StandInCredential()
        password = EntraToken(credential)
        assert await password() == "token-1"
        assert await password() == "token-2"
        assert credential.asked_for == [POSTGRESQL_SCOPE, POSTGRESQL_SCOPE]
        await password.close()
        assert credential.closed

    asyncio.run(check())


def test_unknown_sign_in_choice_is_refused():
    settings = Settings(redis_url="redis://x", database_url="postgresql://x", database_sign_in="x")
    with pytest.raises(ValueError):
        settings.build()


@needs_database
def test_store_asks_for_a_token_when_it_connects_and_closes_the_credential():
    async def check():
        credential = StandInCredential()
        store = PostgresStore(DATABASE_URL, password=EntraToken(credential))
        await store.setup()
        assert credential.asked_for == [POSTGRESQL_SCOPE]
        await store.close()
        assert credential.closed

    asyncio.run(check())


@needs_database
def test_store_told_not_to_make_tables_makes_none():
    async def check():
        schema = f"test_{uuid.uuid4().hex}"
        admin = await asyncpg.connect(DATABASE_URL)
        await admin.execute(f"CREATE SCHEMA {schema}")
        store = PostgresStore(DATABASE_URL, schema, create_tables=False)
        try:
            await store.setup()
            tables = await admin.fetchval(
                "SELECT count(*) FROM information_schema.tables WHERE table_schema = $1", schema
            )
            assert tables == 0
        finally:
            await store.close()
            await admin.execute(f"DROP SCHEMA {schema} CASCADE")
            await admin.close()

    asyncio.run(check())
