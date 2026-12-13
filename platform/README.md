# platform

**Status: applied, tested and removed on 11 and 12 December 2026.** The lab is made in
Azure for a session and removed at the end of it, so nothing here is running now. The
results of both sessions are recorded below.

Terraform for running `sensors/` in Azure, following
[the design](../docs/design/planned-azure-deployment.md). The design also has a token
check at the public address. That part is not made yet.

## What it creates

| File | What it creates |
|---|---|
| `network.tf` | A resource group, one private network, a subnet each for Container Apps and PostgreSQL, and the private name zone the database is found through |
| `database.tf` | Three identities (setup, ingest, worker), and a PostgreSQL server inside the network with no public access and no passwords: sign-in is by Entra identity only |
| `registry.tf` | A container registry with its admin account off, and permission for each identity to pull from it and nothing more. With `registry_private = true`: the Premium tier, the public path closed, and a private endpoint in its own small subnet |
| `firewall.tf` | Made only with `deploy_firewall = true`. An Azure Firewall (Basic tier), its policy and allow-list, and the route that sends the apps' outbound traffic through it. The firewall itself comes from Microsoft's verified module. The policy, the rules and the route are written here |
| `apps.tf` | A log workspace, the Container Apps environment inside the network, Redis reachable only from inside it, the database setup job, the ingest service as the one public door, and the worker with no door |
| `budget.tf` | A monthly budget on the resource group that sends email at 50, 80 and 100 percent. A warning only: Azure does not stop spending |

## Address plan

One network, 10.40.0.0/24. Each subnet is sized to what it holds.

| Range | Subnet | Holds |
|---|---|---|
| 10.40.0.0/26 | `snet-apps` | Container Apps |
| 10.40.0.64/28 | `snet-database` | PostgreSQL |
| 10.40.0.80/28 | `snet-endpoints` | Private endpoints. Made with `registry_private` |
| 10.40.0.96 to 10.40.0.127 | Not used | |
| 10.40.0.128/26 | `AzureFirewallSubnet` | The firewall. Azure fixes the name. Made with `deploy_firewall` |
| 10.40.0.192/26 | `AzureFirewallManagementSubnet` | Azure's own management of the firewall, which the Basic tier needs |

## Three identities

| Identity | Used by | In the database |
|---|---|---|
| `id-sensors-setup` | The setup job, and nothing else | Administrator. Makes the two roles below, makes the tables, sets the permissions |
| `id-sensors-ingest` | The ingest service | May read `latest_positions`. May write nothing |
| `id-sensors-worker` | The worker | May add to `positions`. May add to, read and update `latest_positions`. May not read history, delete, or make tables |

No identity has a password or a key. Azure holds each credential and gives the part a
short-lived token, which the part presents to PostgreSQL as its password
(`sensors/app/entra.py`).

The permissions are one table in `sensors/app/setup_database.py`. The setup job applies it,
reads the result back from the database, and fails if the two differ. Tests in
`sensors/tests/test_database_permissions.py` run the same statements against a real
PostgreSQL and confirm what each role is refused.

### Recorded result: the setup job in Azure

One run in West US 2, 12 December 2026 at 00:45 UTC. The job signed in to PostgreSQL with
a token for the setup identity, made the two roles, set the permissions, and printed what
the database reported:

```
Permissions read back from the database:
ingest   positions          none
ingest   latest_positions   SELECT
ingest   may make tables    no
worker   positions          INSERT
worker   latest_positions   INSERT, SELECT, UPDATE
worker   may make tables    no

Setup complete. The permissions match the design.
```

An earlier run failed before it reached the database: the container's ordinary user could
not read the code files. The Dockerfile now sets their permissions itself.

A second run, on a new database at 18:52 UTC the same day, printed the same result.

### Recorded result: reports sent to the service in Azure

One run on 11 December 2026, from one Mac on a home connection to West US 2. A small
load, to check that the parts work together. It is not a load test.

| | |
|---|---|
| Reports sent | 3,000 in 14.6 seconds (about 200 a second) |
| Accepted | 3,000 |
| Refused or failed | 0 |
| Stored | 3,000 |
| Queue at the end | Empty |
| Objects in the store | 1,554 |
| Response time | Median 50.5 ms, 95th percentile 61.1 ms, 99th percentile 311.3 ms |

Each report passed through the ingest service, the Redis queue and the worker into
PostgreSQL. The worker wrote with the worker role. The ingest service read the count back
with the ingest role. Neither holds a password.

The response times include the trip across the internet from the Mac, so they cannot be
compared with the runs on one computer in `sensors/README.md`.

