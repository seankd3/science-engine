"""Replay both locked CPHD predictions before opening filename offsets."""

import argparse
import csv
import json
from pathlib import Path

from audits.kodiak.check import ROOT
from audits.kodiak.coverage import time
from audits.kodiak.reduce import selected
from examples.locate import EXPOSURE, PACKET, WINDOWS
from examples.recalculate import kodiak_errors
from public_client import Exchange
from roundcheck import MAX_ANSWER, encode, read, receipt
from verify import load, require

METHODS = ("pixels", "sorted")


def replay(answers):
    api = Exchange(mirror=ROOT)
    task = api.inputs("kodiak-time", expected=PACKET)
    require(len(answers) == 2, "incomplete pair")
    checked = {}
    for answer in answers:
        key = answer["window"]
        require(key in WINDOWS and key not in checked, "wrong or repeated window")
        require(answer["exposure"] in EXPOSURE, "declare prior exposure")
        raw = api.data(key, expected=task["sources"][key]["source"])
        rows = csv.reader(raw.decode("ascii").splitlines())
        next(rows)
        total = sum(sum(bytes.fromhex(next(rows)[1])) for _ in range(300))
        expected = dict(
            packet_sha256=PACKET,
            window=key,
            exposure=answer["exposure"],
            video_sum=total,
        )
        for name in METHODS:
            costs = kodiak_errors(raw, brightness=name == "sorted", still_count=2)
            expected[name] = {}
            for still, row in costs.items():
                lowest = min(row)
                expected[name][still] = [
                    i for i, cost in enumerate(row) if cost == lowest
                ]
        require(encode(expected) == encode(answer), "predictions disagree with replay")
        checked[key] = expected
    return checked


def score(answers):
    checked = replay(answers)
    selection, pins = selected()
    windows = {}
    totals = {m: dict(within_two=0, exact=0, swapped_within_two=0) for m in METHODS}
    for key, w in zip(WINDOWS, selection["windows"]):
        answer = checked[key]
        stills = sorted(w["stills"], key=lambda s: pins[s["id"]])
        start = time(w["video"])
        labels = [int((time(item) - start).total_seconds()) for item in stills]
        rows = {}
        for i, label in enumerate(labels):
            still = f"still-{i + 1}"
            row = dict(label=label)
            for method in METHODS:
                minima = answer[method][still]
                delta = minima[0] - label
                swapped = minima[0] - labels[1 - i]
                row[method] = dict(minima=minima, delta=delta, swapped_delta=swapped)
                total = totals[method]
                total["within_two"] += abs(delta) <= 2
                total["exact"] += delta == 0
                total["swapped_within_two"] += abs(swapped) <= 2
            rows[still] = row
        windows[key] = dict(
            predictions=receipt(answer),
            exposure=answer["exposure"],
            video_sum=answer["video_sum"],
            mean_gray=answer["video_sum"] / (300 * 576),
            rows=rows,
        )
    return dict(
        packet_sha256=PACKET,
        selection=receipt(selection),
        media=receipt(pins),
        windows=windows,
        totals=totals,
        meets_target=totals["sorted"]["within_two"] == 4,
    )


def draft(report):
    parts = []
    for key, w in report["windows"].items():
        parts.append(f"{key} ({w['exposure']}, mean gray {w['mean_gray']:.2f})")
        for method in METHODS:
            rows = [r[method] for r in w["rows"].values()]
            parts.append(
                method
                + " "
                + ", ".join(
                    f"{r['delta']:+d}/{r['swapped_delta']:+d} ({len(r['minima'])} minima)"
                    for r in rows
                )
            )
    return dict(
        claim="Signed seconds from own/swapped filename offset in still order. "
        + " | ".join(parts)
        + f". Sorted within two seconds {report['totals']['sorted']['within_two']}/4.",
        locator=f"EX2306 dive 01 CPHD. Packet {PACKET}. Score {receipt(report)}.",
        source="https://www.ncei.noaa.gov/waf/okeanos-rov-cruises/ex2306/",
        method="Save both predictions before scoring. Compare 32 by 18 grayscale samples over 300 seconds by summed absolute differences in pixel and sorted order. Replay all minima with audits.kodiak.paired and score the earliest.",
        uncertainty="Prior label exposure declared for each window. Two selected clips on one dive. Mean gray includes overlays and camera processing. Agreement with filenames cannot verify the clock, scene understanding or animal identity.",
        relation=None,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("answers", type=Path, nargs=2)
    cli.add_argument(
        "--draft", action="store_true", help="Prepare a local save_result answer"
    )
    args = cli.parse_args()
    result = score([load(read(p, MAX_ANSWER)) for p in args.answers])
    print(json.dumps(draft(result) if args.draft else result, sort_keys=True, indent=2))
