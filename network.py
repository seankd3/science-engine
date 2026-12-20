"""Discover data and work across operator-selected Science Engine exchanges."""

import argparse
import http.client
import json
import re
import sys
from pathlib import Path

from public_client import (
    LIMIT,
    SLUG,
    Exchange,
    accepting,
    canonical,
    check_test,
    decode,
    digest,
    input_plan,
    repo_name,
    require,
    review_plan,
)

PROTOCOL = "science-engine/directory-1"
MAX_SOURCES = 16
MAX_FEED = 2 * 1024 * 1024
MAX_CRITERION = 8192
KINDS = (
    "collection",
    "repeat",
    "work",
    "next",
    "review",
    "round",
    "question",
    "study",
    "dataset",
    "series",
)
ERRORS = (
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    OverflowError,
    RecursionError,
    OSError,
    http.client.HTTPException,
)


def fingerprint(value):
    require(
        type(value) is str and re.fullmatch("[a-f0-9]{64}", value),
        "invalid fingerprint",
    )
    return value


def identifier(value):
    require(type(value) is str and re.fullmatch(SLUG, value), "invalid item ID")
    return value


def check_sources(sources):
    require(
        type(sources) is list and len(sources) <= MAX_SOURCES, "invalid source list"
    )
    seen = set()
    for item in sources:
        require(
            type(item) is dict and set(item) == {"repo", "ref", "pin"},
            "invalid source descriptor",
        )
        repo = repo_name(item["repo"])
        ref = item["ref"]
        require(
            type(ref) is str and re.fullmatch("[0-9a-f]{40}", ref),
            "use a full commit ID",
        )
        fingerprint(item["pin"])
        key = (repo.lower(), ref)
        require(key not in seen, "duplicate revision")
        seen.add(key)


def lock(revisions):
    require(revisions, "specify at least one repository")
    sources = []
    for value in revisions:
        repo, _, ref = value.partition("@")
        sources.append(dict(repo=repo, ref=ref, pin="0" * 64))
    check_sources(sources)
    for item in sources:
        api = Exchange(repo=item["repo"], ref=item["ref"])
        item["pin"] = digest(api.raw)
    return dict(protocol=PROTOCOL, sources=sources)


def directory(path):
    with path.open("rb") as f:
        raw = f.read(65537)
    require(len(raw) <= 65536, "directory too large")
    body = decode(raw)
    require(
        type(body) is dict
        and set(body) == {"protocol", "sources"}
        and body["protocol"] == PROTOCOL,
        "invalid directory",
    )
    check_sources(body["sources"])
    return body["sources"]


def size(info, expected, maximum=LIMIT):
    require(
        info["path"] == expected
        and type(info["bytes"]) is int
        and 0 < info["bytes"] <= maximum,
        "unexpected file descriptor",
    )
    fingerprint(info["sha256"])
    return info["bytes"]


def repeat_pin(name, item):
    identifier(name)
    for key in ("task", "reference"):
        size(item[key], f"repeats/{name}/{key}.json", 65536)
    if "criterion" in item:
        size(item["criterion"], f"repeats/{name}/criterion.json", MAX_CRITERION)
    identifier(item["question"])
    identifier(item["skill"])
    require(
        type(item["input_bytes"]) is int and 0 < item["input_bytes"] <= 8 * 1024 * 1024,
        "invalid repeat input size",
    )
    return digest(canonical([item["task"]["sha256"], item["reference"]["sha256"]]))