### Recorded result: the lock on the public address

Same session. A request from the allowed home address was answered. A request from a
phone on a mobile network was refused with "access denied".

### Recorded result: the outbound firewall

One session in West US 2 on 12 December 2026. The lab was made and tested without the
firewall, then the firewall was added. The same load was sent each time: 3,000 reports at
about 200 a second, from one Mac.

| Run | Accepted | Stored | Failed | Median response |
|---|---|---|---|---|
| Before the firewall | 3,000 | 3,000 | 0 | 52.6 ms |
| With the firewall | 3,000 | 3,000 | 0 | 57.9 ms |
| After both apps were restarted behind it | 3,000 | 3,000 | 0 | 56.1 ms |

From inside the ingest container, two outbound requests:

| Request | On the allow-list | Result |
|---|---|---|
| `https://mcr.microsoft.com/v2/` | Yes | Answered, status 200 |
| `https://example.com` | No | Connection closed during the TLS handshake |

The firewall's own log for the first hour, counted by name:

| Action | Name | Count |
|---|---|---|
| Deny | `qos.prod.warm.ingest.monitor.core.windows.net` | 454 |
| Deny | `westus2-shared.prod.warm.ingest.monitor.core.windows.net` | 157 |
| Deny | `dc.services.visualstudio.com` | 75 |
| Deny | `gcs.prod.monitoring.core.windows.net` | 35 |
| Deny | `shavamanifestazurecdnprod1.azureedge.net` | 22 |
| Allow | `shavamanifestcusprod1.blob.core.windows.net` | 22 |
| Deny | `shavamanifestcdnprod1.azureedge.net` | 20 |
| Deny | `management.azure.com` | 6 |
| Allow | `mcr.microsoft.com` | 4 |
| Deny | The environment's own health-check name | 3 |
| Deny | `westus2.ext.azurecontainerapps.dev` | 3 |
| Allow | `westus2.login.microsoft.com` | 2 |
| Allow | The lab's registry | 2 |
| Allow | A storage account, matched by `*.blob.core.windows.net` | 2 |
| Allow | `login.microsoftonline.com` | 2 |
| Allow | `packages.aks.azure.com` | 2 |
| Allow | `acs-mirror.azureedge.net` | 2 |
| Deny | `example.com` | 1 |

What this shows:

- The test request to `example.com` is in the log as a deny.
- The allow-list is Microsoft's published list for Container Apps. Ten names that the
  platform tried to reach are not on that list and were refused. All ten belong to
  Microsoft. The apps kept working, and their own log lines kept arriving in the
  workspace. The ten names stay refused until there is a reason to allow one.
- Requests from the Mac to the public address were not affected by the route. Microsoft's
  pages do not say whether they would be.
- The rules for Docker Hub and for `*.identity.azure.net` saw no traffic in this session.

### Recorded result: the registry's private endpoint

Same session, after the firewall tests, with `registry_private = true`.

| Test | Result |
|---|---|
| From the Mac, on the internet: list the images in the registry | Refused, status 403 |
| The registry's settings, read from Azure | Tier Premium, public network access Disabled |
| From inside the ingest container: look up the registry's name | 10.40.0.85, in `snet-endpoints` |
| Restart the worker, which must pull the image again | The platform recorded "Successfully pulled image" at 20:11 UTC. The new worker started and the old one was removed |
| Send the load again | 3,000 accepted, 3,000 stored, 0 failed, median 46.4 ms |

### Recorded result: plain HTTP is turned away

A second session on 12 December 2026. One request to the ingest service over plain HTTP,
from the allowed address:

| Request | Result |
|---|---|
| `https://…/healthz` | Answered: `{"status":"ok"}` |
| `http://…/healthz` | Status 301, pointing to the HTTPS address. Not served |

`allow_insecure_connections = false` is set on the ingest app in `apps.tf`.

### Recorded result: teardown with the firewall on

| Session | What happened |
|---|---|
| First, 12 December | The destroy stopped at the firewall with "AnotherOperationInProgress". The firewall was still running. A second destroy removed the last 8 resources |
| Second, 12 December | With the rules ordered before the firewall and a retry on that error, one destroy removed all 34 resources |

One clean teardown is not proof. The output does not show whether the order or the retry
made the difference. After every session the resource group is checked, and both times it
was gone.

## Choices

- **The database and the apps are deployed into the network.** The registry is reached
  through a private endpoint when `registry_private` is on.
- **The firewall is Microsoft's module. Its rules are not.** The module makes the firewall.
  What the firewall allows is the security decision, so the policy, the rules and the
  route are written in `firewall.tf`.
