"""Collects evidence for NIST SP 800-171 requirement 3.4.3 and saves it as a dated record.

3.4.3: "Track, review, approve or disapprove, and log changes to organizational systems."

The script reads the public record of this repository from the GitHub API: the commits on
main, the pull requests they came through, the reviews on those pull requests, and the
workflow runs. It decides each assessment objective from NIST SP 800-171A from that record
alone, and it writes what it read next to what it decided.

    python3 evidence/collect_3_4_3.py

It changes nothing. It needs no sign-in for a public repository. If the environment has a
GITHUB_TOKEN, the script sends it so that GitHub allows more requests; the token is never
printed or saved.
"""

import hashlib
import json
import os
import platform
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPOSITORY = os.environ.get("EVIDENCE_REPOSITORY", "frodriguez-sec/azure-lab")
BRANCH = "main"
API = "https://api.github.com"
RECORDS = Path(__file__).parent / "records"

REQUIREMENT = "Track, review, approve or disapprove, and log changes to organizational systems."
OBJECTIVES = {
    "3.4.3[a]": "changes to the system are tracked.",
    "3.4.3[b]": "changes to the system are reviewed.",
    "3.4.3[c]": "changes to the system are approved or disapproved.",
    "3.4.3[d]": "changes to the system are logged.",
}
SATISFIED = "satisfied"
OTHER = "other than satisfied"

LIMITS = [
    (
        "The record covers changes made through this repository. It cannot show that nothing "
        "was changed in Azure by hand. A Terraform plan shows that, under requirement 3.4.1."
    ),
    (
        "An automated check on a commit is counted and shown. It is not counted as a review. "
        "A review here means a second person."
    ),
    (
        "One person owns this repository. A pull request that the owner opens and merges has "
        "no second person in it."
    ),
    "This is one requirement. It is a worked example of the method, not an assessment.",
]


def get(path, sources):
    """Returns the decoded answer to one read-only request, following pages."""
    url = f"{API}{path}"
    items = []
    while url:
        request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            request.add_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.load(response)
            link = response.headers.get("Link", "")
        sources.append(url)
        if isinstance(body, dict):
            return body
        items.extend(body)
        url = None
        for part in link.split(","):
            if 'rel="next"' in part:
                url = part.split(";")[0].strip().strip("<>")
    return items


def collect():
    sources = []
    commits = get(f"/repos/{REPOSITORY}/commits?sha={BRANCH}&per_page=100", sources)
    runs = get(f"/repos/{REPOSITORY}/actions/runs?branch={BRANCH}&per_page=100", sources)
    pulls = get(f"/repos/{REPOSITORY}/pulls?state=closed&base={BRANCH}&per_page=100", sources)

    runs_by_commit = {}
    for run in runs.get("workflow_runs", []):
        runs_by_commit.setdefault(run["head_sha"], []).append(
            {"workflow": run["name"], "conclusion": run["conclusion"], "run": run["id"]}
        )

    # For each merged pull request: who opened it, who merged it, who reviewed it.
    pull_of_commit = {}
    for pull in pulls:
        if not pull.get("merged_at"):
            continue
        number = pull["number"]
        detail = get(f"/repos/{REPOSITORY}/pulls/{number}", sources)
        reviews = get(f"/repos/{REPOSITORY}/pulls/{number}/reviews?per_page=100", sources)
        inside = get(f"/repos/{REPOSITORY}/pulls/{number}/commits?per_page=100", sources)
        author = pull["user"]["login"]
        merged_by = (detail.get("merged_by") or {}).get("login")
        others = [r for r in reviews if r["user"] and r["user"]["login"] != author]
        facts = {
            "number": number,
            "opened_by": author,
            "merged_by": merged_by,
            "reviewed_by": sorted({r["user"]["login"] for r in others}),
            "approved_by": sorted(
                {r["user"]["login"] for r in others if r["state"] == "APPROVED"}
                | ({merged_by} if merged_by and merged_by != author else set())
            ),
        }
        for sha in [c["sha"] for c in inside] + [pull.get("merge_commit_sha")]:
            if sha:
                pull_of_commit[sha] = facts

    rows = []
    for commit in commits:
        sha = commit["sha"]
        pull = pull_of_commit.get(sha)
        rows.append(
            {
                "commit": sha,
                "date": commit["commit"]["author"]["date"],
                "author": commit["commit"]["author"]["name"],
                "subject": commit["commit"]["message"].splitlines()[0],
                "pull_request": pull["number"] if pull else None,
                "reviewed_by": pull["reviewed_by"] if pull else [],
                "approved_by": pull["approved_by"] if pull else [],
                "automated_checks": sorted(
                    runs_by_commit.get(sha, []), key=lambda r: (r["workflow"], r["run"])
                ),
            }
        )
    return rows, sources


