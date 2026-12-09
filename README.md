# azure-lab

Terraform for my personal Azure lab. This is independent work on my own tenant and my own
time. It is not affiliated with any employer or client, and it contains no employer or
client material.

Each folder is one piece that can be planned and applied on its own.

| Folder | What it creates |
|---|---|
| `monitoring/` | Connects Datadog to the Azure subscription, read-only, with no stored secret, and alerts when logs stop arriving in Sentinel |
| `sensors/` | A Python service that receives position reports through a Redis queue into PostgreSQL, and a simulator that load tests it with invented data. Runs on one machine; not deployed |
| `docs/decisions/` | One short page per decision: what was chosen, why, and how it is checked |
| `docs/design/` | Planned work, drawn before it is built: the parts, the network, the data flow and how each receiver gets its own identity |

## What `monitoring/` builds

```mermaid
flowchart LR
    TF[Terraform] -->|creates| APP[App registration<br/>in Entra]
    TF -->|creates| CRED[Federated credential<br/>no secret]
    TF -->|assigns| ROLE[Monitoring Reader<br/>one subscription]
    TF -->|registers| DD[Datadog integration]
    CRED --- APP
    ROLE --- APP
    DD -->|short-lived token| APP
    APP -->|read-only| AZ[Azure resources<br/>and metrics]
```

Every push is checked by a workflow that runs `terraform fmt` and `terraform validate`. It
uses no credentials and cannot change anything.

## What `sensors/` builds, and what is planned

Solid boxes exist and are tested. Dashed boxes are planned and not built.

```mermaid
flowchart LR
    SIM[Simulator<br/>invented reports] -->|batches| API[Ingest service]
    API --> Q[Queue with a limit<br/>Redis stream]
    Q --> W[Worker<br/>separate process]
    W --> S[PostgreSQL<br/>history and latest position]
    API -->|503 when full| SIM
    HW[Receivers]:::planned -.-> API
    ACA[Azure Container Apps<br/>created by Terraform]:::planned -.-> API
    PGA[Azure Database for PostgreSQL<br/>private network]:::planned -.-> S
    classDef planned stroke-dasharray: 5 5
```

Every push runs the linter and the tests in `sensors/`. See [sensors/README.md](sensors/README.md).

The planned Azure deployment is drawn in [docs/design/](docs/design/planned-azure-deployment.md).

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
