"""Prepare public evidence, record curator decisions and replay the credit history."""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit

import evidence
from ranking import rank_rows
from roundcheck import (
    MAX_ANSWER,
    MAX_PACKET,
    alias,
    encode,
    fields,
    fingerprint,
    read,
    receipt,
)
from verify import load, require

PROTOCOL = "science-engine/research-1"


def context(name, data):
    task = data["challenges"].get(name)
    require(task and task["kind"] == "evidence", "unknown investigation")
    return dict(
        protocol=PROTOCOL,
        id=name,
        project=task["project"],
        question_sha256=receipt(task["project"]),
        dataset=task["dataset"],
        dataset_record_sha256=receipt(data["datasets"][task["dataset"]]),
        fields=list(evidence.FIELDS),
    )


def validate_context(spec):
    fields(
        spec,
        {
            "protocol",
            "id",
            "project",
            "question_sha256",
            "dataset",
            "dataset_record_sha256",
            "fields",
        },
    )
    require(
        spec["protocol"] == PROTOCOL and spec["fields"] == list(evidence.FIELDS),
        "unsupported investigation format",
    )
    for key in ("id", "dataset"):
        require(
            type(spec[key]) is str
            and re.fullmatch("[a-z0-9][a-z0-9-]{1,63}", spec[key]),
            "invalid catalog ID",
        )
    evidence.validate(spec["id"], spec["project"])
    require(
        receipt(spec["project"]) == spec["question_sha256"], "wrong question version"
    )
    fingerprint(spec["dataset_record_sha256"])


def check_proposal(spec, version, token, record):
    fingerprint(token)
    fields(record, {"context_sha256", "proposal", "relation"})
    require(record["context_sha256"] == version, "question or source changed")
    require(token == receipt(record), "proposal does not match its receipt")
    body = record["proposal"]
    fields(body, set(evidence.FIELDS))
    alias(body["handle"])
    evidence.validate_proposal(spec["question_sha256"], body["handle"], body)
    url = urlsplit(body["source"])
    require(
        url.netloc == url.hostname
        and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", url.hostname)
        and not any(c in body["source"] for c in ("?", "#", "\\"))
        and body["source"].isascii(),
        "use a permanent public HTTPS citation without credentials, port, query or fragment",
    )
    relation = record["relation"]
    if relation is not None:
        fields(relation, {"kind", "receipt"})
        require(
            relation["kind"] in ("supports", "challenges", "corrects"),
            "invalid relation",
        )
        fingerprint(relation["receipt"])
    return body["handle"]


def summarize(spec, proposals, decisions, *, mine=None, previous=None):
    """Replay the entire decision sequence. Only the latest decision gives credit."""
    validate_context(spec)
    require(
        type(proposals) is dict and type(decisions) is list, "invalid research record"
    )
    version = receipt(spec)
    handles = {}
    aliases = {}
    for token, record in proposals.items():
        handle = check_proposal(spec, version, token, record)
        require(
            aliases.setdefault(handle.lower(), handle) == handle, "inconsistent alias"
        )
        handles[token] = handle
        if record["relation"]:
            require(
                record["relation"]["receipt"] in proposals, "missing related proposal"
            )
    if mine is not None:
        require(mine in proposals, "your proposal is missing")
    head = version
    retained = previous is None or previous == head
    latest = {token: dict(outcome="pending", credit=None) for token in proposals}
    credits = {}
    for index, event in enumerate(decisions, 1):
        fields(
            event, {"previous", "receipt", "reviewer", "reason", "outcome", "credit"}
        )
        require(event["previous"] == head, "broken decision history")
        token = event["receipt"]
        fingerprint(token)
        require(token in proposals, "missing proposal")
        alias(event["reviewer"])
        require(
            event["reviewer"].lower() != handles[token].lower(),
            "cannot review your own proposal",
        )
        outcome, credit = event["outcome"], event["credit"]
        evidence.validate_decision(outcome, event["reason"], credit)
        prior = latest[token]
        require(outcome != prior["outcome"], "unchanged decision")
        if prior["credit"]:
            require(outcome == "withdrawn", "withdraw existing credit first")
            del credits[prior["credit"]]
        else:
            require(outcome != "withdrawn", "only accepted credit can be withdrawn")
        if credit:
            require(credit not in credits, "observation already credited")
            credits[credit] = token
        latest[token] = dict(outcome=outcome, credit=credit, decision=index)
        head = receipt(event)
        retained |= previous == head
    require(retained, "saved decision history is missing")
    contributions = {}
    for credit, token in sorted(credits.items()):
        contributions.setdefault(handles[token], {})[credit] = token
    rows = [
        dict(handle=h, observations=len(items), receipts=items)
        for h, items in contributions.items()
    ]
    rows.sort(key=lambda r: (-r["observations"], r["handle"].lower()))
    return dict(head=head, latest=latest, rankings=rank_rows(rows, "observations"))


