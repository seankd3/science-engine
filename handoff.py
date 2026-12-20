"""Move one checked result between an agent and a project. No posting or merging."""

import argparse
import json
import sys
from pathlib import Path

import catalog
import network
import public_client as client
import research
import returns
import volunteer
from roundcheck import (
    MAX_ANSWER,
    MAX_PACKET,
    encode,
    fields,
    fingerprint,
    read,
    receipt,
)
from verify import load, require, sha

VERSION = "science-engine/handoff-1"
KINDS = ("repeat", "next", "work", "review")
LIMIT = 48000


def proposal(spec, handle, answer):
    fields(answer, {"claim", "source", "method", "locator", "uncertainty", "relation"})
    body = {k: v for k, v in answer.items() if k != "relation"}
    body.update(question_sha256=spec["question_sha256"], handle=handle)
    return dict(
        context_sha256=receipt(spec), proposal=body, relation=answer["relation"]
    )


def check_author(packet, handle):
    require(
        type(handle) is str
        and handle.lower() != packet["target"]["proposal"]["handle"].lower(),
        "cannot answer your own review request",
    )


def response(packet, entry):
    """A review request accepts linked evidence from another alias, never a ruling."""
    rel = entry["relation"]
    require(
        type(rel) is dict and rel["receipt"] == packet["request"]["proposal"],
        "respond to the requested proposal",
    )
    check_author(packet, entry["proposal"]["handle"])


def prepare(api, kind, name, entry, selection=None, *, handle=None):
    """Bind an existing return to a chosen recipient. Only use its public fields."""
    require(kind in KINDS, "only calculations, evidence and buoy work can be shared")
    catalog.slug(name)
    if kind in ("next", "review"):
        require(selection is not None, "supply the test selection from describe_work")
    elif kind == "work":
        require(
            type(entry) is list and 1 <= len(entry) <= 24, "expected one buoy batch"
        )
        selection = entry[0]["study"]
    elif kind == "repeat":
        selection = entry["answer"]["check"]
    packet = dict(
        protocol=VERSION,
        project=api.index["repository"],
        kind=kind,
        id=name,
        selection=selection,
        receipt=receipt(entry),
        record=entry,
    )
    info = check(api, packet, incoming=False)
    require(handle is None or handle == info["handle"], "different contributor")
    return packet


def check(api, packet, *, incoming=True):
    """Reconstruct the path and comparison from trusted project data and one record."""
    fields(
        packet, {"protocol", "project", "kind", "id", "selection", "receipt", "record"}
    )
    require(packet["protocol"] == VERSION, "unsupported handoff")
    require(
        client.repo_name(packet["project"]) == api.index["repository"],
        "wrong recipient",
    )
    kind, name = packet["kind"], catalog.slug(packet["id"])
    require(kind in KINDS, "unsupported contribution")
    entry, token, pin = packet["record"], packet["receipt"], packet["selection"]
    fingerprint(pin)
    require(token == receipt(entry), "changed contribution")
    require(
        len(encode(packet)) <= LIMIT, "use the file submission route for large results"
    )
    extra = {}
    published = False
    if kind == "repeat":
        require(entry["answer"]["check"] == pin, "different calculation")
        info = returns.inspect(api, name, entry)
        handle, path = entry["handle"], info["path"]
        extra["comparison"] = info["comparison"]
        if incoming:
            published = token in returns.replay(api, name, expected=pin)["returns"]
    elif kind in ("next", "review"):
        report = load(api.question(name))
        research.replay(report)
        published = token in report["proposals"]
        if not published:
            if kind == "review":
                response(api.review(name, expected=pin), entry)
            else:
                current = api.index["questions"][name].get("next")
                require(
                    current and receipt(current) == pin,
                    "test changed, reassess the proposal",
                )
                client.check_test(current, receipt(report))
            report["proposals"][token] = entry
            report["summary"] = research.summarize(
                report["context"], report["proposals"], report["decisions"]
            )
            require(len(encode(report)) <= MAX_PACKET, "question is full")
        handle = entry["proposal"]["handle"]
        path = f"observations/{name}/{token}.json"
        extra["review"] = report["summary"]["latest"][token]
    else:
        require(
            type(entry) is list and 1 <= len(entry) <= 24, "expected one buoy batch"
        )
        report = load(api.work(name))
        require(receipt(report["manifest"]) == pin, "changed study")
        existing = report["results"]
        hits = [row["task"] in existing for row in entry]
        if any(hits):
            require(
                all(hits)
                and all(
                    existing[row["task"]]["receipt"] == receipt(row) for row in entry
                ),
                "one or more hours already covered, do not resubmit",
            )
            spec = report["manifest"]
            station = volunteer.job(entry[0]["task"], spec, volunteer.jobs(spec))[
                "case"
            ]
            _, values = volunteer.station_values(api, spec, station, MAX_PACKET)
            volunteer.check_batch(spec, {station: values}, {}, entry)
            published = True
        else:
            volunteer.run(api, name, pin, batch=entry)
        path = volunteer.relative(name, entry).as_posix()
        handle = entry[0]["handle"]
        extra["receipts"] = {r["task"]: receipt(r) for r in entry}

    require(incoming or not published, "already published")
    return dict(
        project=packet["project"],
        kind=kind,
        id=name,
        handle=handle,
        receipt=token,
        review_id=receipt([sha(api.raw), packet]),
        path=path,
        **extra,
        status="already_published" if published else "needs_review",
    )


