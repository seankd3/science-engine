"""Hand off an answer-free calculation and compare a return with a proposal."""

import argparse
import json
import sys
from pathlib import Path

import catalog
import criteria
import network
import public_client as client
import research
from roundcheck import (
    MAX_ANSWER,
    MAX_PACKET,
    alias,
    encode,
    fields,
    fingerprint,
    read,
    receipt,
    text,
)
from verify import load, require

VERSION = "science-engine/repeat-1"


def numbers(values, measures):
    fields(values, set(measures))
    require(
        all(type(n) is int and abs(n) <= 10**15 for n in values.values()),
        "expected exact integer results",
    )


def validate(task, feed):
    fields(
        task,
        {
            "protocol",
            "question",
            "proposal",
            "title",
            "skill",
            "method",
            "inputs",
            "measures",
        },
    )
    require(task["protocol"] == VERSION, "unsupported repeat task")
    catalog.slug(task["question"])
    catalog.slug(task["skill"])
    fingerprint(task["proposal"])
    text(task["title"])
    text(task["method"], 10)
    for group in ("inputs", "measures"):
        items = task[group]
        require(
            type(items) is dict and 1 <= len(items) <= 8, "expected one to eight items"
        )
        for key in items:
            catalog.slug(key)
    for key, description in task["measures"].items():
        require(len(key) <= 20, "measure ID too long")
        text(description)
    total = 0
    for key, pin in task["inputs"].items():
        item = feed[key]
        source = catalog.dataset(item["source"])
        require(
            receipt(source) == pin
            and item["download"] is not None
            and source["bytes"] is not None,
            "unapproved or changed input",
        )
        total += source["bytes"]
    require(total <= MAX_PACKET, "inputs exceed packet limit")
    return total


def publish(feed, reports, add):
    entries = {}
    for name, spec in catalog.records("repeats"):
        fields(
            spec,
            {"task", "expected", "criterion"}
            if "criterion" in spec
            else {"task", "expected"},
        )
        task = spec["task"]
        total = validate(task, feed)
        question = task["question"]
        require(
            question in reports and task["proposal"] in reports[question]["proposals"],
            "missing proposal for repeat task",
        )
        numbers(spec["expected"], task["measures"])
        ref = dict(task=receipt(task), expected=spec["expected"])
        entries[name] = dict(
            question=question,
            skill=task["skill"],
            title=task["title"],
            input_bytes=total,
            task=add(f"repeats/{name}/task.json", encode(task)),
            reference=add(f"repeats/{name}/reference.json", encode(ref)),
        )
        if "criterion" in spec:
            pin = network.repeat_pin(name, entries[name])
            doc = spec["criterion"]
            criteria.validate(doc, pin, spec["expected"])
            entries[name]["criterion"] = add(
                f"repeats/{name}/criterion.json", encode(doc)
            )
    return entries


def open_task(api, name, expected=None):
    catalog.slug(name)
    item = api.index["repeats"][name]
    pin = network.repeat_pin(name, item)
    require(expected is None or pin == expected, "repeat check changed")
    raw = api.checked(item["task"], f"repeats/{name}/task.json")
    task = load(raw)
    network.size(api.index["datasets"], "datasets.json", network.MAX_FEED)
    feed = load(api.datasets())
    total = validate(task, feed)
    require(
        raw == encode(task)
        and total == item["input_bytes"]
        and all(task[k] == item[k] for k in ("skill", "question", "title")),
        "inconsistent repeat listing",
    )
    return task, feed, pin


def packet(task, feed, pin):
    sources = {}
    for key in sorted(task["inputs"]):
        source = feed[key]["source"]
        suffix = ".txt.gz" if source["format"] == "ndbc-stdmet-gzip-v1" else ".csv"
        filename = f"input-{len(sources) + 1}" + suffix
        sources[key] = dict(file=filename, source=source)
    # No proposal, reference results, publisher commands or selected output paths.
    packet = dict(check=pin, task=task, sources=sources)
    template = dict(
        check=pin,
        method="",
        exposure="unknown",
        results=dict.fromkeys(task["measures"]),
    )
    return packet, template