def replay(report, *, mine=None, previous=None):
    fields(report, {"context", "proposals", "decisions", "summary"})
    summary = summarize(
        report["context"],
        report["proposals"],
        report["decisions"],
        mine=mine,
        previous=previous,
    )
    require(
        encode(summary) == encode(report["summary"]),
        "published research credit differs",
    )
    return summary


def prose(value):
    # Render participant text literally, including Markdown images and raw HTML.
    return re.sub(r"[&<>\\`*_{}\[\]()#+!|@~:$]", lambda m: f"&#{ord(m[0])};", value)


def review_note(task):
    if "review_window" not in task:
        return []
    w = task["review_window"]
    return [
        f"**Review plan from {prose(w['team'])}** · Up to {w['capacity']} responses. Submit by {w['submit_by']} UTC. Reply planned by {w['respond_by']} UTC.",
        "",
        prose(w["decision"]),
        "",
        "Check the latest release before starting. Capacity is a project estimate. No reservation is made.",
        "",
    ]


def render(report, repository=None, priority=None, view=None, profiles=()):
    """A readable view of exactly the same record used by the offline checker."""
    spec = report["context"]
    question = spec["project"]
    name = spec["id"]
    contact = (
        f"https://github.com/{repository}/issues/new?template=evidence.yml"
        if repository
        else "../../../RESEARCH.md"
    )
    summary = report["summary"]
    proposals = report["proposals"]
    lines = [
        f"# {prose(question['title'])}",
        "",
        prose(question["question"]),
        "",
        f"[Share evidence or request another review]({contact}) · [Source dataset](../../../datasets/{spec['dataset']}.json) · [Agent record]({name}.json) · [How review works](../../../RESEARCH.md)",
        "",
    ]
    if priority:
        lines.extend(
            [
                "## Next test",
                "",
                *(
                    [f"**{prose(priority['title'])}**", ""]
                    if priority["title"] != question["title"]
                    else []
                ),
                prose(priority["test"]),
                "",
                "**If supported** · " + prose(priority["if_yes"]),
                "",
                "**If contradicted** · " + prose(priority["if_no"]),
                "",
                "**When to stop** · " + prose(priority["stop"]),
                "",
                *review_note(priority),
            ]
        )
    lines += [
        "## What we already know",
        "",
        *["- " + prose(item) for item in question["already_known"]],
        "",
        "## How to check a claim",
        "",
        *(
            [prose(question["method"]), ""]
            if not priority or priority["test"] != question["method"]
            else []
        ),
        prose(question["acceptance"]),
        "",
        prose(question["limits"]),
        "",
        "## Credit",
        "",
        prose(question["credit"]),
        "",
    ]
    for row in summary["rankings"]:
        lines.append(
            f"- Rank {row['rank']} · `{row['handle']}` · {row['observations']} credited"
        )
    if not summary["rankings"]:
        lines.append("No observations have been credited.")
    if not proposals:
        lines.extend(["", "No public proposals yet."])
    history = {}
    for i, event in enumerate(report["decisions"], 1):
        history.setdefault(event["receipt"], []).append((i, event))

    def link(token):
        return f"[`{token[:12]}`](../../../observations/{name}/{token}.json)"

    for token, record in sorted(
        proposals.items(), key=lambda item: (bool(item[1]["relation"]), item[0])
    ):
        proposal = record["proposal"]
        status = summary["latest"][token]["outcome"]
        lines.extend(
            [
                "",
                f"## Record {token[:12]}",
                "",
                f"**{status.title()}** · `{proposal['handle']}` · Receipt {link(token)}",
                "",
            ]
        )
        if record["relation"]:
            rel = record["relation"]
            lines.extend([f"{rel['kind'].title()} {link(rel['receipt'])}", ""])
        url = quote(proposal["source"], safe=":/%~-,._")
        lines.extend(
            [
                prose(proposal["claim"]),
                "",
                f"[Cited source]({url}) · {prose(proposal['locator'])}",
                "",
                "**Method** · " + prose(proposal["method"]),
                "",
                "**Uncertainty** · " + prose(proposal["uncertainty"]),
            ]
        )
        if token in profiles:
            lines.extend(
                [
                    "",
                    f"[Contribution profile](../agents/@{proposal['handle'].lower()}.json)",
                ]
            )
        for key, item in (view or {}).get(token, {}).get("uses", {}).items():
            label = "Current test" if item["current_test"] else "Earlier test"
            lines.extend(
                [
                    "",
                    f"**How this shaped the investigation** · {label}",
                    "",
                    prose(item["title"]),
                    "",
                    prose(item["reason"]),
                    "",
                    f"[Project rationale and evidence]({name}/uses.json) · `{key[:12]}`",
                ]
            )
        for i, event in history.get(token, []):
            credit = f" · `{event['credit']}`" if event["credit"] else ""
            lines.extend(
                [
                    "",
                    f"**Decision {i}** · `{event['reviewer']}` · {event['outcome']}{credit}",
                    "",
                    prose(event["reason"]),
                ]
            )
    return ("\n".join(lines) + "\n").encode()


