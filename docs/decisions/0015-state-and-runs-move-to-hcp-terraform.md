# 15. State and runs move to HCP Terraform, for the lab only

**Decided:** 2026-12-20

**Supersedes:** 3

## Context

Decision 3 kept state on one machine until a pipeline needed to apply. That point has
arrived. The choices were an Azure storage account with locking, or HashiCorp's hosted
service, which stores state and also runs plan and apply.

Two weeks before this decision, HashiCorp reported an attack on its build systems and
suspended the hosted service for six days (its bulletin HCSEC-2026-64). The service was
restored and the vendor closed its investigation three days before this decision.

## Decision

Use HCP Terraform for the `platform` configuration: remote state, remote runs, and sign-in
to Azure by federated trust. Automatic apply is off. Every apply waits for a person.

`bootstrap` keeps local state. It is applied by hand, rarely, by an administrator.

## Why

It is a common way to run Terraform, and this lab exists to practise that. The design does
not depend on the vendor keeping a secret, because there is none: see decisions 2 and 17.
A breach at the vendor is contained by decision 16.

The incident was weighed and the decision stands, for this lab. Nothing sensitive is stored
there, and the identities reach one subscription that holds only the lab.

## What this costs

- The vendor holds the lab's state and variables, which include the tenant ID and an
  allowed source address.
- The command-line token is saved in plain text on the workstation. It is created with a
  one-hour life and removed with `terraform logout` at the end of each session.
- Teardown depends on the service being available. `docs/manual-teardown.md` covers the
  case where it is not.

## How it is checked

A plan started from the workstation opens with "Running plan in HCP Terraform" and reports
`linux_amd64`. After an apply, a second plan reports "No changes."

## When this changes

If the lab ever holds real data, or runs under a boundary requirement such as a government
cloud. The move is then to an Azure storage account inside that boundary.
