# Planned: each receiver has its own identity

**Status: planned. Not made.** At this time, the ingest service accepts reports from all
senders that can connect to it. In this design, each receiver has its own identity.

A TPM keeps the private key of the receiver. A TPM is a security chip. It signs data,
but it does not release the private key.

## How to read the diagrams

The two diagrams are UML sequence diagrams. Read them from top to bottom. Each column is
one part or one external system. A solid line is a request. A dashed line is a response.

## Correct token

![Sequence diagram: correct token](diagrams/device-identity-correct-token.svg)

## Incorrect token, or no token

![Sequence diagram: incorrect token](diagrams/device-identity-incorrect-token.svg)

## Why Container Apps examines a token that Entra ID made

Entra ID makes the token. Container Apps does not see this step. It sees only a request
that has text attached. All senders can attach text. Thus Container Apps examines each
token.

| Check | What the check prevents |
|---|---|
| Did Entra ID sign the token? | A token that an attacker made |
| Is the token for this service? | A correct token that Entra ID made for a different service |
| Is the token in its time limit? | A token from an earlier time. For example, a token that an attacker recorded from the network last week |

A token is correct only if all three results are correct. Container Apps rejects a
request that has no token.

## How the identity operates

Do this procedure one time for each receiver:

1. Tell the TPM to make a key pair.
2. Record the public key in Entra ID as the credential of the receiver.

The private key stays in the TPM. There is no copy of the private key.

Each hour, the sender gets a new access token (steps 1 to 4 in the first diagram). The
sender attaches the token to each batch of reports (step 5). The ingest service reads
the name of the receiver from the token. Thus a receiver cannot use the name of a
different receiver.

## What an attacker gets

| Attack | Result |
|---|---|
| The attacker makes a copy of the storage card of the receiver | Nothing that the attacker can use. The private key is in the TPM, not on the card |
| The attacker records an access token from the network | Access as that one receiver, for a maximum of one hour |
| The attacker gets the receiver | Access as that one receiver, until you disable its identity in Entra ID. This has no effect on the other receivers |

## Design decisions

- **One identity for each receiver.** If all receivers use one key, an attacker who gets
  one receiver gets access as all receivers. You also cannot stop only one receiver.
- **The TPM makes the key.** There is no time at which a person or software can make a
  copy of the key.
- **Tokens with a short life.** Only the token goes with the data. The token becomes
  incorrect after one hour.
- **Container Apps examines the token.** An error in the ingest service cannot give
  access to a sender that has no token.
- **The token gives the name of the sender.** The name comes from the token, not from a
  field that the sender fills.

## Items to decide

- **The TPM signature.** The Microsoft documentation says that the signed request must
  use the PS256 algorithm. PS256 is an RSA signature, and a TPM can make RSA signatures.
  The secure elements with the lowest price make only elliptic-curve signatures. Thus
  they are not applicable. Not tested: Entra ID accepts the PS256 signature from a
  TPM.
- **A first version without a TPM.** A certificate in a file on the receiver can show
  that the full sequence operates. Then one change moves the key into a TPM. The
  repository will show the system before and after this change.
- **Replacement of the certificate.** The method to replace the certificate in Entra ID
  before its end date, with no visit to the receiver.
- **The location of the token check.** This design uses the sign-in check that Container
  Apps supplies. Not tested: this check accepts this type of token, and it sends
  error 401 as the diagram shows.

## Related pages

- [Parts of the system](planned-azure-deployment.md)
- [Data flow](planned-data-flow.md)
- [Terms](terms.md)