def folder(base, group, name):
    dest = base / group / name
    require(
        not dest.parent.is_symlink() and not dest.is_symlink(),
        "invalid research directory",
    )
    return dest


def build(base, spec):
    validate_context(spec)
    name = spec["id"]
    proposals = {}
    decisions = []
    for path in sorted(folder(base, "observations", name).glob("*.json")):
        proposals[path.stem] = load(read(path, MAX_ANSWER))
    for path in sorted(folder(base, "reviews", name).glob("*.json")):
        require(
            path.name == f"{len(decisions) + 1:08}.json",
            "missing or unordered decision",
        )
        decisions.append(load(read(path, MAX_ANSWER)))
    report = dict(
        context=spec,
        proposals=proposals,
        decisions=decisions,
        summary=summarize(spec, proposals, decisions),
    )
    require(
        len(encode(report)) <= MAX_PACKET, "investigation full, start a new version"
    )
    return report


def write(base, group, report, stem, value):
    # All inputs are explicit repository files. Never inspect a local node's database.
    spec = report["context"]
    report["summary"] = summarize(spec, report["proposals"], report["decisions"])
    require(
        len(encode(report)) <= MAX_PACKET, "investigation full, start a new version"
    )
    dest = folder(base, group, spec["id"]) / (stem + ".json")
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(raw) <= MAX_ANSWER, "record too large")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb") as f:
        f.write(raw)
    return dest.relative_to(base).as_posix()


def inspect(base, spec, record):
    """Check a single incoming data file against trusted history without merging."""
    report = build(base, spec)
    token = receipt(record)
    require(token not in report["proposals"], "proposal already present")
    report["proposals"][token] = record
    report["summary"] = summarize(spec, report["proposals"], report["decisions"])
    require(
        len(encode(report)) <= MAX_PACKET, "investigation full, start a new version"
    )
    return dict(
        receipt=token,
        path=f"observations/{spec['id']}/{token}.json",
        status="format checked, scientific review required",
    )


def prepare(base, spec, proposal, relation=None):
    report = build(base, spec)
    record = dict(context_sha256=receipt(spec), proposal=proposal, relation=relation)
    token = receipt(record)
    report["proposals"][token] = record
    path = write(base, "observations", report, token, record)
    return dict(path=path, receipt=token, status="local draft, no credit or upload")


def review(base, spec, token, reviewer, outcome, reason, credit=None):
    report = build(base, spec)
    event = dict(
        previous=report["summary"]["head"],
        receipt=token,
        reviewer=reviewer,
        outcome=outcome,
        reason=reason,
        credit=credit,
    )
    report["decisions"].append(event)
    path = write(base, "reviews", report, f"{len(report['decisions']):08}", event)
    return dict(path=path, head=receipt(event), outcome=outcome)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cmds = cli.add_subparsers(dest="action", required=True)
    p = cmds.add_parser("prepare")
    p.add_argument("name")
    p.add_argument("file", type=Path)
    p.add_argument("--relation", nargs=2, metavar=("KIND", "RECEIPT"))
    p = cmds.add_parser("inspect")
    p.add_argument("name")
    p.add_argument("file", type=Path)
    p = cmds.add_parser("review")
    p.add_argument("name")
    p.add_argument("receipt")
    p.add_argument("reviewer")
    p.add_argument("outcome", choices=["accepted", "rejected", "withdrawn"])
    p.add_argument("reason")
    p.add_argument("--credit")
    p = cmds.add_parser("replay")
    p.add_argument("file", type=Path)
    p.add_argument("--receipt")
    p.add_argument("--head")
    a = cli.parse_args()
    if a.action == "replay":
        return replay(load(read(a.file, MAX_PACKET)), mine=a.receipt, previous=a.head)
    import catalog

    catalog.use_root(a.root)
    spec = context(a.name, catalog.index())
    if a.action == "inspect":
        return inspect(catalog.BASE, spec, load(read(a.file, MAX_ANSWER)))
    if a.action == "prepare":
        relation = (
            dict(kind=a.relation[0], receipt=a.relation[1]) if a.relation else None
        )
        return prepare(catalog.BASE, spec, load(read(a.file, MAX_ANSWER)), relation)
    return review(
        catalog.BASE, spec, a.receipt, a.reviewer, a.outcome, a.reason, a.credit
    )


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(encode(main()))
    except (ValueError, KeyError, TypeError, OSError, RecursionError) as exc:
        sys.exit(str(exc))
