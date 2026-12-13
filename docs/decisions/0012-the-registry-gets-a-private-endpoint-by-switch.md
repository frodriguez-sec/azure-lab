# 12. The registry gets a private endpoint, by a switch

**Decided:** 2026-12-12

## Context

The registry accepts connections from the internet. Sign-in is by Entra identity only:
the admin account is off, anonymous pull is off, and each part pulls with its own
identity. The network path is still open.

A private endpoint needs the Premium tier of the registry.

## Decision

When `registry_private` is on:

- The registry is Premium and its public network access is off.
- A private endpoint in `snet-endpoints` gives the registry an address in the network. A
  private DNS zone makes the registry's name resolve to that address.
- A network security group on that subnet allows TCP 443 from the apps subnet and
  refuses all other inbound traffic.

The switch is off for the first apply and on after the image is built.

## Why

Two controls are better than one. If an identity with the pull role is stolen, it is of
no use from outside the network.

It is a switch because `az acr build` sends the code to the registry over the public
path. A registry that is closed from the start cannot receive its first image this way.

## What it costs

- The Premium tier and the private endpoint cost more than Basic. The prices have not
  been checked here.
- The order matters: build first, then close. Production would build inside the network.
  Issue [#26](https://github.com/frodriguez-sec/azure-lab/issues/26).

## How it is checked

From the internet, a request to list the images is refused with status 403. From inside
the ingest container, the registry's name resolves to an address in `snet-endpoints`. A
restarted worker pulls its image and starts. The results are in
[`platform/README.md`](../../platform/README.md).
