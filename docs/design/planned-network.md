# Planned: network

**Status: partly made.** The network, the subnets, the identities and the connections
were made and tested in Azure on 11 and 12 December 2026. The results are in
[`platform/`](../../platform/README.md). The token check at the public address is not
made. This page shows the virtual network, the subnets, and the permitted connections.

The diagram shows the lab with `deploy_firewall` and `registry_private` on. With them
off, the three lower subnets do not exist. The apps then reach the registry on its public
path, and outbound traffic has no limit.

![Network diagram of the sensors platform](diagrams/network-diagram.svg)

## How to read the diagram

The red dashed line is the virtual network. Each blue area is a subnet with its address
range. Each line with a number is a permitted connection. The table in the diagram gives
the protocol and the port of each connection.

## Design decisions

- **One subnet for each purpose.** Azure gives the apps subnet and the database subnet
  each to one service. The subnet can then contain only that service. Azure fixes the
  names of the two firewall subnets.
- **One connection from the internet.** Only the ingest service has a public address.
  Before the token check is in operation, the ingest service accepts connections from
  one source address only.
- **No passwords.** The ingest service and the worker sign in to the database with
  Entra ID identities. Each has its own identity. The ingest identity can read. The
  worker identity can write.
- **Small address ranges.** Each subnet is as large as its service needs, with space
  for growth. A small range is less likely to overlap with a second network.
- **A firewall on the database subnet.** It permits TCP/5432 from the apps subnet only.
- **Outbound traffic goes through a firewall.** A route on the apps subnet sends all
  traffic that leaves the network to the firewall. The firewall permits HTTPS to a list
  of names and refuses all others. Traffic to the database and to the private endpoint
  stays in the network and does not go through the firewall.
- **The registry is reached at a private address.** A private endpoint gives the
  registry an address in the network. The public path of the registry is closed.

The reasons are in decision records
[6](../decisions/0006-address-ranges-sized-to-need.md),
[7](../decisions/0007-three-identities-and-a-setup-job.md),
[11](../decisions/0011-outbound-traffic-goes-through-a-firewall.md) and
[12](../decisions/0012-the-registry-gets-a-private-endpoint-by-switch.md).

## What the diagram does not contain

The diagram contains no tenant identifiers, no public addresses, and no resource names
from a deployment. The address ranges are private ranges. The ports are the
standard ports of each protocol.

For a production system, control the access to a diagram of this type. It gives an
attacker data about the network.

## Related pages

- [Parts of the system](planned-azure-deployment.md)
- [Data flow](planned-data-flow.md)
- [Terms](terms.md)
