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
    expected_owners,
    expected_permissions,
    quoted,
    read_owners,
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
    owner = f"test-owner-{tag}"
    connection = await asyncpg.connect(DATABASE_URL)
    await connection.execute(f"CREATE SCHEMA {schema}")
    for role in roles.values():
        await connection.execute(f"CREATE ROLE {quoted(role)}")
    try:
        await create_tables_and_permissions(connection, schema, roles, owner)
        await check(connection, schema, {**roles, "owner": owner})
    finally:
        await connection.execute("RESET ROLE")
        await connection.execute(f"DROP SCHEMA {schema} CASCADE")
        for role in [*roles.values(), owner]:
            await connection.execute(f"DROP ROLE IF EXISTS {quoted(role)}")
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
        await create_tables_and_permissions(connection, schema, roles, roles["owner"])
        assert await read_permissions(connection, schema, roles) == expected_permissions()

    asyncio.run(with_roles(check))


def test_a_permission_given_by_hand_is_removed_by_the_next_setup():
    async def check(connection, schema, roles):
        await connection.execute(f"GRANT DELETE ON positions TO {quoted(roles['ingest'])}")
        assert await read_permissions(connection, schema, roles) != expected_permissions()
        await create_tables_and_permissions(connection, schema, roles, roles["owner"])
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


def test_tables_belong_to_an_owner_role_that_cannot_sign_in():
    async def check(connection, schema, roles):
        assert await read_owners(connection, schema) == expected_owners(roles["owner"])

    asyncio.run(with_roles(check))


def test_tables_made_by_an_earlier_setup_are_given_to_the_owner_role():
    async def check(connection, schema, roles):
        me = await connection.fetchval("SELECT current_user")
        for table in ("positions", "latest_positions"):
            await connection.execute(f"ALTER TABLE {table} OWNER TO {quoted(me)}")
        assert await read_owners(connection, schema) != expected_owners(roles["owner"])
        await create_tables_and_permissions(connection, schema, roles, roles["owner"])
        assert await read_owners(connection, schema) == expected_owners(roles["owner"])
        assert await read_permissions(connection, schema, roles) == expected_permissions()

    asyncio.run(with_roles(check))


def test_the_role_that_ran_setup_can_be_removed_afterwards():
    """The fault this guards against: the setup role owned the tables, and
    PostgreSQL then refused to remove it.

    The setup role here is an ordinary role that may make roles. It reaches the
    schema through a group role that owns it, as an administrator does in Azure.
    """

    async def run():
        tag = uuid.uuid4().hex[:12]
        schema = f"test_{tag}"
        names = {
            "group": f"test-admins-{tag}",
            "setup": f"test-setup-{tag}",
            "ingest": f"test-ingest-{tag}",
            "worker": f"test-worker-{tag}",
            "owner": f"test-owner-{tag}",
        }
        password = uuid.uuid4().hex
        admin = await asyncpg.connect(DATABASE_URL)
        await admin.execute(f"CREATE ROLE {quoted(names['group'])} NOLOGIN")
        await admin.execute(
            f"CREATE ROLE {quoted(names['setup'])} LOGIN CREATEROLE PASSWORD '{password}'"
            f" IN ROLE {quoted(names['group'])}"
        )
        await admin.execute(f"CREATE SCHEMA {schema} AUTHORIZATION {quoted(names['group'])}")
        try:
            setup = await asyncpg.connect(DATABASE_URL, user=names["setup"], password=password)
            try:
                roles = {"ingest": names["ingest"], "worker": names["worker"]}
                for role in roles.values():
                    await setup.execute(f"CREATE ROLE {quoted(role)}")
                await create_tables_and_permissions(setup, schema, roles, names["owner"])
                assert await read_permissions(setup, schema, roles) == expected_permissions()
                assert await read_owners(setup, schema) == expected_owners(names["owner"])
                # In an ordinary session the setup role cannot read the tables.
                assert await refused(setup, f"SELECT count(*) FROM {schema}.positions")
            finally:
                await setup.close()
            await admin.execute(f"DROP ROLE {quoted(names['setup'])}")
            assert not await admin.fetchval(
                "SELECT 1 FROM pg_roles WHERE rolname = $1", names["setup"]
            )
            # The tables and the permissions are still there.
            assert await read_permissions(admin, schema, roles) == expected_permissions()
        finally:
            await admin.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            for name in ("setup", "ingest", "worker", "owner", "group"):
                await admin.execute(f"DROP ROLE IF EXISTS {quoted(names[name])}")
            await admin.close()

    asyncio.run(run())


def test_a_name_that_could_change_a_statement_is_refused():
    with pytest.raises(ValueError):
        quoted('worker"; DROP TABLE positions; --')
