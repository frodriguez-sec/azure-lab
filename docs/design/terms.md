# Terms and rules for the design pages

## Writing rules

The design pages are in the style of ASD-STE100 Simplified Technical English. This is
not a claim of compliance with that specification.

- Each sentence in a description has a maximum of 25 words.
- Each instruction has a maximum of 20 words and tells you to do one thing.
- Each paragraph has one topic.
- The verbs are in the active voice.
- One name applies to one thing. One thing has one name.
- The pages use no contractions.

These pages also use two words that are not in the STE dictionary: "planned" and
"price".

## Names

| Name | Meaning |
|---|---|
| Access token | Signed data from Entra ID. It shows that the sender has an identity and for which service the token is |
| Batch | A group of reports that goes through the system as one item |
| Certificate | A public key with the name of its owner. Entra ID keeps one for each receiver |
| Container Apps | The Azure service that operates the containers and examines access tokens |
| Container registry | The Azure service that keeps the container images |
| Data store | A part that keeps data |
| Database | The PostgreSQL service that keeps all reports and the latest position of each object |
| Entra ID | The Microsoft identity service. It makes access tokens |
| Identity | A record in Entra ID for one receiver or one part of the system |
| Ingest service | The part that accepts reports, puts them in the queue, and gives the latest positions |
| Key pair | A private key and a public key that operate together. The private key signs. The public key shows that the signature is correct |
| Object | An aircraft or a drone that a report is about |
| Process | A part that changes data or moves data. Data flow diagrams use this name |
| Port | The number that identifies a service on a network address |
| Queue | The Redis service that keeps batches until the worker gets them |
| Receiver | A device that hears aircraft or drone signals. It contains the sender and a TPM |
| Report | One position of one object at one time |
| Request | A message that one system sends to a different system to get data or to give data |
| Response | The message that a system sends back after a request |
| Sender | The software on a receiver that sends reports |
| Signature | Data that a private key makes. It shows who sent a message |
| Subnet | A range of addresses in a virtual network |
| TPM | Trusted Platform Module. A security chip that makes and keeps a private key |
| Trust boundary | A line between two areas that have different owners or different controls |
| Viewer | A person or a system that gets the latest positions |
| Virtual network | A private network in Azure |
| Worker | The part that gets batches from the queue and writes them to the database |

## Technical verbs

| Verb | Meaning |
|---|---|
| Disable | To stop an identity in Entra ID. The identity stays in Entra ID, but it gets no tokens |
| Encrypt | To change data so that only the owner of a key can read it |
| Sign | To make a signature with a private key |
| Sign in | To show an identity to a service and get access |

## Drawing rules

Each diagram uses one of these notations:

| Question that the diagram answers | Notation |
|---|---|
| What are the parts? | C4 container diagram |
| Where are the parts in the network? | Network diagram |
| In what sequence do the steps occur? | UML sequence diagram |
| Where does trust change? | Data flow diagram with trust boundaries |

All diagrams obey the same rules:

- Lines are straight and turn at right angles.
- Lines do not go across other lines.
- Each line has a number or a letter. A table gives its meaning.
- Each diagram has a key and a title block.
- The title block gives the status, the notation, the date, and the revision.
- Grey shows external systems. Blue shows parts of the system. Red shows boundaries.

To make the diagrams again, do this:

```
cd docs/design/diagrams
python3 draw.py
```
