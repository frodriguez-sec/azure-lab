# 8. The lab is removed after each session

**Decided:** 2026-12-11

## Context

Prices from the Azure calculator for West US 2, checked on 11 December 2026, if
everything ran all month: the database about $16, the registry $5, and three always-on
containers up to about $75 after the free monthly allowance. About $96 in total. A session
of a few hours costs well under a dollar.

A pay-as-you-go subscription has no spending limit.

## Decision

`terraform destroy` is the last step of every session. The lab is made again from the
same files the next time.

Two safeguards cover the day that step is forgotten:

- A budget of $25 a month on the lab's resource group. It sends email at 50, 80 and 100
  percent of actual spend, and when the forecast passes 100 percent.
- A cap of half a gigabyte a day on the log workspace.

## Why

Making the lab from nothing each time proves the Terraform is complete. Nothing was set
by hand and then forgotten.

The budget is a warning and not a stop. Azure does not stop a resource when a budget is
passed. The log cap is a real stop, for the one cost that can grow without anyone
noticing.

## What it costs

Each session starts with about 15 minutes of applying and a rebuild of the container
image. Data in the database does not survive between sessions.

## How it is checked

After a destroy, `az group list` no longer shows the resource group.

Not yet tested: that a budget email arrives.
