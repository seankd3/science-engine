"""Standalone EX2306 CPHD worker. Takes one folder and never reads archive labels."""

import argparse
import csv
import hashlib
import json
from itertools import accumulate
from pathlib import Path

# This experiment fixes both the instructions and the complete source records.
PACKET = "a980c81296f049f47158df8183884fd855205e37c9ee0d5ae5cc9f49d3fdcc2c"
WINDOWS = ("cphd-a", "cphd-b")
EXPOSURE = ("seen", "unseen", "unknown")


def fingerprint(obj):
    raw = json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False) + "\n"
    return hashlib.sha256(raw.encode()).hexdigest()


def read(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError("incomplete or unsafe input")
    with path.open("rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError("oversized input")
    return data


def histogram(sample):
    # At each threshold count how many pixels would cross it if the two
    # sorted lists were made equal. Summing these counts gives sorted L1.
    counts = [0] * 256
    for value in sample:
        counts[value] += 1
    return tuple(accumulate(counts))


def match(rows):
    frames = rows[:300]
    results = {}
    for i, still in enumerate(rows[300:], 1):
        distances = [sum(abs(a - b) for a, b in zip(frame, still)) for frame in frames]
        best = min(distances)
        results[f"still-{i}"] = [t for t, x in enumerate(distances) if x == best]
    return results


def predict(folder, window, exposure):
    task = json.loads(read(folder / "task.json", 65536))
    sources = task["sources"]
    offer = dict(
        protocol="science-engine/inputs-1",
        test=task["test"],
        instructions=task["instructions"],
        inputs={k: fingerprint(v["source"]) for k, v in sources.items()},
    )
    if fingerprint(offer) != PACKET or task["packet_sha256"] != PACKET:
        raise ValueError("wrong experiment")
    if window not in WINDOWS or exposure not in EXPOSURE:
        raise ValueError("unknown window or exposure")
    source = sources[window]["source"]
    raw = read(folder / f"input-{WINDOWS.index(window) + 1}.csv", source["bytes"])
    if hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError("changed samples")
    rows = [
        bytes.fromhex(r["gray_hex"])
        for r in csv.DictReader(raw.decode("ascii").splitlines())
    ]
    if len(rows) != 302 or any(len(r) != 576 for r in rows):
        raise ValueError("incomplete samples")
    return dict(
        packet_sha256=PACKET,
        window=window,
        exposure=exposure,
        video_sum=sum(map(sum, rows[:300])),
        pixels=match(rows),
        sorted=match(list(map(histogram, rows))),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("window", choices=WINDOWS)
    cli.add_argument("--exposure", choices=EXPOSURE, required=True)
    cli.add_argument("--save", type=Path, required=True)
    args = cli.parse_args()
    answer = predict(args.folder, args.window, args.exposure)
    with args.save.open("x") as out:
        print(json.dumps(answer, sort_keys=True, indent=2), file=out)
    print(fingerprint(answer))
