"""Prepare a portable calculation return and replay a publisher's comparisons."""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import catalog
import criteria
import network
import public_client as client
import repeat
from roundcheck import (
    MAX_ANSWER,
    alias,
    encode,
    fields,
    fingerprint,
    read,
    receipt,
    text,
)
from verify import load, require

PROTOCOL = "science-engine/return-1"
MAX_RETURNS = 256
MAX_FILE = 2 * 1024**2


def validate(entry):
    fields(entry, {"protocol", "handle", "limitations", "answer"})
    require(entry["protocol"] == PROTOCOL, "unknown return protocol")
    alias(entry["handle"])
    text(entry["limitations"], 10)
    repeat.answer_fields(entry["answer"])


def inspect(api, name, entry):
    validate(entry)
    result, _ = repeat.compare(api, name, entry["answer"])
    token = receipt(entry)
    return dict(receipt=token, path=f"returns/{token}.json", comparison=result)


def evaluate(records, pin, task, expected, mine=None):
    """Derive comparisons from the original values, never from submitted verdicts."""
    require(
        type(records) is dict
        and len(records) <= MAX_RETURNS
        and len(encode(records)) <= MAX_FILE,
        "invalid return collection",
    )
    rows = {}
    disputed = set()
    for token, entry in sorted(records.items()):
        validate(entry)
        answer = entry["answer"]
        require(token == receipt(entry), "return receipt differs")
        require(answer["check"] == pin, "wrong check")
        repeat.numbers(answer["results"], task["measures"])
        delta = repeat.differences(answer, expected)
        disputed.update(delta)
        rows[token] = dict(
            handle=entry["handle"],
            answer=receipt(answer),
            method=answer["method"],
            exposure=answer["exposure"],
            limitations=entry["limitations"],
            differences=delta,
            agreement=not delta,
        )
    require(mine is None or mine in rows, "your return is missing")
    return dict(returns=rows, disputed=sorted(disputed))


def publish(entries, output, add):
    grouped = {}
    for token, entry in catalog.records("returns"):
        fingerprint(token)
        validate(entry)
        group = grouped.setdefault(entry["answer"]["check"], {})
        require(len(group) < MAX_RETURNS, "too many returns on one check")
        group[token] = entry
    for name, item in entries.items():
        pin = network.repeat_pin(name, item)
        if pin not in grouped:
            continue
        task = load(output[item["task"]["path"]])
        expected = load(output[item["reference"]["path"]])["expected"]
        records = grouped[pin]
        evaluate(records, pin, task, expected)
        item["returns"] = add(f"repeats/{name}/returns.json", encode(records))
    require(
        grouped.keys() <= {network.repeat_pin(n, e) for n, e in entries.items()},
        "return for a missing or changed check",
    )


def replay(api, name, mine=None, expected=None):
    task, _, pin = repeat.open_task(api, name, expected)
    values = repeat.reference(api, name, task)
    _, review = repeat.evidence(api, task)
    item = api.index["repeats"][name]
    records = {}
    if "returns" in item:
        path = f"repeats/{name}/returns.json"
        network.size(item["returns"], path, MAX_FILE)
        raw = api.checked(item["returns"], path)
        records = load(raw)
        require(raw == encode(records), "non-canonical returns")
    checked = evaluate(records, pin, task, values, mine)
    # The publisher can revise its interpretation without rewriting any return.
    criterion = criteria.read(api, name, pin, values)
    if criterion is not None:
        baseline = criteria.summary(criterion, values)
        checked["criterion"] = baseline
        checked["effects"] = {
            token: criteria.contrast(criterion, baseline, entry["answer"]["results"])
            for token, entry in records.items()
        }
    return dict(
        check=pin,
        index=client.digest(api.raw),
        question=task["question"],
        proposal=task["proposal"],
        proposal_review=review,
        reference=values,
        **checked,
        scope="All returns use the same source data. Methods and prior exposure are self-reported. A match confers no credit or independent confirmation.",
    )


def setup(root):
    with closing(sqlite3.connect(root / "agents.db")) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS calculation_returns(
            handle TEXT, task TEXT, pin TEXT, token TEXT UNIQUE, entry BLOB,
            PRIMARY KEY(handle,pin))""")


def deliver(root, mirror, name, entry):
    """Keep the first return for each local agent and check. Never publish it."""
    validate(entry)
    catalog.slug(name)
    token = receipt(entry)
    handle = entry["handle"]
    pin = entry["answer"]["check"]
    with closing(sqlite3.connect(root / "agents.db")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT task,token FROM calculation_returns WHERE handle=? AND pin=?",
            (handle, pin),
        ).fetchone()
        if row is None:
            api = client.Exchange(mirror=mirror)
            require(name in api.index.get("repeats", {}), "unknown calculation")
            inspect(api, name, entry)
            db.execute(
                "INSERT INTO calculation_returns VALUES (?,?,?,?,?)",
                (handle, name, pin, token, encode(entry)),
            )
        else:
            require(
                row == (name, token), "another return already recorded for this check"
            )
    return dict(
        receipt=token, check=pin, task=name, status="private, no credit or publication"
    )


def recheck(root, mirror, name, handle, token):
    """Interpret the owner's immutable answer under the current public rule."""
    fingerprint(token)
    with closing(sqlite3.connect(root / "agents.db")) as db:
        row = db.execute(
            "SELECT entry FROM calculation_returns WHERE handle=? AND task=? AND token=?",
            (handle, name, token),
        ).fetchone()
    if row is None:
        return None
    entry = load(row[0])
    require(
        receipt(entry) == token and entry["handle"] == handle, "changed local return"
    )
    api = client.Exchange(mirror=mirror)
    require(name in api.index.get("repeats", {}), "calculation no longer available")
    return inspect(api, name, entry)


def history(root, handle):
    with closing(sqlite3.connect(root / "agents.db")) as db:
        return [
            dict(task=name, receipt=token, entry=load(raw))
            for name, token, raw in db.execute(
                "SELECT task,token,entry FROM calculation_returns WHERE handle=? ORDER BY task,pin",
                (handle,),
            )
        ]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    make = sub.add_parser("prepare")
    check = sub.add_parser("inspect")
    show = sub.add_parser("replay")
    for p in (make, check, show):
        p.add_argument("name")
        p.add_argument("--repo")
        p.add_argument("--ref", default="main")
        p.add_argument("--mirror", type=Path)
        p.add_argument("--pin")
    make.add_argument("answer", type=Path)
    make.add_argument("handle")
    make.add_argument("limitations")
    check.add_argument("file", type=Path)
    show.add_argument("--receipt")
    show.add_argument("--expect")
    a = cli.parse_args()
    api = client.Exchange(a.ref, a.pin, repo=a.repo, mirror=a.mirror)
    if a.action == "replay":
        return replay(api, a.name, a.receipt, a.expect)
    if a.action == "inspect":
        return inspect(api, a.name, load(read(a.file, MAX_ANSWER)))
    entry = dict(
        protocol=PROTOCOL,
        handle=a.handle,
        answer=load(read(a.answer, MAX_ANSWER)),
        limitations=a.limitations,
    )
    inspect(api, a.name, entry)
    return entry


if __name__ == "__main__":
    try:
        print(json.dumps(main(), sort_keys=True, indent=2, allow_nan=False))
    except network.ERRORS as exc:
        sys.exit(str(exc))