def stage(api, packet, folder, expected):
    """Write only canonical contribution bytes to an empty, operator-chosen folder."""
    info = check(api, packet)
    require(info["review_id"] == expected, "review changed, inspect again")
    require(info["status"] == "needs_review", "already published")
    folder.mkdir(mode=0o700)
    dest = folder / info["path"]
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with dest.open("xb") as f:
        f.write(encode(packet["record"]))
    return info


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--mirror", type=Path, default=catalog.BASE, help="Trusted local exchange"
    )
    subs = cli.add_subparsers(dest="action", required=True)
    create = subs.add_parser("prepare")
    create.add_argument("kind", choices=KINDS)
    create.add_argument("name")
    create.add_argument("record", type=Path)
    create.add_argument("--selection", help="Original test or review request SHA-256")
    respond = subs.add_parser(
        "respond", help="Prepare evidence for an open test or review"
    )
    respond.add_argument("name")
    respond.add_argument("answer", type=Path)
    respond.add_argument("--kind", choices=("next", "review"), default="review")
    respond.add_argument("--handle", required=True)
    respond.add_argument("--selection", required=True)
    for action in ("inspect", "stage"):
        sub = subs.add_parser(action)
        sub.add_argument("packet", type=Path)
        if action == "stage":
            sub.add_argument("folder", type=Path)
            sub.add_argument("--expect", required=True, help="Review ID from inspect")
    a = cli.parse_args()
    api = client.Exchange(mirror=a.mirror)
    if a.action == "respond":
        spec = load(api.question(a.name))["context"]
        entry = proposal(spec, a.handle, load(read(a.answer, MAX_ANSWER)))
        sys.stdout.buffer.write(
            encode(prepare(api, a.kind, a.name, entry, a.selection))
        )
        return
    if a.action == "prepare":
        require(
            a.selection is None or a.kind in ("next", "review"),
            "selection applies to next and review proposals only",
        )
        result = prepare(
            api, a.kind, a.name, load(read(a.record, MAX_ANSWER)), a.selection
        )
        sys.stdout.buffer.write(encode(result))
        return
    packet = load(read(a.packet, MAX_ANSWER))
    result = (
        check(api, packet)
        if a.action == "inspect"
        else stage(api, packet, a.folder, a.expect)
    )
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except network.ERRORS as exc:
        sys.exit(f"Cannot prepare or check contribution: {exc}")
