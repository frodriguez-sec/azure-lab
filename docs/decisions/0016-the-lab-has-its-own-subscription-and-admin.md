# 16. The lab has its own subscription and its own administrator

**Decided:** 2026-12-20

## Context

The lab was deployed into a subscription that also held unrelated, long-lived resources.
One administrator account owned everything in it. Anything given rights at subscription
level for the lab could therefore reach those other resources, and so could any tool run
locally by that administrator.

## Decision

The lab runs in a subscription that holds nothing else. A separate administrator account
owns that subscription and has no rights anywhere else. The account that administers the
other subscription has no rights in the lab.

## Why

A subscription is the boundary Azure is designed around. Access, policy and budgets attach
to it cleanly. With the lab alone in one, the worst outcome of a mistake, a compromised
pipeline, or a bad provider release is a damaged lab, which is removed after every session
anyway (decision 8).

Separate administrators mean a tool run in the lab cannot act outside it, whatever it does.

## What this costs

One more account to protect and keep track of. A new subscription also starts with most
Azure services switched off; each one the lab uses had to be registered once.

## How it is checked

Signed in as the lab's administrator, `az account list` shows one subscription. The role
assignments on that subscription show that account as the only owner.
