# 10. The tables belong to a role that nothing signs in as

**Decided:** 2026-12-12. Tested against PostgreSQL 16 on one computer. Not yet run in Azure.

## Context

The setup job made the tables while it was signed in as the setup identity, so that
identity's role owned them. PostgreSQL refuses to remove a role that owns something. On
11 December 2026 `terraform destroy` stopped for this reason. The same fact blocks a later
aim: to take administrator rights away from the setup identity when setup is done.

## Decision

The tables belong to `sensors_owner`, a role that cannot sign in. The setup job makes
that role, acts as it while it makes the tables and gives permissions, and then stops
acting as it. The setup role owns nothing in the database.

## Why

Ownership is a standing right to do anything to a table. It should not be held by an
identity that a running program can use.

## What it costs

One more role to explain. The setup role keeps the right to act as the owner, so it can
still reach the tables when it chooses to. When the setup role is removed, that right
goes with it.

## How it is checked

- The setup job reads the owner of each table back from the database. It stops with an
  error if the owner is not `sensors_owner`, or if that role can sign in.
- A test makes a setup role, runs setup as that role, and then removes the role. Before
  this change PostgreSQL refused the removal with "owner of table positions".

Not yet tested: the same in Azure, followed by a destroy with one command. Issue
[#10](https://github.com/frodriguez-sec/azure-lab/issues/10) stays open until then.
