"""Where position reports are kept.

Two versions with the same methods:

MemoryStore keeps reports in the process. Used for tests and quick runs.

PostgresStore keeps them in two tables:
  positions         every report, one row per object per moment
  latest_positions  one row per object, holding its newest report

Writing is idempotent: writing the same batch twice leaves the tables exactly
as writing it once. The queue can deliver a batch more than once, so the store
has to tolerate that.
"""

import asyncpg

from app.shapes import Track

COLUMNS = "track_id, observed_at, source, lat, lon, altitude_m, speed_mps, heading_deg"

CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS positions (
    track_id     text             NOT NULL,
    observed_at  timestamptz      NOT NULL,
    source       text             NOT NULL,
    lat          double precision NOT NULL,
    lon          double precision NOT NULL,
    altitude_m   double precision,
    speed_mps    double precision,
    heading_deg  double precision,
    PRIMARY KEY (track_id, observed_at)
);
CREATE TABLE IF NOT EXISTS latest_positions (
    track_id     text PRIMARY KEY,
    observed_at  timestamptz      NOT NULL,
    source       text             NOT NULL,
    lat          double precision NOT NULL,
    lon          double precision NOT NULL,
    altitude_m   double precision,
    speed_mps    double precision,
    heading_deg  double precision
);
"""

# A whole batch travels as eight lists, one per column, in a single statement.
INCOMING = f"""
WITH incoming AS (
    SELECT * FROM unnest(
        $1::text[], $2::timestamptz[], $3::text[], $4::float8[],
        $5::float8[], $6::float8[], $7::float8[], $8::float8[]
    ) AS t({COLUMNS})
)
"""

# The primary key makes a repeated report a conflict, and conflicts are skipped.
INSERT_POSITIONS = (
    INCOMING
    + f"""
INSERT INTO positions ({COLUMNS})
SELECT {COLUMNS} FROM incoming
ON CONFLICT DO NOTHING
"""
)

# Keep the newest report per object, and never replace it with an older one.
UPSERT_LATEST = (
    INCOMING
    + f"""
INSERT INTO latest_positions ({COLUMNS})
SELECT DISTINCT ON (track_id) {COLUMNS} FROM incoming
ORDER BY track_id, observed_at DESC
ON CONFLICT (track_id) DO UPDATE SET
    observed_at = EXCLUDED.observed_at, source = EXCLUDED.source,
    lat = EXCLUDED.lat, lon = EXCLUDED.lon, altitude_m = EXCLUDED.altitude_m,
    speed_mps = EXCLUDED.speed_mps, heading_deg = EXCLUDED.heading_deg
WHERE EXCLUDED.observed_at >= latest_positions.observed_at
"""
)


class MemoryStore:
    def __init__(self) -> None:
        self._latest: dict[str, Track] = {}
        self._seen: set[tuple[str, object]] = set()

    async def setup(self) -> None:
        pass

    async def write(self, tracks: list[Track]) -> None:
        for track in tracks:
            self._seen.add((track.track_id, track.observed_at))
            current = self._latest.get(track.track_id)
            if current is None or track.observed_at >= current.observed_at:
                self._latest[track.track_id] = track

    async def latest(self, source: str | None, limit: int) -> list[Track]:
        found = [t for t in self._latest.values() if source is None or t.source == source]
        return found[:limit]

    async def count_positions(self) -> int:
        return len(self._seen)

    async def count_objects(self) -> int:
        return len(self._latest)

    async def close(self) -> None:
        pass


class PostgresStore:
    def __init__(
        self,
        url: str,
        schema: str = "public",
        password=None,
        create_tables: bool = True,
    ) -> None:
        self._url = url
        self._schema = schema
        # None: use the password in the address, if it has one.
        # A function: asyncpg calls it for each new connection. In Azure that
        # function returns a short-lived token (see entra.py).
        self._password = password
        # In Azure the setup job makes the tables, and this role may not.
        self._create_tables = create_tables
        self._pool: asyncpg.Pool | None = None

    async def setup(self) -> None:
        # A small pool of connections is opened once and shared, because
        # opening a connection per request is slow and the database allows
        # only so many.
        self._pool = await asyncpg.create_pool(
            self._url,
            password=self._password,
            min_size=1,
            max_size=5,
            server_settings={"search_path": self._schema},
        )
        if self._create_tables:
            await self._pool.execute(CREATE_TABLES)

    async def write(self, tracks: list[Track]) -> None:
        columns = [
            [t.track_id for t in tracks],
            [t.observed_at for t in tracks],
            [t.source for t in tracks],
            [t.lat for t in tracks],
            [t.lon for t in tracks],
            [t.altitude_m for t in tracks],
            [t.speed_mps for t in tracks],
            [t.heading_deg for t in tracks],
        ]
        async with self._pool.acquire() as connection, connection.transaction():
            # Both tables change together or not at all.
            await connection.execute(INSERT_POSITIONS, *columns)
            await connection.execute(UPSERT_LATEST, *columns)

    async def latest(self, source: str | None, limit: int) -> list[Track]:
        rows = await self._pool.fetch(
            f"SELECT {COLUMNS} FROM latest_positions "
            "WHERE $1::text IS NULL OR source = $1 ORDER BY observed_at DESC LIMIT $2",
            source,
            limit,
        )
        return [Track(**dict(row)) for row in rows]

    async def count_positions(self) -> int:
        return await self._pool.fetchval("SELECT count(*) FROM positions")

    async def count_objects(self) -> int:
        return await self._pool.fetchval("SELECT count(*) FROM latest_positions")

    async def close(self) -> None:
        if self._pool:
            await self._pool.close()
        if hasattr(self._password, "close"):
            await self._password.close()
