# azure-lab

A small platform on Azure that takes position reports from sensors. I built it to show
how I work: infrastructure as code, no stored secrets, a test on every change, and
evidence that a reviewer can check. All data in it is invented.

This is independent work on my own tenant and my own time. It is not affiliated with any
employer or client, and it contains no employer or client material.

## Start here

| To see | Read |
|---|---|
| What happens when a part stops under load | [The measured run](sensors/README.md#measured-the-worker-stopped-under-load) |
| Why each choice was made, and how it is checked | [Decisions](docs/decisions/) |
| The service in Azure: Terraform, recorded results and known limits | [`platform/`](platform/) |
| The Azure design, drawn before it was built | [Design](docs/design/planned-azure-deployment.md) |
| How the platform is watched: Datadog, defined in Terraform | [`monitoring/`](monitoring/) |
| What is not done yet, and the plan for each | [Open issues](https://github.com/frodriguez-sec/azure-lab/issues) |
| How security requirements map to evidence | [NIST SP 800-171 sample](docs/compliance/800-171-map.md) |
| One requirement checked by a script, with a dated record kept | [`evidence/`](evidence/) |

## What exists today

![Block diagram of what exists today](docs/design/diagrams/as-built.svg)

One result from it. With the worker stopped while 5,000 reports a second arrived, the
service refused what it could not hold, stored every report it had accepted, and kept
its 99th-percentile response time under 10 ms.

## Why these pieces

- **Sensors.** A steady, high-rate stream forces real decisions about queues, overload
  and duplicates. Aircraft and drone position reports are broadcast in public formats, so
  the service accepts realistic shapes without using anyone's data.
- **Terraform.** The environment can be read, reviewed, removed and built again the same
  way. A change is a difference between two files that anyone can read.
- **Datadog.** A platform has to be watched. The first alert covers the failure that
  hides all the others: logs stop arriving.

## Built and planned

| Part | State | Where |
|---|---|---|
| Datadog connected to Azure: read-only, one subscription, no stored secret | Applied in my tenant | [`monitoring/`](monitoring/) |
| Alert when logs stop arriving in Microsoft Sentinel | Applied. Not yet test-fired | [`monitoring/alerts.tf`](monitoring/alerts.tf) |
| Python ingest service with a queue, a worker and a database | Tested on one machine and on every push | [`sensors/`](sensors/) |
| Simulator that sends invented reports and sends refused ones again | Tested | [`sensors/simulator/`](sensors/simulator/) |
| Lint, format and tests on every push | Running | [`.github/workflows/`](.github/workflows/) |
| The service in Azure on a private network, with one identity for each part and no passwords | Applied and tested in my tenant, then removed. Made again for each session | [`platform/`](platform/), [Network](docs/design/planned-network.md) |
| An outbound firewall with an allow-list, and a private endpoint for the registry | Applied and tested in my tenant, then removed. An allowed name was reached and another was refused | [`platform/firewall.tf`](platform/firewall.tf), [results](platform/README.md#recorded-result-the-outbound-firewall) |
| A token check at the public address | Planned. Today the address accepts one source range | [Design](docs/design/planned-azure-deployment.md) |
| An identity for each receiver, with its key in a security chip | Planned | [Receiver identity](docs/design/planned-device-identity.md) |
| Checks on each Terraform plan, tied to 800-171 requirements | Planned | [800-171 sample](docs/compliance/800-171-map.md) |
| Real receivers in place of the simulator | Planned | |

## How changes are made

1. `terraform plan "-out=plan.tfplan"` and read the plan.
2. `terraform apply "plan.tfplan"` applies exactly what was read.
3. `terraform plan` again. "No changes" is the read-back.
4. Delete the saved plan. It can contain the keys passed in as variables.

State, saved plans and real values (`*.tfvars`) stay off git. Datadog keys are read from
the shell environment and are never written to a file.

A workflow checks each push to `monitoring/` with `terraform fmt` and
`terraform validate`. Another runs the linter and all tests for each push to `sensors/`,
against a real Redis and PostgreSQL. Neither uses credentials or can change anything.

## What is deliberately left out

Datadog's generated setup also offers read access to the whole directory (users, groups,
apps, policies) through Microsoft Graph. Monitoring Azure resources does not need it, so
it is not granted here.

No license is granted. This repository is published to be read.
