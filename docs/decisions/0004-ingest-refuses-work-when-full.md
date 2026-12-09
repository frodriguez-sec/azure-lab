# 4. The ingest service refuses work when its queue is full

**Decided:** 2026-12-08

## Context

`sensors/` receives batches of position reports (aircraft and drones) and writes them to a store. Reports can
arrive faster than the store accepts them, most often because the store has slowed down.
The service has to do something with the reports it cannot write yet.

## Decision

Hold waiting batches in a queue with a fixed limit. When the queue is full, answer `503`
with `Retry-After` and count the refused messages. Never accept a batch the service has no
room for.

## Why

A queue with no limit hides the problem. Memory grows until the process is killed, and
everything waiting is lost at once. A fixed limit turns a slow store into a visible,
countable signal, and the sender decides whether to retry, slow down or drop.

## What it costs

Some reports are refused while the store is slow. For position reports that is acceptable:
a newer report for the same object replaces the one that was refused.

## How it is checked

A test starts the service with a slow store and room for one batch, and confirms it
answers `503`. The simulator reports `refused_queue_full` for any run.

## What is planned next

The first version was built with invented data so the service could be load tested before
any hardware exists. Since then the queue has moved to Redis and the store to PostgreSQL
(see decision 5). Planned, and not built:

- Running on Azure Container Apps, created by Terraform in this repository.
- Real receivers as one more sender, using the same endpoints as the simulator.
