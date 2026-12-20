# 18. Container apps hold no secrets

**Decided:** 2026-12-20

## Context

To compare a container app with the configuration, the Azure provider asks Azure for the
app's secrets. Reader does not include that action, so a plan run as the read-only identity
failed. The provider has no setting to skip the request.

Microsoft's documentation says the action returns secret values in plain text and should be
granted only to identities that need to read them.

## Decision

Two parts, which belong together.

1. The plan identity gets a custom role with that one kind of action and nothing else.
2. No container app or job in this repository defines a secret. An app that needs one reads
   it from Key Vault at run time, using its own managed identity.

## Why

The grant is needed for a plan to work. The rule makes the grant harmless: the plan
identity can list secrets, and there are none to list. The apps already work this way for
the database, where they sign in with managed identities and hold no password.

A Key Vault reference on the app is not allowed either. The platform resolves a reference
and attaches the value to the app, and it has not been established here whether listing
secrets then returns that value.

## What this costs

An app cannot take a secret through its configuration, even where that would be simpler.

## How it is checked

`platform/check-no-app-secrets.sh` fails if any `secret` block appears in the platform
configuration. The pipeline runs it on every pull request. To allow a secret, someone has
to change this decision and that check in a reviewed change.

## When this changes

If the provider stops needing the action, remove the custom role. If it is shown that a Key
Vault reference does not expose its value through this action, references may be allowed.
