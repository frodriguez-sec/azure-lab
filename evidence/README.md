# Evidence

[The 800-171 sample](../docs/compliance/800-171-map.md) is a map. It says where to look.
This folder holds the other half: a check that reads the system, decides, and keeps a
dated record of what it read.

There is one check. It is a worked example of the method, not an assessment.

## The check: requirement 3.4.3

> Track, review, approve or disapprove, and log changes to organizational systems.

NIST SP 800-171A gives this requirement four assessment objectives. The script decides
each one from the public record of this repository: the commits on `main`, the pull
requests, the reviews and the workflow runs.

| Objective | Determine if | How the script decides |
|---|---|---|
| 3.4.3[a] | Changes to the system are tracked | Each change has an identifier, an author, a date and a description |
| 3.4.3[b] | Changes to the system are reviewed | Each change has a review by a person other than its author |
| 3.4.3[c] | Changes to the system are approved or disapproved | Each change has an approval by a person other than its author |
| 3.4.3[d] | Changes to the system are logged | The history holds each change, and GitHub keeps it |

The answers use the words of 800-171A: "satisfied" and "other than satisfied".

## Run it

Needs Python 3.10 or newer and nothing else. It changes nothing and needs no sign-in.

```
python3 evidence/collect_3_4_3.py
```

It prints the four answers and writes one file to `records/`.

## What a record holds

- The requirement, the objective and the answer, with the numbers behind each answer.
- The time of collection in UTC, and the SHA-256 of the script that collected it.
- Each change that was examined: commit, date, author, pull request, who reviewed it,
  who approved it, and its automated checks.
- The addresses the script read from, so that a person can read the same record.
- A SHA-256 of the list of changes. The SHA-256 of the whole file goes in
  `records/SHA256SUMS`.

Records are committed. A record that is changed later no longer matches its line in
`SHA256SUMS`, and the commit history shows when each one was added.

## What the first record shows

Two objectives are satisfied and two are not. One person owns this repository, so no
change has a second person's review. The check reports that. A check that can only say
"satisfied" is not a check.

Production would close the gap with a rule on `main` that requires a pull request and an
approval from a second person. The same script would then show the answer change.

## Limits

- The record covers changes made through this repository. It cannot show that nothing
  was changed in Azure by hand. A Terraform plan shows that, under requirement 3.4.1.
- An automated check is counted and shown. It is not counted as a review.
- The script runs when a person runs it. A schedule is the next step.
- This is one requirement of 110.
