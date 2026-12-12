# platform

**Status: applied, tested and removed on 11 December 2026.** The lab is made in Azure for
a session and removed at the end of it, so nothing here is running now. The results of
that session are recorded below.

Terraform for running `sensors/` in Azure, following
[the design](../docs/design/planned-azure-deployment.md). The design also has a token
check at the public address. That part is not made yet.

## What it creates

| File | What it creates |
|---|---|
| `network.tf` | A resource group, one private network, a subnet each for Container Apps and PostgreSQL, and the private name zone the database is found through |
| `database.tf` | Three identities (setup, ingest, worker), and a PostgreSQL server inside the network with no public access and no passwords: sign-in is by Entra identity only |
| `registry.tf` | A container registry with its admin account off, and permission for each identity to pull from it and nothing more |
| `apps.tf` | A log workspace, the Container Apps environment inside the network, Redis reachable only from inside it, the database setup job, the ingest service as the one public door, and the worker with no door |
| `budget.tf` | A monthly budget on the resource group that sends email at 50, 80 and 100 percent. A warning only: Azure does not stop spending |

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

## Choices

- **Deployed into the network, with no private endpoints.** Same isolation, no hourly charge per endpoint.
- **No database password.** Password sign-in is switched off on the server.
- **A setup job, not a person, administers the database.** The database cannot be reached
  from outside the network. The job runs inside it, once, by hand, and its output is kept.
  The setup identity stays the administrator afterwards, and is attached to nothing that
  runs on its own.
- **The public door accepts one address range.** Until senders prove who they are with a
  token, `allowed_source_cidr` is the lock.
- **Redis has no password.** It is reachable only from inside the environment. Worth
  revisiting.
- **Three applies.** The first creates the registry, network and database. The image is
  built and pushed. The second (`deploy_setup_job = true`) creates the setup job, which is
  then started and read. The third (`deploy_apps = true`) creates the service and the worker.

## Cost, and removing the lab

Prices checked in the Azure calculator for West US 2 on 11 December 2026. If everything ran
all month: the database about $16, the registry $5, and three always-on containers up to
about $75 after the free monthly allowance. A session of a few hours costs well under a dollar.

So the lab is removed at the end of each session with `terraform destroy`, and made again
the next time. Two safeguards cover the day that step is forgotten: the budget in `budget.tf`,
and a daily cap on log data in `apps.tf`.

## Known limits

This is a lab. These are the places where it is weaker than a production platform, and what
production would do.

| Limit | What can go wrong | What production would do |
|---|---|---|
| Redis runs as a plain container with no disk | If it restarts, reports waiting in the queue are lost. The promise "every accepted report is stored" holds when the worker stops, not when Redis does | A managed queue that keeps its data, such as Azure Managed Redis with persistence, Service Bus or Event Hubs |
| Nothing limits outbound traffic | A compromised container could send data anywhere | A NAT gateway with a fixed address, or a firewall with an allow-list |
| The apps subnet has no network security group | Only the service's own address rule guards the door | Platform rules for Container Apps, then deny the rest |
| The Redis image comes from Docker Hub by tag | The image behind a tag can change | Copy it into the registry and pin it by digest |
| The door trusts an address | Anything behind that address is trusted | Each sender proves who it is. See the planned device identity design |
| The setup identity stays database administrator | A standing privilege that is used once | Remove it after setup, or give the role to a group that is empty by default |
| The setup identity owns the tables | The administrator cannot be removed while the server exists, and destroy needs a manual step | The setup job creates the tables as a group role |
| No database audit log is collected | No record of who did what in the database | PostgreSQL audit logging sent to the log workspace |
| State is a file on one computer | It holds identifiers and the log workspace keys in plain text | Encrypted, locked state in Azure storage |
| One region, no standby, default backups | An outage or a mistake means rebuilding | Zone-redundant database, tested restores |
| The registry accepts connections from the internet | Sign-in is by Entra identity only, but the network path is open | A private endpoint, which needs the Premium tier |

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
6. When the session ends, remove the lab. Today this takes two commands, because of the
   fault described below:

   ```
   terraform state rm azurerm_postgresql_flexible_server_active_directory_administrator.setup
   terraform destroy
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
