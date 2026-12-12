# 6. Address ranges are sized to need, and the database subnet has a firewall

**Decided:** 2026-12-11

## Context

The first draft used round numbers: a /16 network (65,536 addresses) and a /24 subnet for
three containers. Addresses in a private Azure network cost nothing, so a large range
wastes no money. It does make an overlap more likely when this network is later joined
to another one, and it says nothing about what the network is for.

## Decision

| Range | Use | Addresses | Why this size |
|---|---|---|---|
| 10.40.0.0/24 | The whole network | 256 | Holds everything planned, with room left over |
| 10.40.0.0/26 | `snet-apps` | 64 | Container Apps needs a /27 or larger. One size up leaves room for the worker to scale |
| 10.40.0.64/28 | `snet-database` | 16 | The smallest subnet PostgreSQL accepts |
| 10.40.0.80 and up | Not used | 176 | Kept for later subnets, such as private endpoints |

The database subnet has a network security group with two inbound rules: allow TCP 5432
from `snet-apps`, and deny everything else.

## Why

Each subnet is as big as its service needs plus room to grow, and no bigger. The plan
can be explained line by line.

The database already has no public address. Without the firewall, Azure's default rule
would still let anything inside the network connect to it. The rule states the intent:
only the apps talk to the database, and only on its port.

## What it costs

A subnet cannot be resized while a service is in it. If the apps subnet fills, the
environment must be made again in a larger one. The lab is made again for each session,
so this costs little here. In production it is a reason to size with more care, not less.

The apps subnet has no firewall yet. Container Apps needs several platform rules there,
and a wrong one stops the environment from starting.

## How it is checked

`terraform plan` shows the three ranges and the two rules. The ingest service and the
worker reaching the database through the firewall is checked each time the lab runs.

Not yet tested: a connection attempt from a subnet other than `snet-apps`. There is no
other subnet to try it from.
