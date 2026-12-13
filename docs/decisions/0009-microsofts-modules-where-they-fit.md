# 9. Microsoft's verified modules where they fit, and read before use

**Decided:** 2026-12-12

## Context

Microsoft publishes verified Terraform modules for most Azure resources. A company would
normally start from these, or from its own approved modules.

The lab uses version 5 of the `azurerm` provider. When the modules were read for this lab
in December 2026, those for PostgreSQL, the container registry, the Container Apps job and
the firewall policy each needed a version below 5, so they cannot be used here. The
firewall module does not have that limit.

## Decision

- The firewall is made by Microsoft's module, at a fixed version.
- Everything else is written directly. Each resource is compared with the module for the
  same resource, and each difference is fixed or recorded.
- A module's defaults are read before it is used. They are not assumed to be safe.
- Every module call sets `enable_telemetry = false`.

## Why

A module is worth using where its value is in getting many settings right. The firewall
is that case. The firewall's rules are the security decision, so they stay written out in
`firewall.tf`. See [decision 11](0011-outbound-traffic-goes-through-a-firewall.md).

Reading the modules found three defaults that are weaker than the lab's settings:

| Module | Default | The lab |
|---|---|---|
| PostgreSQL | A firewall rule that allows every address | No public access. The server is in the network |
| PostgreSQL | Password sign-in is on unless it is set otherwise | Password sign-in is off |
| Container registry | Public network access is on | Off when `registry_private` is on |

The log workspace module also reads the workspace's two shared keys into Terraform's
state unless it is told not to. Not yet checked: whether the lab's own workspace resource
does the same.

A module with telemetry on adds a deployment record at subscription level, outside the
lab's resource group. The check after each session is that the resource group is gone.
Nothing the lab makes should be outside it.

## What it costs

More lines to maintain. A later improvement in a module does not arrive by itself, so the
comparison must be done again when the modules change.

## How it is checked

A search of `platform/` for `enable_telemetry` shows one line for each module call, each
`false`. The module version is fixed in `firewall.tf`.

Not yet in this repository: the comparison itself, resource by resource. Issue
[#29](https://github.com/frodriguez-sec/azure-lab/issues/29) holds that work.
