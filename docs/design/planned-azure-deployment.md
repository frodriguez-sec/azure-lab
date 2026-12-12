# Planned: `sensors/` in Azure

**Status: partly made.** `sensors/` operated in Azure on 11 December 2026. The results
are in [`platform/`](../../platform/README.md). The token check at the public address is
not made. This page shows the parts of the system in Azure and the connections between
them.

![Container diagram of the sensors platform](diagrams/container-diagram.svg)

## How to read the diagram

The diagram is a C4 container diagram. Each box is one part of the system or one
external system. Each line has a number. The table in the diagram tells you what occurs
on each line.

## Design decisions

- **One public address.** Only the ingest service has a public address. The queue and
  the database accept connections only from the private network. Thus a password alone
  does not give an attacker access to them.
- **No private endpoints.** Azure puts Container Apps and PostgreSQL directly into the
  subnets. The result is the same: these parts have no public address. A private
  endpoint has an hourly price, and this design uses none.
- **A queue between the ingest service and the database.** The ingest service stays fast
  when the database is slow. When the queue is full, the ingest service does not accept
  more reports. Refer to [decision 4](../decisions/0004-ingest-refuses-work-when-full.md).
- **Terraform makes and removes all the parts.** After a test, you can remove the
  deployment and make it again with the same result. This keeps the price of the lab
  low.

## Items to decide

- The method that each part uses to sign in to PostgreSQL. Each part must have its own
  identity, only the necessary permissions, and no password.
- Redis as a container, or the Redis service that Azure manages.
- The prices. Get the prices from the Azure calculator before you apply the design.

## Related pages

- [Network](planned-network.md): the subnets, the address ranges, and the ports.
- [Receiver identity](planned-device-identity.md): the sequence of the sign-in steps.
- [Data flow](planned-data-flow.md): where the system examines data.
- [Terms](terms.md): the names that these pages use.
