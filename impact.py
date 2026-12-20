"""If we questioned these bytes, which public calculations would merit a recheck?"""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import advisories
import catalog
import influence
import network
import public_client as client
import repeat
import research
import watch
from verify import load, require, sha


def listing(api):
    network.size(api.index["datasets"], "datasets.json", network.MAX_FEED)
    return load(api.datasets())


def trace(api, dataset, feed=None):
    """Trace exact input bytes to repeats, proposals and documented uses at one head."""
    catalog.slug(dataset)
    if feed is None:
        feed = listing(api)
    source = catalog.dataset(feed[dataset]["source"])
    digest = source["sha256"]
    require(digest is not None, "link only, cannot trace exact bytes")
    aliases = sorted(
        name for name, item in feed.items() if item["source"]["sha256"] == digest
    )
    for name in aliases:
        require(
            catalog.dataset(feed[name]["source"])["bytes"] == source["bytes"],
            "inconsistent alias size",
        )

    rows = advisories.histories(feed).get(digest, [])
    advice, _ = advisories.evidence(api, feed, digest, rows)
    dependencies = {}
    for kind in ("rounds", "questions", "studies", "work"):
        found = []
        for name, item in api.index.get(kind, {}).items():
            keys = (
                [item["dataset"]]
                if kind in ("rounds", "questions")
                else item["datasets"]
            )
            require(
                type(keys) is list and keys and all(key in feed for key in keys),
                "unknown declared dataset",
            )
            if set(keys).intersection(aliases):
                found.append(catalog.slug(name))
        dependencies[kind] = sorted(found)
    dependencies["series"] = [k for k in aliases if "series" in feed[k]]
    open_tests = {}
    review_requests = {}
    for name, question in api.index["questions"].items():
        if "review" in question:
            packet = client.review_plan(question, feed)
            used = sorted(set(packet["sources"]).intersection(aliases))
            if used:
                review_requests[name] = dict(
                    selection=packet["selection"],
                    proposal=packet["request"]["proposal"],
                    inputs=used,
                )
        if "inputs" in question:
            task = client.input_plan(question, feed)
            used = sorted(set(task["sources"]).intersection(aliases))
            if used:
                open_tests[name] = dict(
                    test=task["test"], packet_sha256=task["packet_sha256"], inputs=used
                )
    checks = {}
    views = {}
    questions = {}
    names = api.index.get("repeats", {})
    for name in sorted(names):
        task, _, pin = repeat.open_task(api, name)
        used = sorted(set(task["inputs"]).intersection(aliases))
        if not used:
            continue
        q = task["question"]
        token = task["proposal"]
        if q not in views:
            report = load(api.question(q))
            research.replay(report)
            _, views[q] = influence.read_view(api, q, report)
            questions[q] = {}
        require(token in views[q], "unlinked calculation")
        item = views[q][token]
        questions[q][token] = dict(review=item["review"], uses=item["uses"])
        checks[name] = dict(check=pin, inputs=used, question=q, proposal=token)
    return dict(
        protocol="science-engine/impact-1",
        repository=api.index["repository"],
        index_sha256=sha(api.raw),
        dataset=dataset,
        sha256=digest,
        names_for_same_bytes=aliases,
        declared_sources=dependencies,
        advisories=advice,
        repeats_scanned=len(names),
        recheck=checks,
        open_tests=open_tests,
        review_requests=review_requests,
        questions=questions,
        scope="Same-file notices, declared sources, test inputs and linked recalculations. A question can just cite a file. No inference of error, independence or changed credit.",
    )


def across(db, budget, origin, dataset, targets):
    """Match exact bytes at selected releases. Report every requested publisher or fail."""
    require(
        1 <= len(targets) <= network.MAX_SOURCES
        and origin in targets
        and len({client.repo_name(x).lower() for x in targets}) == len(targets),
        "select the origin and one snapshot per publisher",
    )
    first = watch.Reader(db, origin, budget, **targets[origin])
    feed = listing(first)
    home = trace(first, dataset, feed)
    source = feed[dataset]["source"]
    found = {origin: home}
    absent = {}
    for repo, config in targets.items():
        if repo == origin:
            continue
        api = watch.Reader(db, repo, budget, **config)
        other = listing(api)
        matches = sorted(
            name
            for name, item in other.items()
            if catalog.dataset(item["source"])["sha256"] == home["sha256"]
        )
        if not matches:
            absent[repo] = api.head
            continue
        require(
            other[matches[0]]["source"]["bytes"] == source["bytes"],
            "conflicting sizes for the same input",
        )
        found[repo] = trace(api, matches[0], other)
    return dict(
        protocol="science-engine/shared-input-1",
        origin=origin,
        dataset=dataset,
        sha256=home["sha256"],
        projects=found,
        no_exact_match=absent,
        suggested_watches=[
            dict(repo=repo,kind="dataset",id=item["dataset"],sha256=home["sha256"])
            for repo,item in found.items()
        ],
        scope="Check each active notice against the listed uses in every matching project. A matched file is one input. Projects retain separate judgments. Re-encoded and unlisted copies are outside this check.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("--repo", default=client.DEFAULT_REPO)
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--mirror", type=Path)
    where.add_argument("--ref", help="Full Git commit ID")
    where.add_argument(
        "--locked",
        type=Path,
        help="Scan all projects in a pinned directory from network.py lock",
    )
    parser.add_argument(
        "--also",
        action="append",
        metavar="OWNER/REPO=PATH",
        help="Compare an additional local project with --mirror",
    )
    parser.add_argument("--pin", help="Expected SHA-256 of index")
    parser.add_argument("--max-bytes", type=int, default=2 * 1024 * 1024)
    parser.add_argument("--max-reads", type=int, default=64)
    args = parser.parse_args()
    repo = client.repo_name(args.repo)
    require(not args.also or args.mirror, "--also requires an offline mirror")
    require(not args.locked or not args.pin, "use the index pins in the directory")
    if args.ref is not None:
        require(
            len(args.ref) == 40 and all(c in "0123456789abcdef" for c in args.ref),
            "expected commit ID",
        )
    budget = watch.Budget(args.max_bytes, args.max_reads)
    with closing(sqlite3.connect(":memory:")) as db:
        watch.setup(db)
        if args.also or args.locked:
            if args.mirror:
                args.mirror = [f"{repo}={args.mirror}", *args.also]
            targets = watch.target_options(args)
            if args.pin:
                targets[repo]["pin"] = args.pin
            result = across(db, budget, repo, args.dataset, targets)
        else:
            config = dict(mirror=args.mirror) if args.mirror else dict(ref=args.ref)
            api = watch.Reader(db, repo, budget, pin=args.pin, **config)
            result = trace(api, args.dataset)
    result["cost"] = dict(response_bytes=budget.charged, reads=budget.reads)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except network.ERRORS as exc:
        sys.exit(f"Incomplete impact check: {exc}")
