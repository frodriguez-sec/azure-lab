# 14. Nothing in the lab is locked

**Decided:** 2026-12-12

## Context

Azure can lock a resource so that it cannot be deleted. Microsoft's verified modules
offer a lock on every resource.

## Decision

Nothing in the lab's resource group is locked.

## Why

The lab is removed after each session, and a lock would stop the destroy. A lab that is
left on costs money every hour. Anything that makes removal harder works against the
main safeguard. See [decision 8](0008-the-lab-is-removed-after-each-session.md).

A lock is for a thing that is kept. If Terraform's state moves to Azure storage (issue
[#20](https://github.com/frodriguez-sec/azure-lab/issues/20)), that storage is kept and
gets a lock.

## How it is checked

After each session `az group list` no longer shows the resource group.
