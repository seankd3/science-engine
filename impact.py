"""If we questioned these bytes, which public calculations would merit a recheck?"""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import catalog
import influence
import network
import public_client as client
import repeat
import research
import watch
from verify import load, require, sha


def trace(api, dataset):
    """Trace exact input bytes to repeats, proposals and documented uses at one head."""
    catalog.slug(dataset)
    network.size(api.index["datasets"], "datasets.json", network.MAX_FEED)
    feed = load(api.datasets())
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
    names = api.index["repeats"]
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
        repeats_scanned=len(names),
        recheck=checks,
        open_tests=open_tests,
        review_requests=review_requests,
        questions=questions,
        scope="Declared test and review inputs, repeat inputs and their linked proposals and uses only. Other observations may share errors. No finding or review has been changed.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("--repo", default=client.DEFAULT_REPO)
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--mirror", type=Path)
    where.add_argument("--ref", help="Full Git commit ID")
    parser.add_argument("--pin", help="Expected SHA-256 of index")
    parser.add_argument("--max-bytes", type=int, default=2 * 1024 * 1024)
    parser.add_argument("--max-reads", type=int, default=64)
    args = parser.parse_args()
    config = dict(mirror=args.mirror) if args.mirror else dict(ref=args.ref)
    if args.ref is not None:
        require(
            len(args.ref) == 40 and all(c in "0123456789abcdef" for c in args.ref),
            "expected commit ID",
        )
    budget = watch.Budget(args.max_bytes, args.max_reads)
    with closing(sqlite3.connect(":memory:")) as db:
        watch.setup(db)
        api = watch.Reader(
            db, client.repo_name(args.repo), budget, pin=args.pin, **config
        )
        result = trace(api, args.dataset)
    result["cost"] = dict(response_bytes=budget.charged, reads=budget.reads)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except network.ERRORS as exc:
        sys.exit(f"Incomplete impact check: {exc}")
