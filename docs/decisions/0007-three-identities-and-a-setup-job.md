# 7. Three identities, and a setup job that owns the database permissions

**Decided:** 2026-12-11

## Context

The first draft gave the ingest service and the worker one shared managed identity, and
made that identity the database administrator. It was simple, and it meant the part that
faces the internet could do anything to the database.

The database has no public address and accepts no passwords. So nobody can connect from
outside the network to create lesser roles by hand.

## Decision

Three managed identities, one for each job.

| Identity | Used by | In the database |
|---|---|---|
| setup | A job that is started by hand | Administrator |
| ingest | The ingest service | May read `latest_positions`. May write nothing |
| worker | The worker | May add to `positions`. May add to, read and update `latest_positions` |

The setup job runs inside the network. It makes a database role for the ingest identity
and one for the worker identity, makes the tables, sets each role's permissions from one
table in `sensors/app/setup_database.py`, then reads the permissions back from the
database. It fails if they differ from that table.

No identity has a password or a key. Each part asks Azure for a short-lived token and
presents it to PostgreSQL.

## Why

Least privilege: if the ingest service is taken over, the attacker can read the newest
positions and nothing more. The worker can write reports and cannot read history or
delete.

Permissions set by a job from one table can be reviewed, repeated and tested. Permissions
set by hand cannot.

The worker reads `latest_positions` because its write compares the stored time with the
new one. That was found by testing, not assumed.

## What it costs

Three applies in place of two, and a job to run in between. The apps no longer make their
own tables, so a new table needs a setup run.

Microsoft's identity library adds 19 packages to the service.

The setup identity stays administrator after the job has run. It is attached to nothing
that runs on its own. Removing it between runs is the next step.

## How it is checked

Tests against a real PostgreSQL run the same statements the job runs, then act as each
role and confirm what is refused: the ingest role cannot write, the worker cannot read
history or delete, and neither can make a table. A test also grants an extra permission
by hand and confirms the next setup run removes it.

In Azure, the job's own output shows the permissions it read back.
