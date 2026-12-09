# 5. A batch may be delivered more than once, and is stored once

**Decided:** 2026-12-08

## Context

The worker takes a batch from the Redis queue, writes it to PostgreSQL, then confirms it
to Redis. It can stop between the write and the confirmation. Redis then still holds the
batch and hands it out again after the restart.

## Decision

Accept that a batch can arrive at the store more than once, and make a repeated write
harmless.

- `positions` has a primary key of object and moment. A repeated report conflicts with the
  row already there and is skipped.
- `latest_positions` is replaced only by a report that is as new or newer.
- A batch is confirmed to the queue only after the store has it.

## Why

The alternative is to confirm first and write second. That never repeats a batch, and it
loses one whenever the worker stops in between. For this data a repeat costs nothing once
the store ignores it, and a loss cannot be recovered.

## What it costs

Each insert checks the primary key, which is slower than a plain append. The table also
cannot hold two different reports for the same object at the same moment.

## How it is checked

Tests against a real Redis and PostgreSQL write the same batch twice and count the rows,
and take a batch without confirming it, then confirm a restarted worker is given it again.
By hand: stop the worker during a load run, start it again, and compare `received` with
`stored`.