- **No database password.** Password sign-in is switched off on the server.
- **A setup job, not a person, administers the database.** The database cannot be reached
  from outside the network. The job runs inside it, once, by hand, and its output is kept.
  The setup identity stays the administrator afterwards, and is attached to nothing that
  runs on its own.
- **The public door accepts one address range.** Until senders prove who they are with a
  token, `allowed_source_cidr` is the lock.
- **Redis has no password.** It is reachable only from inside the environment. Worth
  revisiting.
- **Applied in stages.** The first apply creates the registry, network and database. The
  image is built and pushed. The second (`deploy_setup_job = true`) creates the setup job,
  which is then started and read. The third (`deploy_apps = true`) creates the service and
  the worker. The firewall (`deploy_firewall = true`) and the private registry
  (`registry_private = true`) are each added after that, so each is tested against a lab
  that is known to work.

## Cost, and removing the lab

Prices checked in the Azure calculator for West US 2 on 11 December 2026. If everything ran
all month: the database about $16, the registry $5, and three always-on containers up to
about $75 after the free monthly allowance. A session of a few hours costs well under a dollar.

The firewall is the exception. Azure Firewall Basic is $0.40 an hour, which would be about
$288 a month: three times the rest of the lab together. It is off unless
`deploy_firewall` is set, and it must not be left on. The Premium registry tier and the
private endpoint have not been priced here.

So the lab is removed at the end of each session with `terraform destroy`, and made again
the next time. Two safeguards cover the day that step is forgotten: the budget in `budget.tf`,
and a daily cap on log data in `apps.tf`.

## Known limits

This is a lab. These are the places where it is weaker than a production platform, and what
production would do. Each has an issue that holds the plan.

