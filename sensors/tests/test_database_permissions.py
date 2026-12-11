"""Checks that each part can do what it needs in the database and no more.

These run only when DATABASE_URL is set. Each test makes its own schema and its
own two roles, and removes them afterwards. The connection must be allowed to
make roles, which the default user of a test database is.

The tests do not use Entra ID. They check the permissions themselves, which are
the same statements the setup job runs in Azure.
"""

import asyncio
import os
import uuid
from datetime import UTC, datetime

import asyncpg
import pytest

from app.setup_database import (
    create_tables_and_permissions,
    expected_permissions,
    quoted,
    read_permissions,
)
from app.store import INSERT_POSITIONS, UPSERT_LATEST

DATABASE_URL = os.environ.get("DATABASE_URL", "")

pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL is not set")

NOON = datetime(2026, 12, 8, 12, 0, 0, tzinfo=UTC)
ONE_REPORT = [["a1b2c3"], [NOON], ["aircraft"], [40.0], [-100.0], [9000.0], [200.0], [90.0]]


async def with_roles(check):
    """Run check(connection, schema, roles) in a schema that has just been set up."""
    tag = uuid.uuid4().hex[:12]
    schema = f"test_{tag}"
    # The names have a hyphen, as the names of the identities in Azure do.
    roles = {"ingest": f"test-ingest-{tag}", "worker": f"test-worker-{tag}"}
    connection = await asyncpg.connect(DATABASE_URL)
    await connection.execute(f"CREATE SCHEMA {schema}")
    for role in roles.values():
        await connection.execute(f"CREATE ROLE {quoted(role)}")
    try:
        await create_tables_and_permissions(connection, schema, roles)
        await check(connection, schema, roles)
    finally:
        await connection.execute("RESET ROLE")
        await connection.execute(f"DROP SCHEMA {schema} CASCADE")
        for role in roles.values():
            await connection.execute(f"DROP ROLE {quoted(role)}")
        await connection.close()


async def refused(connection, statement: str, *arguments) -> bool:
    try:
        await connection.execute(statement, *arguments)
    except asyncpg.InsufficientPrivilegeError:
        return True
    return False


def test_permissions_read_back_from_the_database_match_the_design():
    async def check(connection, schema, roles):
        assert await read_permissions(connection, schema, roles) == expected_permissions()

    asyncio.run(with_roles(check))


def test_setup_can_run_twice_with_the_same_result():
    async def check(connection, schema, roles):
        await create_tables_and_permissions(connection, schema, roles)
        assert await read_permissions(connection, schema, roles) == expected_permissions()

    asyncio.run(with_roles(check))


def test_a_permission_given_by_hand_is_removed_by_the_next_setup():
    async def check(connection, schema, roles):
        await connection.execute(f"GRANT DELETE ON positions TO {quoted(roles['ingest'])}")
        assert await read_permissions(connection, schema, roles) != expected_permissions()
        await create_tables_and_permissions(connection, schema, roles)
        assert await read_permissions(connection, schema, roles) == expected_permissions()

    asyncio.run(with_roles(check))


def test_worker_can_store_a_batch_but_cannot_read_history_delete_or_make_tables():
    async def check(connection, schema, roles):
        await connection.execute(f"SET ROLE {quoted(roles['worker'])}")
        # The same two statements the worker runs.
        await connection.execute(INSERT_POSITIONS, *ONE_REPORT)
        await connection.execute(UPSERT_LATEST, *ONE_REPORT)
        assert await refused(connection, "SELECT count(*) FROM positions")
        assert await refused(connection, "DELETE FROM latest_positions")
        assert await refused(connection, "CREATE TABLE other (x int)")

    asyncio.run(with_roles(check))


def test_ingest_can_read_the_newest_reports_and_can_write_nothing():
    async def check(connection, schema, roles):
        await connection.execute(INSERT_POSITIONS, *ONE_REPORT)
        await connection.execute(UPSERT_LATEST, *ONE_REPORT)
        await connection.execute(f"SET ROLE {quoted(roles['ingest'])}")
        assert await connection.fetchval("SELECT count(*) FROM latest_positions") == 1
        assert await refused(connection, INSERT_POSITIONS, *ONE_REPORT)
        assert await refused(connection, UPSERT_LATEST, *ONE_REPORT)
        assert await refused(connection, "SELECT count(*) FROM positions")
        assert await refused(connection, "CREATE TABLE other (x int)")

    asyncio.run(with_roles(check))


def test_a_name_that_could_change_a_statement_is_refused():
    with pytest.raises(ValueError):
        quoted('worker"; DROP TABLE positions; --')
