"""Lock guesses from the image samples before using the archive labels to score."""

import argparse
import json
from pathlib import Path

from audits.kodiak.check import BASE, ROOT
from examples.recalculate import kodiak_errors
from roundcheck import MAX_ANSWER, encode, read, receipt
from verify import load, require, sha

USE = "5745004b751ce4d27391e94bcbbe40f4348435b96b065a53d28b7dc65e76fbe4"


def lock():
    use = load((ROOT / f"uses/kodiak-time/{USE}.json").read_bytes())
    require(receipt(use) == USE, "changed test")
    raw = (ROOT / "data/kodiak-gray.csv").read_bytes()
    require(
        sha(raw) == load((ROOT / "datasets/kodiak-gray.json").read_bytes())["sha256"],
        "changed input",
    )
    results = {}
    for key, row in kodiak_errors(raw, brightness=True).items():
        best = min(row)
        minima = [i for i, x in enumerate(row) if x == best]
        results[key] = dict(second=minima[0], error=best, minima=minima)
    return dict(
        test=receipt(use["test"]), use=USE, table_sha256=sha(raw), results=results
    )


def score(locked):
    require(encode(locked) == encode(lock()), "changed predictions")
    raw = (BASE / "transfer.json").read_bytes()
    transfer = load(raw)
    require(transfer["table_sha256"] == locked["table_sha256"], "wrong packet")
    labels = {
        key: transfer["score"]["results"][name]["label"]
        for key, name in transfer["stills"].items()
    }
    require(labels.keys() == locked["results"].keys(), "wrong stills")
    rows = {}
    for key, result in locked["results"].items():
        guess = result["second"]
        rows[key] = dict(
            label=labels[key],
            guess=guess,
            delta=guess - labels[key],
            wrong_deltas={
                other: guess - label for other, label in labels.items() if key != other
            },
        )
    wrong = [v for r in rows.values() for v in r["wrong_deltas"].values()]
    hits = sum(abs(r["delta"]) <= 2 for r in rows.values())
    return dict(
        predictions=receipt(locked),
        transfer_sha256=sha(raw),
        rows=rows,
        hits=hits,
        exact=sum(r["delta"] == 0 for r in rows.values()),
        meets_target=hits >= 7,
        wrong_comparisons=len(wrong),
        wrong_hits=sum(abs(v) <= 2 for v in wrong),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    arg = cli.add_mutually_exclusive_group(required=True)
    arg.add_argument("--lock", type=Path)
    arg.add_argument("--score", type=Path)
    args = cli.parse_args()
    if args.lock:
        record = lock()
        with args.lock.open("x") as output:
            print(json.dumps(record, sort_keys=True, indent=2), file=output)
        print(receipt(record))
    else:
        print(
            json.dumps(
                score(load(read(args.score, MAX_ANSWER))), sort_keys=True, indent=2
            )
        )
