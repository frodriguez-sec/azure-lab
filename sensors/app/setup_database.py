"""One-time setup of the database. In Azure it runs as a job:

    python -m app.setup_database

The job has its own identity, the setup identity. It is the only identity that
administers the database, and nothing else uses it. The job does three things:

  1. Makes one database role for the ingest service and one for the worker.
     Each role is tied to the managed identity of that part.
  2. Makes the tables and gives each role only the permissions it needs.
     The tables belong to an owner role that cannot sign in. The setup
     identity makes them as that role, so it owns nothing in the database
     and can be removed afterwards.
  3. Reads the permissions and the owner back from the database and stops
     with an error if they are not exactly the ones in this file.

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

# The role that owns the tables. Nothing signs in as it. If the setup identity
# owned the tables, PostgreSQL would refuse to remove that identity's role.
OWNER_ROLE = "sensors_owner"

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


async def create_tables_and_permissions(
    connection, schema: str, roles: dict[str, str], owner: str = OWNER_ROLE
) -> None:
    """Make the tables, then set each role's permissions to exactly PERMISSIONS.

    roles maps "ingest" and "worker" to the names of their database roles.
    owner is the name of the role that owns the tables.
    """
    in_schema = quoted(schema)
    as_owner = quoted(owner)
    if not await connection.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", owner):
        await connection.execute(f"CREATE ROLE {as_owner} NOLOGIN")
    # The connected role may act as the owner. It does not inherit the owner's
    # permissions, so it cannot read the tables in an ordinary session.
    await connection.execute(f"GRANT {as_owner} TO CURRENT_USER WITH SET TRUE, INHERIT FALSE")
    # The owner may make tables only while this function runs.
    await connection.execute(f"GRANT USAGE, CREATE ON SCHEMA {in_schema} TO {as_owner}")
    for part in PERMISSIONS:
        await connection.execute(f"GRANT USAGE ON SCHEMA {in_schema} TO {quoted(roles[part])}")
    await connection.execute(f"SET search_path TO {in_schema}")
    # Tables that an earlier version made belong to the role that ran it.
    for table in await tables_not_owned_by(connection, schema, owner):
        await connection.execute(f"ALTER TABLE {table} OWNER TO {as_owner}")
    await connection.execute(f"SET ROLE {as_owner}")
    try:
        await connection.execute(CREATE_TABLES)
        for part, tables in PERMISSIONS.items():
            role = quoted(roles[part])
            for table, permissions in tables.items():
                # Remove first, so a permission taken out of PERMISSIONS is
                # taken out of the database on the next run.
                await connection.execute(f"REVOKE ALL ON {table} FROM {role}")
                if permissions:
                    wanted = ", ".join(sorted(permissions))
                    await connection.execute(f"GRANT {wanted} ON {table} TO {role}")
    finally:
        await connection.execute("RESET ROLE")
    await connection.execute(f"REVOKE CREATE ON SCHEMA {in_schema} FROM {as_owner}")


def every_table() -> list[str]:
    return sorted({table for tables in PERMISSIONS.values() for table in tables})


async def read_owners(connection, schema: str) -> dict:
    """The owner of each table, and whether that owner can sign in."""
    rows = await connection.fetch(
        "SELECT t.tablename, t.tableowner, r.rolcanlogin FROM pg_tables t"
        " JOIN pg_roles r ON r.rolname = t.tableowner"
        " WHERE t.schemaname = $1 AND t.tablename = ANY($2::text[])",
        schema,
        every_table(),
    )
    return {
        row["tablename"]: {"owner": row["tableowner"], "owner can sign in": row["rolcanlogin"]}
        for row in rows
    }


def expected_owners(owner: str = OWNER_ROLE) -> dict:
    return {table: {"owner": owner, "owner can sign in": False} for table in every_table()}


async def tables_not_owned_by(connection, schema: str, owner: str) -> list[str]:
    found = await read_owners(connection, schema)
    return [table for table, facts in found.items() if facts["owner"] != owner]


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
                shown = value if isinstance(value, str) else ", ".join(sorted(value)) or "none"
            lines.append(f"{part:16} {item:18} {shown}")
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
        owners = await read_owners(connection, schema)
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
    print("\nOwners read back from the database:")
    print(report(owners))
    if owners != expected_owners():
        raise SystemExit(f"The tables do not all belong to {OWNER_ROLE}. Setup failed.")
    print("\nSetup complete. The permissions and the owners match the design.")


if __name__ == "__main__":
    asyncio.run(main())