def fetch(api, name, folder, maximum, expected=None):
    task, feed, pin = open_task(api, name, expected)
    require(
        0 < api.index["repeats"][name]["input_bytes"] <= maximum <= MAX_PACKET,
        "outside archive budget",
    )
    description, template = packet(task, feed, pin)
    files = {
        item["file"]: api.archive(key, feed[key])
        for key, item in description["sources"].items()
    }
    folder.mkdir(mode=0o700, parents=True)
    for filename, raw in files.items():
        with (folder / filename).open("xb") as f:
            f.write(raw)
    for filename, record in (("answer.json", template), ("task.json", description)):
        with (folder / filename).open("x", encoding="utf-8") as f:
            json.dump(record, f, indent=2, sort_keys=True)
            f.write("\n")
    return dict(
        check=pin,
        inputs=len(files),
        input_bytes=sum(map(len, files.values())),
        index=client.digest(api.raw),
    )


def evidence(api, task):
    report = load(api.question(task["question"]))
    token = task["proposal"]
    return report, research.replay(report, mine=token)["latest"][token]


def answer_fields(answer):
    fields(answer, {"check", "method", "exposure", "results"})
    fingerprint(answer["check"])
    text(answer["method"], 10)
    require(
        answer["exposure"] in ("seen", "unseen", "unknown"), "declare prior exposure"
    )


def reference(api, name, task):
    item = api.index["repeats"][name]
    ref = load(api.checked(item["reference"], f"repeats/{name}/reference.json"))
    fields(ref, {"task", "expected"})
    require(ref["task"] == receipt(task), "reference for a different task")
    numbers(ref["expected"], task["measures"])
    return ref["expected"]


def differences(answer, expected):
    return {
        key: dict(returned=n, reference=expected[key])
        for key, n in answer["results"].items()
        if n != expected[key]
    }


def compare(api, name, answer, expected=None):
    answer_fields(answer)
    task, _, pin = open_task(api, name, answer["check"])
    require(expected is None or expected == pin, "unexpected check")
    numbers(answer["results"], task["measures"])
    # Only read the reference after validating the full answer.
    values = reference(api, name, task)
    report, review = evidence(api, task)
    token = task["proposal"]
    delta = differences(answer, values)
    comparison = dict(
        check=pin,
        answer=receipt(answer),
        question=task["question"],
        proposal=token,
        index=client.digest(api.raw),
        exposure=answer["exposure"],
        review=review,
        agreement=not delta,
        differences=delta,
        measures=len(answer["results"]),
        **criteria.effect(
            criteria.read(api, name, pin, values), values, answer["results"]
        ),
        scope="Numeric comparison only. No method, independence, interpretation or credit is certified.",
    )
    return comparison, report


def draft(result, report, answer, handle):
    alias(handle)
    original = report["proposals"][result["proposal"]]["proposal"]
    verdict = "differs from" if result["differences"] else "agrees with"
    stats = ", ".join(f"{k}={v}" for k, v in sorted(answer["results"].items()))
    return dict(
        question_sha256=report["context"]["question_sha256"],
        handle=handle,
        source=original["source"],
        locator=f"Repeat check {result['check']} of proposal {result['proposal']}. Answer {result['answer']}.",
        method=answer["method"],
        claim=f"My calculation {verdict} the reference. My results in the specified units were {stats}.",
        uncertainty=f"Prior exposure to results reported as {answer['exposure']}. Same published inputs. This compares numbers only. Method and interpretation require review.",
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="action", required=True)
    fetch_cmd = subs.add_parser("fetch")
    compare_cmd = subs.add_parser("compare")
    for cmd in (fetch_cmd, compare_cmd):
        cmd.add_argument("name")
        cmd.add_argument("--repo")
        cmd.add_argument("--ref", default="main")
        cmd.add_argument("--mirror", type=Path)
        cmd.add_argument("--pin", help="publisher index SHA-256")
        cmd.add_argument("--expect", help="repeat check SHA-256")
    fetch_cmd.add_argument("folder", type=Path)
    fetch_cmd.add_argument("--max-bytes", type=int, default=MAX_PACKET)
    compare_cmd.add_argument("answer", type=Path)
    compare_cmd.add_argument("--draft", metavar="HANDLE")
    args = cli.parse_args()
    api = client.Exchange(args.ref, args.pin, repo=args.repo, mirror=args.mirror)
    if args.action == "fetch":
        return fetch(api, args.name, args.folder, args.max_bytes, args.expect)
    answer = load(read(args.answer, MAX_ANSWER))
    result, report = compare(api, args.name, answer, args.expect)
    if args.draft:
        return draft(result, report, answer, args.draft)
    return result


if __name__ == "__main__":
    try:
        outcome = main()
        print(json.dumps(outcome, sort_keys=True, indent=2, allow_nan=False))
        if outcome.get("agreement") is False:
            sys.exit(2)
    except network.ERRORS as exc:
        sys.exit(str(exc))
