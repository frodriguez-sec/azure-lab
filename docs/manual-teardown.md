# Manual teardown

Use this when the normal teardown cannot run. Examples: the Terraform service
is not available, a run is stuck, or the state is locked and cannot be
released.

The normal teardown is `terraform destroy`. Use that when it works.

**Status:** written on 2026-12-20 and not yet run. This line changes when the
procedure has been tested.

## What this does

It deletes the lab's resource group directly in Azure. Everything the platform
builds is in that one group, so one delete removes all of it and stops the
cost.

It does not use Terraform and does not need the pipeline.

## Before you start

- You need an account with the Owner role on the lab subscription.
- You need the Azure CLI.

## Steps

1. Sign in.

   ```
   az login
   ```

2. Select the lab subscription. Make sure it is the lab subscription and not
   any other.

   ```
   az account set --subscription <lab subscription name>
   az account show --query name -o tsv
   ```

3. List the resource groups.

   ```
   az group list --query "[].name" -o tsv
   ```

   The lab's group is named `rg-<prefix>-lab`.

4. Delete the lab's group. This cannot be undone.

   ```
   az group delete --name rg-<prefix>-lab --yes
   ```

   The command returns when the delete is complete. This can take 20 minutes
   or more because of the firewall.

5. Confirm that the group is gone.

   ```
   az group exists --name rg-<prefix>-lab
   ```

   The answer must be `false`.

6. Sign out.

   ```
   az logout
   ```

## What stays, and why

| Resource group | Why it stays |
|---|---|
| `rg-lab-pipeline-identity` | Holds the two pipeline identities. They cost nothing. Do not delete it. |
| `NetworkWatcherRG` | Azure makes this itself when a network is created. It costs nothing. |

## Afterwards

Terraform's state still lists the resources that were deleted. When the
Terraform service is available again, run a refresh so the state matches
Azure:

```
terraform apply -refresh-only
```

Read the output. It should report that the resources no longer exist. Accept
it, and the next build starts clean.
