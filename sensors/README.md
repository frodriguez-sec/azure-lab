# sensors

A small service that receives position reports for aircraft and drones, and a simulator
that sends them at a chosen rate.

## What this is for

The point is emulation. It stands in for a real-time sensor feed so the service can be
pushed until it bends: how many reports per second it takes, and what it does when the
store behind it slows down. The questions are about thresholds and behaviour under stress,
and they do not depend on where the reports come from.

**All data here is invented.** The simulator makes up aircraft and drones and moves them
around an arbitrary box of sky. Nothing is received from a real aircraft, drone or sensor.

## What was chosen, and why

| Choice | Why |
|---|---|
| Aircraft reports use the `aircraft.json` layout written by [dump1090](https://github.com/flightaware/dump1090/blob/master/README-json.md) | It is what a FlightAware receiver's decoder writes. A real receiver can later post to the same endpoint unchanged. |
| Drone reports use the field names and units of the MAVLink [Open Drone ID](https://mavlink.io/en/messages/common.html#OPEN_DRONE_ID_LOCATION) Basic ID and Location messages, wrapped in JSON | Those messages are binary. The field names and units are kept; the JSON wrapper is this project's own. |
| Both are converted at the door to one internal shape, in metres and metres per second | Real feeds disagree on units (feet and knots; scaled whole numbers), leave fields out and use placeholder values for "unknown". Handling that in one place keeps the queue, the store and the tests simple. |
| A queue with a fixed limit, and `503` when it is full | See [decision 4](../docs/decisions/0004-ingest-refuses-work-when-full.md). |
| The queue is a Redis stream, and the worker is a separate process | The service and the worker can be restarted or scaled apart, and a restart of either loses nothing. |
| The store is PostgreSQL, and writing the same batch twice changes nothing | Redis can deliver a batch more than once. See [decision 5](../docs/decisions/0005-delivered-at-least-once-stored-once.md). |
| It can also run fully in memory | Tests and quick runs need nothing else installed, and it gives a baseline to compare the Redis and PostgreSQL numbers with. |

Only the fields the service uses are read. Other keys in a report are ignored.

## What is in the folder

| Path | What it does |
|---|---|
| `app/shapes.py` | The two report shapes the service accepts, the internal shape, and the conversion between them. |
| `app/main.py` | The service: two endpoints that check, convert and queue. |
| `app/queueing.py` | The queue, in memory or as a Redis stream. |
| `app/store.py` | The store, in memory or in PostgreSQL. |
| `app/worker.py` | Takes batches off the queue and writes them to the store. |
| `app/settings.py` | Reads settings from the environment and picks memory or Redis and PostgreSQL. |
| `app/entra.py` | Sign-in to PostgreSQL with a token from Entra ID, in place of a password. Used in Azure only. Not yet run there. |
| `app/setup_database.py` | One-time database setup: makes the tables, gives the ingest service and the worker only the permissions each needs, reads them back, and fails if they differ from the design. The tables belong to a role that nothing signs in as. See [decision 10](../docs/decisions/0010-tables-belong-to-a-role-nothing-signs-in-as.md). |
| `simulator/simulate.py` | Sends invented reports at a set number per second and reports response times. |
| `requirements.in`, `requirements.txt` | The packages the service needs, and the exact versions and file hashes that are installed. |
| `tests/` | `test_ingest.py` and `test_simulator.py` need nothing installed. `test_services.py` runs against a real Redis and PostgreSQL and is skipped when they are not configured. `test_database_permissions.py` proves against a real PostgreSQL what each database role is refused, and that the role that ran setup can be removed afterwards. `test_sign_in.py` checks the token sign-in with a stand-in for Entra ID. |

## Run it in memory

Needs Python 3.11 or newer.

```
cd sensors
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

Start the service in one terminal:

```
uvicorn app.main:app --port 8000
```

Send load from another:

```
python -m simulator.simulate --rate 5000 --duration 30
```

## Run it with Redis and PostgreSQL

Start a Redis and a PostgreSQL on this machine, then tell the service where they are.
Use a database kept for this lab: the worker creates two tables in it.

```
export REDIS_URL=redis://127.0.0.1:6379/0
export DATABASE_URL=postgresql://localhost/postgres
pytest
```

With those two set, `pytest` also runs the checks in `test_services.py`. They work in a
stream and a database schema of their own and remove both afterwards.

Then three terminals, each with the two `export` lines:

```
uvicorn app.main:app --port 8000
python -m app.worker
python -m simulator.simulate --rate 5000 --duration 30
```

Two things to try:

- **Stop the worker mid-run** (Ctrl-C) and start it again. Compare `received` and `stored`
  in `http://127.0.0.1:8000/stats`: they should end equal, with nothing lost.
- **Count the rows.** `positions` can hold fewer rows than `stored` reports. Two reports
  for the same object at the same moment are one fact, and the table keeps it once.

## The test that matters: a slow store

A service like this rarely fails because requests arrive too fast. It fails because
something behind it slows down. To see that, start the service with a store that takes
50 ms per batch and room for only 50 waiting batches:

```
STORE_DELAY_MS=50 QUEUE_MAX_BATCHES=50 uvicorn app.main:app --port 8000
```

With Redis and PostgreSQL, set `QUEUE_MAX_BATCHES` for the service and `STORE_DELAY_MS`
for the worker.

Then send more than it can store. The service should keep answering quickly, accept what
the store can keep up with, and answer `503` for the rest. `refused_queue_full` in the
simulator's output is the count of reports turned away.

## Measured: the worker stopped under load

One run on one Mac, 9 December 2026, with Redis and PostgreSQL on the same machine. The
simulator sent 5,000 invented reports a second for 30 seconds. The worker was stopped
about 10 seconds in and started again after the simulator finished. The queue limit was
200 batches, which is 20,000 reports.

| Moment | What happened |
|---|---|
| Worker stopped | The service kept accepting reports. They waited in Redis. |
| Queue full | The service answered `503` for the next 31,100 reports. |
| Simulator finished | 118,900 accepted. 98,900 stored. 20,000 waiting in the queue. |
| Worker started again | Stored rose to 118,900. The queue emptied. |

| Number | Value |
|---|---|
| Reports sent | 150,000 |
| Accepted | 118,900 |
| Refused with `503` | 31,100 |
| Failed | 0 |
| Stored after the worker came back | 118,900 |
| Response time, median | 5.3 ms |
| Response time, 95th percentile | 7.4 ms |
| Response time, 99th percentile | 9.3 ms |

Every report the service accepted was stored. The service stayed fast while it refused
work: with nothing stopped and everything in memory, the same load gave a median of
4.6 ms and a 99th percentile of 8.4 ms.

This is one run on one machine, not a benchmark. In this run the refused reports were
lost, because the simulator did not send a report again after a `503`. A real sender
keeps them and sends them again. The simulator can now do that:

```
python -m simulator.simulate --rate 5000 --duration 30 --resend
```

With `--resend`, a refused batch waits as long as the service asked, plus a random extra,
and goes again. `not_delivered` in the output counts the reports it gave up on.

## What this is not yet

- It runs on one machine. Nothing is deployed to Azure.
- One worker. Several workers would need unique names and a way to take over each
  other's unconfirmed batches.
- Redis here keeps the queue in its own memory. If Redis itself stops, waiting batches
  are lost unless Redis is set to save to disk.
- The simulator and the service share the machine, so they compete for the same
  processor. Numbers from this setup describe this setup only.