| Limit | What can go wrong | What production would do | Issue |
|---|---|---|---|
| Redis runs as a plain container with no disk | If it restarts, reports waiting in the queue are lost. The promise "every accepted report is stored" holds when the worker stops, not when Redis does | A managed queue that keeps its data, such as Azure Managed Redis with persistence, Service Bus or Event Hubs | [#11](https://github.com/frodriguez-sec/azure-lab/issues/11) |
| Outbound traffic is limited only while the firewall is on | With `deploy_firewall` off, a compromised container could send data anywhere | The firewall on at all times | [#12](https://github.com/frodriguez-sec/azure-lab/issues/12) |
| Ten Microsoft names are refused by the firewall | Microsoft's published list did not include them. Nothing visible failed in one hour. A longer session may show an effect | Find what each name is for, then allow it or keep refusing it for a stated reason | [#13](https://github.com/frodriguez-sec/azure-lab/issues/13) |
| The firewall can refuse to be deleted | On 12 December the first destroy stopped at the firewall with "AnotherOperationInProgress". The firewall is the part that costs the most to leave on. With an order and a retry added, the next teardown finished in one run. One run is not proof | Three clean teardowns in a row, or a confirmed cause. The resource group is checked after every teardown | [#14](https://github.com/frodriguez-sec/azure-lab/issues/14) |
| The image must be built before the registry is closed | `az acr build` sends the code over the registry's public path | Build inside the network, from a pipeline runner there or a registry agent pool | [#26](https://github.com/frodriguez-sec/azure-lab/issues/26) |
| The apps subnet has no network security group | Only the service's own address rule guards the door | Platform rules for Container Apps, then deny the rest | [#17](https://github.com/frodriguez-sec/azure-lab/issues/17) |
| The Redis image comes from Docker Hub by tag | The image behind a tag can change, and the firewall's allow-list has to include Docker Hub | Copy it into the registry and pin it by digest | [#22](https://github.com/frodriguez-sec/azure-lab/issues/22) |
| The door trusts an address | Anything behind that address is trusted | Each sender proves who it is. See the planned device identity design | [#18](https://github.com/frodriguez-sec/azure-lab/issues/18) |
| The setup identity stays database administrator | A standing privilege that is used once | Remove it after setup, or give the role to a group that is empty by default | [#19](https://github.com/frodriguez-sec/azure-lab/issues/19) |
| The setup identity owned the tables | The administrator could not be removed while the server existed, and destroy needed a manual step. The setup job now gives the tables to a role that nothing signs in as. Tested against PostgreSQL 16 on one computer. Not yet run in Azure | One destroy command in Azure, with no manual step, recorded | [#10](https://github.com/frodriguez-sec/azure-lab/issues/10) |
| No database audit log is collected | No record of who did what in the database | PostgreSQL audit logging sent to the log workspace | [#16](https://github.com/frodriguez-sec/azure-lab/issues/16) |
| State is a file on one computer | It holds identifiers in plain text, and a lost disk loses it. Two state backups were searched on 12 December and held no key, password or token. A complete state was not searched | Encrypted, locked state in Azure storage | [#20](https://github.com/frodriguez-sec/azure-lab/issues/20) |
| One region, no standby, default backups | An outage or a mistake means rebuilding | Zone-redundant database, tested restores | [#25](https://github.com/frodriguez-sec/azure-lab/issues/25) |
| The registry's public path is closed only while `registry_private` is on | With it off, sign-in is by Entra identity only, but the network path is open | The private endpoint on at all times | [#26](https://github.com/frodriguez-sec/azure-lab/issues/26) |
| The connection to the queue is not encrypted | The ingest service and the worker talk to Redis in plain text inside the environment | Encryption between the apps, switched on in the environment | [#15](https://github.com/frodriguez-sec/azure-lab/issues/15) |
| Changes are applied from a personal sign-in | One person's account, with standing rights, makes every change | A pipeline identity makes the changes, and each change is reviewed first | [#21](https://github.com/frodriguez-sec/azure-lab/issues/21) |
| No tags, and no policy that refuses a public database | Nothing stops a public database being made by hand | Tags from one place, and an Azure Policy that denies it | [#23](https://github.com/frodriguez-sec/azure-lab/issues/23) |
| The database firewall's deny rule has not been seen to refuse | The allow rule is proven each session. The deny rule has only been read | A connection attempt from another subnet, recorded | [#24](https://github.com/frodriguez-sec/azure-lab/issues/24) |
| The setup job does not notice an identity that was made again | The database role stays tied to the old identity, and sign-in fails | The job compares the two and stops with a clear message | [#28](https://github.com/frodriguez-sec/azure-lab/issues/28) |

## To apply it

A subscription must be registered for each kind of resource before it can hold one. On a
subscription that has not used these services, run this once:

```
for name in Microsoft.Network Microsoft.ContainerRegistry Microsoft.App Microsoft.DBforPostgreSQL Microsoft.OperationalInsights Microsoft.ManagedIdentity; do
  az provider register --namespace "$name" --wait
done
```

Each apply is: plan to a file, read the plan, apply the file, delete the file, then plan
again and expect "No changes".

1. `bash make-tfvars.sh you@example.com` writes `terraform.tfvars` from your own Azure
   sign-in and your current public address. That file is not in git.
2. Apply. This makes the network, the database, the registry, the identities and Redis.
3. Build the image in the registry: `az acr build --registry <name> --image sensors:v1 ../sensors/`.
4. Set `deploy_setup_job = true` and apply. Start the job with the command in the
   `start_setup_job` output, and read what it prints.
5. Set `deploy_apps = true` and apply. The `ingest_url` output is the address of the service.
6. To add the firewall, add `deploy_firewall = true` to `terraform.tfvars` and apply.
   Allow about 10 minutes. From this point the lab costs about $0.40 an hour more.
7. To close the registry, add `registry_private = true` and apply. Do this only after
   step 3.
8. When the session ends, remove the lab. Today this takes two commands, because of the
   fault described below:

   ```
   terraform state rm azurerm_postgresql_flexible_server_active_directory_administrator.setup
   terraform destroy
   ```

   If the destroy stops at the firewall with "AnotherOperationInProgress", run
   `terraform destroy` again. Then confirm that nothing is left. This must print nothing:

   ```
   az group list --query "[?starts_with(name,'rg-sensors')].name" -o tsv
   ```

What the first session taught:

- Validate does not catch everything. The first plan found one setting the provider
  needed (`logs_destination`), and the first read-back found one value Azure chooses
  itself (the availability zone of the database).
- **A known fault: destroy stops partway.** The setup job makes the tables while signed in
  as the setup identity, so that role owns them. Azure then cannot remove the database
  administrator, because PostgreSQL will not drop a role that owns objects. The first
  destroy removed 12 of 25 resources and stopped. The first command above tells Terraform
  to forget the administrator setting. Deleting the server then removes the role with it.
  The proper fix is for the job to create the tables as a group role, so the identity
  owns nothing. Not yet made.
- The role function works when called from the `postgres` database. Microsoft's page
  gives the function and does not name the database.

What the second session taught:

- A published allow-list is a starting point. The firewall's log is the measurement.
- A restart is not proven by a load test. The platform keeps the old copy of an app
  running until the new one is ready, so the old copy can do the work. Read the start
  time of the running copy.
- Teardown has to be checked, not assumed. The first destroy ended with an error and left
  the firewall running.
