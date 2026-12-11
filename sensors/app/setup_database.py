"""One-time setup of the database. In Azure it runs as a job:

    python -m app.setup_database

The job has its own identity, the setup identity. It is the only identity that
administers the database, and nothing else uses it. The job does three things:

  1. Makes one database role for the ingest service and one for the worker.
     Each role is tied to the managed identity of that part.
  2. Makes the tables and gives each role only the permissions it needs.
  3. Reads the permissions back from the database and stops with an error if
     they are not exactly the ones in PERMISSIONS below.

It is safe to run again. Every step leaves the same result the second time.
"""

import asyncio
import os
import re

import asyncpg

from app.store import CREATE_TABLES

# The whole permission design, in one place. Anything not listed is refused.
#   ingest  answers GET /tracks/latest and GET /stats. It reads the newest
#           report per object and writes nothing.
#   worker  writes reports. It must read latest_positions because the upsert
#           compares the stored time with the new one. It cannot read history.
PERMISSIONS = {
    "ingest": {"positions": set(), "latest_positions": {"SELECT"}},
    "worker": {"positions": {"INSERT"}, "latest_positions": {"INSERT", "SELECT", "UPDATE"}},
}

EVERY_TABLE_PERMISSION = (
    "SELECT",
    "INSERT",
    "UPDATE",
    "DELETE",
    "TRUNCATE",
    "REFERENCES",
    "TRIGGER",
)


def quoted(name: str) -> str:
    """A role or schema name, safe to place in a statement."""
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,62}", name):
        raise ValueError(f"Not a usable name: {name!r}")
    return f'"{name}"'


async def create_entra_roles(connection, object_ids: dict[str, str]) -> None:
    """Make a database role for each managed identity. Azure only.

    object_ids maps a role name to the object ID of its identity in Entra ID.
    The database accepts a token for that role only from that identity.
    """
    for role, object_id in object_ids.items():
        quoted(role)  # refuse an odd name before it reaches the database
        if await connection.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", role):
            continue
        # Arguments: role name, object ID, kind of identity, administrator, MFA.
        await connection.execute(
            "SELECT * FROM pg_catalog.pgaadauth_create_principal_with_oid"
            "($1, $2, 'service', false, false)",
            role,
            object_id,
        )


async def create_tables_and_permissions(connection, schema: str, roles: dict[str, str]) -> None:
    """Make the tables, then set each role's permissions to exactly PERMISSIONS.

    roles maps "ingest" and "worker" to the names of their database roles.
    """
    await connection.execute(f"SET search_path TO {quoted(schema)}")
    await connection.execute(CREATE_TABLES)
    for part, tables in PERMISSIONS.items():
        role = quoted(roles[part])
        await connection.execute(f"GRANT USAGE ON SCHEMA {quoted(schema)} TO {role}")
        for table, permissions in tables.items():
            # Remove first, so a permission taken out of PERMISSIONS is taken
            # out of the database on the next run.
            await connection.execute(f"REVOKE ALL ON {table} FROM {role}")
            if permissions:
                wanted = ", ".join(sorted(permissions))
                await connection.execute(f"GRANT {wanted} ON {table} TO {role}")


async def read_permissions(connection, schema: str, roles: dict[str, str]) -> dict:
    """What each role can do, as the database reports it.

    This asks about effective permissions. A permission that reaches the role
    some other way, for example one given to every role, is included.
    """
    found = {}
    for part, tables in PERMISSIONS.items():
        role = roles[part]
        found[part] = {
            table: {
                permission
                for permission in EVERY_TABLE_PERMISSION
                if await connection.fetchval(
                    "SELECT has_table_privilege($1, $2, $3)",
                    role,
                    f"{quoted(schema)}.{table}",
                    permission,
                )
            }
            for table in tables
        }
        found[part]["may make tables"] = await connection.fetchval(
            "SELECT has_schema_privilege($1, $2, 'CREATE')", role, schema
        )
    return found


def expected_permissions() -> dict:
    return {part: {**tables, "may make tables": False} for part, tables in PERMISSIONS.items()}


def report(found: dict) -> str:
    lines = []
    for part, items in found.items():
        for item, value in items.items():
            if isinstance(value, bool):
                shown = "yes" if value else "no"
            else:
                shown = ", ".join(sorted(value)) or "none"
            lines.append(f"{part:8} {item:18} {shown}")
    return "\n".join(lines)


async def main() -> None:
    url = os.environ["DATABASE_URL"]
    schema = os.environ.get("DATABASE_SCHEMA", "public")
    roles = {"ingest": os.environ["INGEST_ROLE"], "worker": os.environ["WORKER_ROLE"]}

    password = None
    if os.environ.get("DATABASE_SIGN_IN", "password") == "entra":
        from app.entra import EntraToken

        password = EntraToken()
        # Roles are made from the "postgres" database, which every server has.
        admin = await asyncpg.connect(url, database="postgres", password=password)
        try:
            await create_entra_roles(
                admin,
                {
                    roles["ingest"]: os.environ["INGEST_OBJECT_ID"],
                    roles["worker"]: os.environ["WORKER_OBJECT_ID"],
                },
            )
        finally:
            await admin.close()

    connection = await asyncpg.connect(url, password=password)
    try:
        await create_tables_and_permissions(connection, schema, roles)
        found = await read_permissions(connection, schema, roles)
    finally:
        await connection.close()
        if password:
            await password.close()

    print("Permissions read back from the database:")
    print(report(found))
    if found != expected_permissions():
        print("\nExpected:")
        print(report(expected_permissions()))
        raise SystemExit("The permissions are not the ones in PERMISSIONS. Setup failed.")
    print("\nSetup complete. The permissions match the design.")


if __name__ == "__main__":
    asyncio.run(main())
