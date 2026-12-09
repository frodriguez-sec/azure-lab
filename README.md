# azure-lab

Terraform for my personal Azure lab. This is independent work on my own tenant and my own
time. It is not affiliated with any employer or client, and it contains no employer or
client material.

Each folder is one piece that can be planned and applied on its own.

| Folder | What it creates |
|---|---|
| `monitoring/` | Connects Datadog to the Azure subscription, read-only, with no stored secret |

## How changes are made

1. `terraform plan "-out=plan.tfplan"` and read the plan.
2. `terraform apply "plan.tfplan"` applies exactly what was read.
3. `terraform plan` again. "No changes" is the read-back.
4. Delete the saved plan. It can contain the keys passed in as variables.

State, saved plans and real values (`*.tfvars`) stay off git. Datadog keys are read from the
shell environment and are never written to a file.

## What is deliberately left out

Datadog's generated setup also offers read access to the whole directory (users, groups,
apps, policies) through Microsoft Graph. Monitoring Azure resources does not need it, so it
is not granted here.

No license is granted. This repository is published to be read.