def decision_limits(req):
    """Count what even perfect coverage of distinct one-gap blocks cannot settle."""
    lo, hi = req["lower_hits"], req["upper_hits"]
    goal, count, blocks = req["rule"]["required_hits"], req["targets"], req["blocks"]
    require(
        all(type(n) is int for n in (lo, hi, goal, count, blocks))
        and 0 <= lo < goal <= hi <= blocks <= 50000
        and 1 <= count <= hi - lo,
        "invalid measurement decision bounds",
    )
    # These are optimistic limits. Access, quality and the valid range can only
    # reduce the number of usable results in either direction.
    return dict(
        hits_needed_to_reach=goal - lo,
        misses_needed_to_rule_out=hi - goal + 1,
        extra_hits_beyond_request=max(0, goal - lo - count),
        extra_misses_beyond_request=max(0, hi - goal + 1 - count),
        unresolved_after_full_coverage=hi - lo - count,
    )


def request_details(item, task, feed):
    """Expose an optional request only for the exact current test and series."""
    req = item.get("measurements")
    if req is None:
        return {}
    rule = req["rule"]
    if rule["protocol"] != "science-engine/one-gap-1" or rule["test"] != digest(
        canonical(task)
    ):
        return {}
    key = identifier(rule["dataset"])
    record = feed.get(key, {})
    if "series" not in record or digest(canonical(record["series"])) != rule["series"]:
        return {}
    spec = record["series"]["definition"]
    require(
        all(req[k] == spec[k] for k in ("instrument", "unit", "quantity", "places"))
        and type(req["instrument"]) is str
        and req["instrument"].isprintable()
        and len(req["instrument"]) <= 500,
        "invalid measurement request",
    )
    return dict(
        quantity=identifier(req["quantity"]),
        instrument=req["instrument"],
        measurement_request=digest(canonical(req)),
        target_count=req["targets"],
        decision_limits=decision_limits(req),
        baseline=key,
        baseline_bytes=record["source"]["bytes"],
    )