def decide(rows):
    """Decides each objective from the rows alone. Returns the objectives and the counts."""
    total = len(rows)
    complete = sum(1 for r in rows if r["commit"] and r["date"] and r["author"] and r["subject"])
    reviewed = sum(1 for r in rows if r["reviewed_by"])
    approved = sum(1 for r in rows if r["approved_by"])
    checked = sum(1 for r in rows if r["automated_checks"])
    passed = sum(
        1
        for r in rows
        if r["automated_checks"]
        and all(c["conclusion"] == "success" for c in r["automated_checks"])
    )
    counts = {
        "changes_examined": total,
        "with_identifier_author_date_and_description": complete,
        "reviewed_by_a_second_person": reviewed,
        "approved_by_a_second_person": approved,
        "with_an_automated_check": checked,
        "with_every_automated_check_passed": passed,
    }

    def objective(key, met, basis):
        return {
            "objective": key,
            "determine_if": OBJECTIVES[key],
            "determination": SATISFIED if met else OTHER,
            "basis": basis,
        }

    objectives = [
        objective(
            "3.4.3[a]",
            total > 0 and complete == total,
            f"{complete} of {total} changes on {BRANCH} have an identifier, an author, a date "
            "and a description.",
        ),
        objective(
            "3.4.3[b]",
            total > 0 and reviewed == total,
            f"{reviewed} of {total} changes have a review by a person other than the author. "
            f"{checked} of {total} have an automated check, which is not counted as a review.",
        ),
        objective(
            "3.4.3[c]",
            total > 0 and approved == total,
            f"{approved} of {total} changes have an approval by a person other than the author.",
        ),
        objective(
            "3.4.3[d]",
            total > 0 and complete == total,
            f"The commit history holds all {total} changes and GitHub keeps it. "
            f"{checked} changes also have a workflow run record.",
        ),
    ]
    return objectives, counts


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def build_record(rows, sources, now):
    objectives, counts = decide(rows)
    data = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    return {
        "record": "evidence",
        "requirement": {
            "id": "3.4.3",
            "from": "NIST SP 800-171 Revision 2",
            "text": REQUIREMENT,
        },
        "assessment_procedure": "NIST SP 800-171A, method Examine, object: change control records",
        "collected_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "collected_by": {
            "script": "evidence/collect_3_4_3.py",
            "script_sha256": sha256(Path(__file__).read_bytes()),
            "python": platform.python_version(),
        },
        "scope": {
            "repository": REPOSITORY,
            "branch": BRANCH,
            "newest_change": rows[0]["commit"] if rows else None,
            "oldest_change_date": rows[-1]["date"] if rows else None,
            "newest_change_date": rows[0]["date"] if rows else None,
        },
        "objectives": objectives,
        "counts": counts,
        "limits": LIMITS,
        "changes_sha256": sha256(data),
        "changes": rows,
        "read_from": sources,
    }


def main():
    now = datetime.now(timezone.utc)
    try:
        rows, sources = collect()
    except (urllib.error.URLError, TimeoutError) as error:
        print(f"Collection failed. No record was written. {error}", file=sys.stderr)
        return 1

    record = build_record(rows, sources, now)
    RECORDS.mkdir(exist_ok=True)
    path = RECORDS / f"3.4.3_{now.strftime('%Y-%m-%dT%H%M%SZ')}.json"
    text = json.dumps(record, indent=2) + "\n"
    path.write_text(text)
    with (RECORDS / "SHA256SUMS").open("a") as sums:
        sums.write(f"{sha256(text.encode())}  {path.name}\n")

    print(f"Requirement 3.4.3, {REPOSITORY}, {record['collected_at_utc']}")
    for item in record["objectives"]:
        print(f"  {item['objective']}  {item['determination']:<21} {item['basis']}")
    print(f"Record: {path.relative_to(Path(__file__).parent.parent)}")
    print(f"SHA-256: {sha256(text.encode())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
