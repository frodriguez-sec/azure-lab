# 1. Datadog gets no directory access

**Decided:** 2026-12-08

## Context

Datadog's setup page generates Terraform for the Azure connection. That generated code does
two things: it grants Monitoring Reader on the subscription, and it grants five Microsoft
Graph permissions with admin consent (`Application.Read.All`, `Directory.Read.All`,
`Group.Read.All`, `Policy.Read.All`, `User.Read.All`). The second part is on by default.

## Decision

Grant Monitoring Reader on the one subscription. Grant no Graph permissions.

## Why

Monitoring Azure resources does not need to read the directory. The Graph permissions would
let a third party list every user, group, application and policy in the tenant. That is a
separate question from "can Datadog see my resources" and should be a separate decision.

## What this costs

Datadog's resource catalog will not show Entra ID objects. Metrics and Azure resources are
unaffected.

## How it is checked

After apply, both of these return an empty list:

```
az ad app permission list --id <app client id>
az rest --method GET --url "https://graph.microsoft.com/v1.0/servicePrincipals/<object id>/appRoleAssignments" --query value
```