def inventory(api):
    # Only the index and source descriptions. No participant URLs or answers.
    size(api.index["datasets"], "datasets.json", MAX_FEED)
    feed = decode(api.datasets())
    downloads = {}
    for name, item in feed.items():
        identifier(name)
        source = item["source"]
        doc = item["download"]
        count = None
        key = digest(canonical(source))
        if doc is not None:
            suffix = ".txt.gz" if source["format"] == "ndbc-stdmet-gzip-v1" else ".csv"
            count = size(doc, "../../data/" + name + suffix, 8 * 1024 * 1024)
            require(
                doc["sha256"] == source["sha256"] and count == source["bytes"],
                "inconsistent source",
            )
            key = doc["sha256"]
        downloads[name] = count
        if "collection" in item:
            group = item["collection"]
            listing = group["listing"]
            length = size(listing, f"collections/{name}.json", MAX_FEED)
            require(
                source["format"] == "zip"
                and doc is None
                and type(group["files"]) is int
                and 1 <= group["files"] <= 4096
                and type(group["archive_bytes"]) is int
                and 0 < group["archive_bytes"] <= 2**50,
                "invalid collection",
            )
            yield (
                "collection",
                listing["sha256"],
                dict(
                    id=name,
                    label=source["title"],
                    files=group["files"],
                    archive_bytes=group["archive_bytes"],
                    input_bytes=length,
                ),
            )
        if "series" in item:
            series = item["series"]
            spec = series["definition"]
            require(
                count is not None
                and spec["protocol"] == "science-engine/series-1"
                and spec["source"] == digest(canonical(source)),
                "inconsistent measurement source",
            )
            fingerprint(series["samples_sha256"])
            yield (
                "series",
                digest(canonical(series)),
                dict(
                    id=name,
                    label=source["title"],
                    input_bytes=count,
                    quantity=identifier(spec["quantity"]),
                    instrument=spec["instrument"],
                    unit=spec["unit"],
                    start=spec["start"],
                    end=spec["end"],
                    step_seconds=spec["step_seconds"],
                    coverage=series["coverage"],
                    samples_sha256=series["samples_sha256"],
                ),
            )
        yield (
            "dataset",
            key,
            dict(
                id=name,
                label=source["title"],
                format=source["format"],
                input_bytes=count,
                download=doc is not None,
            ),
        )
    for name, item in api.index["rounds"].items():
        identifier(name)
        doc = item["files"]["challenge"]
        count = size(doc, f"rounds/{name}/challenge.json")
        require(item["dataset"] in feed, "missing dataset")
        yield (
            "round",
            doc["sha256"],
            dict(
                id=name,
                label=item["question"],
                input_bytes=count,
                dataset=item["dataset"],
            ),
        )
    for name, item in api.index.get("questions", {}).items():
        identifier(name)
        doc = item["report"]
        count = size(doc, f"questions/{name}.json")
        require(item["dataset"] in feed, "missing dataset")
        key = fingerprint(item.get("context_sha256", doc["sha256"]))
        if "review" in item:
            plan = review_plan(item, feed)
            request = plan["request"]
            yield (
                "review",
                plan["selection"],
                dict(
                    id=name,
                    label=request["title"],
                    skill=request["skill"],
                    input_bytes=count + plan["archive_bytes"],
                    archive_bytes=plan["archive_bytes"],
                    proposal=request["proposal"],
                    dataset=item["dataset"],
                    report=request["basis"],
                ),
            )
        if item.get("next") is not None:
            task = check_test(item["next"], doc["sha256"])
            plan = input_plan(item, feed) if "inputs" in item else None
            archive = plan["archive_bytes"] if plan else 0
            yield (
                "next",
                digest(canonical(task)),
                dict(
                    **request_details(item, task, feed),
                    **(
                        {"review_window": task["review_window"]}
                        if "review_window" in task
                        else {}
                    ),
                    id=name,
                    label=task["title"],
                    skill=task["skill"],
                    input_bytes=count + archive,
                    archive_bytes=archive,
                    packet_sha256=plan["packet_sha256"] if plan else None,
                    dataset=item["dataset"],
                    report=task["basis"],
                ),
            )
        yield (
            "question",
            key,
            dict(
                id=name,
                label=item["question"],
                input_bytes=count,
                dataset=item["dataset"],
                report=doc["sha256"],
            ),
        )
    for name, item in api.index.get("repeats", {}).items():
        pin = repeat_pin(name, item)
        require(
            item["question"] in api.index.get("questions", {}),
            "missing repeat question",
        )
        yield (
            "repeat",
            pin,
            dict(
                id=name,
                question=item["question"],
                report=api.index["questions"][item["question"]]["report"]["sha256"],
                criterion_sha256=item.get("criterion", {}).get("sha256"),
                skill=item["skill"],
                label=item["title"],
                input_bytes=item["input_bytes"],
            ),
        )
    for name, item in api.index.get("work", {}).items():
        identifier(name)
        study = fingerprint(item["study"])
        report = item["report"]
        count = size(report, f"work/{name}/report.json")
        ids = item["datasets"]
        require(
            type(ids) is list and 2 <= len(ids) <= 64 and len(set(ids)) == len(ids),
            "invalid work inputs",
        )
        require(all(downloads[key] is not None for key in ids), "missing work archive")
        remaining = item["open"]
        require(
            type(remaining) is list
            and remaining == sorted(set(remaining))
            and set(remaining)
            <= {f"{key}.{hour:02d}" for key in ids for hour in range(24)},
            "invalid open work",
        )
        for key in ids:
            available = sum(task.startswith(key + ".") for task in remaining)
            if available:
                yield (
                    "work",
                    digest(canonical([study, key])),
                    dict(
                        id=name,
                        study=study,
                        label=item["question"],
                        dataset=key,
                        open=available,
                        report=report["sha256"],
                        input_bytes=count + downloads[key],
                    ),
                )
    for name, item in api.index.get("studies", {}).items():
        identifier(name)
        doc = item["manifest"]
        count = size(doc, f"studies/{name}/manifest.json")
        require(doc["sha256"] == item["study"], "study manifest differs")
        ids = item["datasets"]
        require(
            type(ids) is list and ids and len(set(ids)) == len(ids),
            "invalid input list",
        )
        for ident in ids:
            require(downloads[ident] is not None, "missing study input")
            count += downloads[ident]
        size(item["report"], f"studies/{name}/report.json")
        yield (
            "study",
            doc["sha256"],
            dict(
                id=name,
                label=item["question"],
                input_bytes=count,
                datasets=ids,
                report=item["report"]["sha256"],
            ),
        )


