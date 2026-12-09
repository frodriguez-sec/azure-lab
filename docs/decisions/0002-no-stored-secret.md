# 2. No stored secret between Azure and Datadog

**Decided:** 2026-12-08

## Context

Datadog can authenticate to Azure in two ways: a client secret that Datadog stores, or a
federated credential, where Azure accepts a short-lived token issued by Datadog for one
specific Datadog organization.

## Decision

Use the federated credential.

## Why

A stored secret has to be kept somewhere, rotated, and revoked if it leaks. A federated
credential has none of those jobs. The trust is a statement in the tenant ("accept tokens
from this issuer, for this subject") that can be read, reviewed and removed.

## What this costs

It is not available on Datadog's government sites or for Azure sovereign clouds. An
environment there would need the client secret method and a rotation plan.

## How it is checked

Azure's sign-in log shows the app signing in successfully to Azure Resource Manager and the
Metrics API, and the app registration has no client secrets or certificates.
