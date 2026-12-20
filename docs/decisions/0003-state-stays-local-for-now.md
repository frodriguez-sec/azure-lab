# 3. Terraform state stays on one machine for now

**Decided:** 2026-12-08

**Superseded by:** 15, on 2026-12-20

## Context

Terraform records what it created in a state file. Teams keep it in shared storage with
locking so two people cannot apply at once. This lab has one operator.

## Decision

Keep state on the operator's machine. It is excluded from git, along with saved plans and
real variable values.

## Why

Remote state solves a problem this lab does not have yet, and it adds a storage account and
its access rules to secure. Excluding state from git matters either way, because state can
hold sensitive values.

## When this changes

When a second person or a pipeline needs to apply. The move is to an Azure storage account
with locking, private access and its own Terraform.