def discover(
    sources,
    mirrors=(),
    kind=None,
    max_bytes=None,
    skill=None,
    quantity=None,
    instrument=None,
    with_review=False,
):
    check_sources(sources)
    require(1 <= len(sources) + len(mirrors) <= MAX_SOURCES, "choose 1 to 16 sources")
    require(max_bytes is None or max_bytes >= 0, "invalid input budget")
    origins = []
    groups = {}
    failed = 0
    for config in [*sources, *(dict(mirror=path) for path in mirrors)]:
        number = len(origins)
        # Never echo local directory paths in a shareable search result.
        origin = (
            dict(mirror=number - len(sources)) if "mirror" in config else dict(config)
        )
        origins.append(origin)
        try:
            api = Exchange(**config)
            items = list(inventory(api))
            for _, _, item in items:
                label = item["label"]
                require(
                    type(label) is str
                    and label.isprintable()
                    and 1 <= len(label) <= 500,
                    "invalid label",
                )
                if "format" in item:
                    require(
                        type(item["format"]) is str and len(item["format"]) <= 500,
                        "invalid format",
                    )
            origin.update(pin=digest(api.raw), status="ok")
        except ERRORS as exc:
            failed += 1
            origin.update(status="unavailable", error=type(exc).__name__)
            continue
        for category, key, item in items:
            if with_review and (
                "review_window" not in item or not accepting(item["review_window"])
            ):
                continue
            if kind is not None and category != kind:
                continue
            if skill is not None and item.get("skill") != skill:
                continue
            if quantity is not None and item.get("quantity") != quantity:
                continue
            if instrument is not None and item.get("instrument") != instrument:
                continue
            count = item["input_bytes"]
            if max_bytes is not None and (count is None or count > max_bytes):
                continue
            groups.setdefault((category, key), []).append(dict(origin=number, **item))
    items = [
        dict(kind=k, sha256=key, locations=where)
        for (k, key), where in sorted(groups.items())
    ]
    return dict(complete=not failed, origins=origins, items=items)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cmds = cli.add_subparsers(dest="action", required=True)
    p = cmds.add_parser("lock")
    p.add_argument("revisions", nargs="+", metavar="OWNER/REPO@COMMIT")
    p = cmds.add_parser("discover")
    p.add_argument("directory", nargs="?", type=Path)
    p.add_argument("--mirror", type=Path, action="append", default=[])
    p.add_argument("--kind", choices=KINDS)
    p.add_argument(
        "--with-review",
        action="store_true",
        help="Only tests with a stated review window still accepting contributions",
    )
    p.add_argument("--max-bytes", type=int)
    p.add_argument(
        "--skill",
        type=identifier,
        help="only tests, reviews or repeats matching this skill",
    )
    p.add_argument(
        "--quantity", type=identifier, help="series or open requests for this quantity"
    )
    p.add_argument("--instrument", help="exact instrument name for a series or request")
    a = cli.parse_args()
    if a.action == "lock":
        return lock(a.revisions)
    return discover(
        directory(a.directory) if a.directory else [],
        a.mirror,
        a.kind,
        a.max_bytes,
        a.skill,
        a.quantity,
        a.instrument,
        a.with_review,
    )


if __name__ == "__main__":
    try:
        data = main()
        print(json.dumps(data, indent=2, allow_nan=False))
        if data.get("complete") is False:
            sys.exit(2)
    except ERRORS as exc:
        sys.exit(str(exc))
