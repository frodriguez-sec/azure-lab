# 17. The pipeline signs in as two identities, one to plan and one to apply

**Decided:** 2026-12-20

## Context

Remote runs need a way into the subscription. Plans run often, including for changes that
are never approved. Applies run rarely and only after a person confirms.

## Decision

Two user-assigned managed identities, created by the `bootstrap` configuration.

| Identity | Rights on the lab subscription | Trusted for |
|---|---|---|
| plan | Reader, plus the one action in decision 18 | The plan phase of one workspace |
| apply | Contributor without the right to change trust entries, plus the right to assign one role | The apply phase of one workspace |

Each identity accepts a token from HCP Terraform only when the token names this
organisation, project, workspace and phase exactly. There is no password, key or
certificate on either.

The apply identity's right to assign roles carries a condition: it may create or remove an
assignment only for the registry pull role, which is the one role the platform assigns.

Neither identity can change who it trusts. The apply identity holds a custom role: the
built-in Contributor role with two rights removed, to write and to delete a trust entry on
a managed identity. The resource group that holds both identities carries a delete lock.
Trust entries are changed only from `bootstrap`, by the lab's administrator.

## Why

- **Managed identities, not app registrations.** A managed identity cannot be given a
  secret, so the "no stored secret" rule of decision 2 cannot be undone later by accident.
  Creating one needs no directory role.
- **Two identities.** The phase that runs most, and that runs unapproved changes, can only
  read.
- **A condition on role assignment.** Without it, an identity that can assign roles can
  grant itself anything.
- **A custom role for apply.** Contributor can add a trust entry to any managed identity,
  including the one it runs as. After that, something outside the pipeline could sign in
  as the pipeline.
- **A delete lock.** Contributor can delete resource groups. Neither identity can remove a
  lock.

## What this costs

HashiCorp's documentation describes this trust for app registrations only. Managed
identities are supported on the Azure side and were proven here by running it.

The custom role copies Contributor's exclusions when `bootstrap` is applied. If Microsoft
adds an exclusion to Contributor later, the custom role does not gain it until `bootstrap`
is applied again.

The lock must be removed by the administrator before an identity or a trust entry can be
replaced, and put back afterwards.

Renaming the organisation, project or workspace breaks the trust. Runs then fail to sign
in. That is the safe direction.

## How it is checked

Read from Azure, not from Terraform: the role assignments of each identity, whether a
condition is attached, the subject of each trust entry, the two exclusions in the custom
role, and the lock. Then by use: a remote apply with the custom role built the lab
including its three registry role assignments, a remote destroy removed it, and a remote
plan as the read-only identity was refused the one action it lacked until decision 18
granted it.
