# 11. Outbound traffic goes through a firewall that allows by name

**Decided:** 2026-12-12

## Context

Without a rule for outbound traffic, a container that is taken over can send data to any
address. The services need to reach only a few names: the registry, the sign-in service
and the Microsoft names that Container Apps uses.

## Decision

- Azure Firewall, Basic tier, in its own subnet. A route on the apps subnet sends
  `0.0.0.0/0` to it.
- The policy allows HTTPS to a list of names and refuses all others. The list is
  Microsoft's published list for Container Apps, the lab's registry, and Docker Hub for
  the Redis image.
- The firewall is made only when `deploy_firewall` is on. It is added after the apps are
  known to work, and it is removed with the lab.

## Why

The addresses behind these names change, so a rule by address would be too wide or would
break. Basic is the lowest tier that allows by name.

The policy and the rules are written out in `firewall.tf`, because what the firewall
allows is the decision a reader needs to see. The firewall itself is Microsoft's module.
See [decision 9](0009-microsofts-modules-where-they-fit.md).

The firewall is behind a switch because of its price. See below.

## What it costs

- $0.40 an hour, which would be about $288 a month. That is three times the rest of the
  lab together.
- About ten more minutes to apply, and a second public address and a second subnet that
  the Basic tier needs for its own management.
- The Basic tier has no DNS proxy and no intrusion detection. Its threat intelligence
  gives alerts only.
- With `deploy_firewall` off, outbound traffic has no limit. Issue
  [#12](https://github.com/frodriguez-sec/azure-lab/issues/12).
- Ten Microsoft names that the platform tried to reach are not on the published list and
  are refused. Nothing visible failed in one hour. Issue
  [#13](https://github.com/frodriguez-sec/azure-lab/issues/13).

## How it is checked

From inside the ingest container, a request to a name on the list is answered and a
request to `example.com` is closed. The firewall's log shows the refusal. The same load
is accepted and stored in full with and without the firewall. The results are in
[`platform/README.md`](../../platform/README.md).

Not yet tested: a session longer than a few hours, and the rules for Docker Hub, which
saw no traffic.
