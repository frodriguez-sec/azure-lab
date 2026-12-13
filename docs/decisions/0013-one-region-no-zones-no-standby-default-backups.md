# 13. One region, no zones, no standby, default backups

**Decided:** 2026-12-12

## Context

The lab runs in one region. The database has no standby copy and uses the backups that
Azure makes by default. The Container Apps environment does not ask for zone redundancy.
The firewall is in no availability zone, although Microsoft's module uses three by
default.

## Decision

Leave it so. The lab is removed after each session and holds invented data.

## Why

There is nothing to recover. The simulator makes the data, and can make it again. A
standby database is not offered on the Burstable size that the lab uses.

## What production would do

A General Purpose or larger database with a standby in a second zone. Backups copied to
a second region, and a restore that is tested. A zone-redundant Container Apps
environment, and a firewall across three zones.

The restore test is the part that matters. A backup that was never restored is an
assumption.

## How it is checked

It is not. This record exists so that the gap is a stated choice. Issue
[#25](https://github.com/frodriguez-sec/azure-lab/issues/25).
