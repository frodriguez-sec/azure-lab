# Planned: data flow and trust boundaries

**Status: planned. Not made.** This page shows where data goes in the system and where
trust changes.

![Data flow diagram of the sensors platform](diagrams/data-flow.svg)

## How to read the diagram

- A rectangle is a system or a person that is external to the system.
- A circle is a process. A process changes data or moves data.
- Two parallel lines are a data store. A data store keeps data.
- A line with a letter is a data flow. The table in the diagram tells you what moves.
- A red dashed line is a trust boundary. Data that goes across a trust boundary gets a
  check.

## Flows that go across a trust boundary

Flows B, C, D, I, and K go across a trust boundary. The table in the diagram shows what
examines each of these flows.

Container Apps examines three things in each access token:

- Entra ID signed the token.
- The token is for this service.
- The token is in its time limit.

Flows E to H and flow J stay in the Azure private network. Redis and PostgreSQL have no
public address. Thus an external system cannot send data to them or read data from
them.

## What the diagram does not show

- The sequence of the steps. Refer to [Receiver identity](planned-device-identity.md).
- The location of each part. Refer to [Parts of the system](planned-azure-deployment.md)
  and [Network](planned-network.md).
- The meaning of each name. Refer to [Terms](terms.md).
