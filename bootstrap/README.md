# Bootstrap

One-time setup for the lab's pipeline. It creates what the `platform` configuration needs
before it can run remotely, and nothing else:

- two managed identities, one to plan and one to apply
- the trust entries that let HCP Terraform sign in as them, with no stored secret
- their role assignments on the lab subscription, including a custom role for apply
- a delete lock on the resource group that holds the identities
- a spending alert on the subscription

The reasons are in `docs/decisions`, records 15 to 18.

## How it differs from `platform`

| | `bootstrap` | `platform` |
|---|---|---|
| Lifetime | Permanent | Built and removed each session |
| Run by | An administrator, by hand | HCP Terraform, as the two identities |
| Runs on | A workstation | HashiCorp's machines |
| State | Local, not committed | HCP Terraform |

## To apply it

Sign in to Azure as the lab's administrator. Copy your values into `terraform.tfvars`,
which git ignores. Then:

```
terraform -chdir=bootstrap init -lockfile=readonly
terraform -chdir=bootstrap plan -out bootstrap.tfplan
terraform -chdir=bootstrap apply bootstrap.tfplan
```

Delete the saved plan afterwards. The two outputs are the client IDs to enter in the
workspace as `TFC_AZURE_PLAN_CLIENT_ID` and `TFC_AZURE_APPLY_CLIENT_ID`, with
`TFC_AZURE_PROVIDER_AUTH` set to `true`.

## To change an identity or a trust entry

The resource group that holds the identities carries a delete lock, so a plan that
replaces an identity or a trust entry fails at apply. As the administrator, remove the
lock, apply, and confirm the lock is back:

```
az lock delete --name pipeline-identities --resource-group rg-lab-pipeline-identity
terraform -chdir=bootstrap plan -out bootstrap.tfplan
terraform -chdir=bootstrap apply bootstrap.tfplan
az lock list --resource-group rg-lab-pipeline-identity --output table
```

Terraform puts the lock back, because the lock is part of this configuration.

## To run `platform`

The organisation name is not written in this repository. Set it for the session:

```
export TF_CLOUD_ORGANIZATION=<your organisation>
terraform login
terraform -chdir=platform init -lockfile=readonly
terraform -chdir=platform plan
```

Create the login token with the shortest life offered, and run `terraform logout` when the
session ends.

Do not set `TF_WORKSPACE`. It applies to every configuration in the same terminal,
including this one, and makes `bootstrap` look at an empty state.

## A new subscription

A new subscription has most Azure services switched off. Register the ones the lab uses
once, as the administrator: `Microsoft.ManagedIdentity`, `Microsoft.App`,
`Microsoft.ContainerRegistry`, `Microsoft.DBforPostgreSQL`, `Microsoft.Network`,
`Microsoft.OperationalInsights`, `Microsoft.Consumption` and `Microsoft.Insights`.
