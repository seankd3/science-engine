"""One consumer of the AstroOS notice. Run with python3 -ESB -m examples.clock_groups."""

import argparse
import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import roundcheck
from examples.lead_times import split
from verify import load, require, separation, sha

ROOT = Path(__file__).resolve().parents[1]
METHODS = ("strict", "tolerant")


def brief():
    return dict(
        id="shared-times",
        dataset="sky-copy",
        source=load((ROOT / "datasets/astroos.json").read_bytes()),
        question="Does the leading method keep its advantage when each target clock carries equal weight?",
        already_known=[
            "The two published methods have 89 and 88 matches across 123 cases. Some target times repeat."
        ],
        acceptance="Verify the practice release first. Report all cases, group sizes, exact fractions and sensitivity to a single group.",
        limits="Use only the released inputs and predictions. This is a retrospective comparison. No inference of exposure identity or uncertainty from group counts alone.",
        credit="Credit a checked comparison or a distinct correction. No priority claim.",
        appeal="Cite the case, published target clock and disputed grouping.",
        next=dict(
            title="Check whether shared times change the ranking",
            skill="time-gaps",
            test="Use the released next-night predictions and 30 arcsecond threshold. Average hits within each station and target UTC timestamp, then average those rates equally across groups. Does strict still beat tolerant? Repeat by station and UTC date. Count single-group deletions giving a win, tie or loss for strict. Keep all eligible tracks.",
            if_yes="Keep the ranking for this weighting and report its sensitivity.",
            if_no="Report the ranking as dependent on the unit of analysis.",
            stop="Stop on a different case set, a missing prediction, a changed release or disagreement with the original counts.",
        ),
    )


def compare(groups):
    # A group's contribution to the difference is its mean paired hit difference.
    rates = {
        key: {m: Fraction(sum(v[m] for v in rows), len(rows)) for m in METHODS}
        for key, rows in groups.items()
    }
    require(len(rates) > 1, "need multiple groups for deletion")
    totals = {m: sum(r[m] for r in rates.values()) for m in METHODS}
    margin = totals["strict"] - totals["tolerant"]
    removed = dict(win=0, tie=0, loss=0)
    for row in rates.values():
        diff = margin - (row["strict"] - row["tolerant"])
        removed["win" if diff > 0 else "loss" if diff < 0 else "tie"] += 1
    return dict(
        groups=len(groups),
        largest_group=max(map(len, groups.values())),
        hit_rates={m: str(total / len(rates)) for m, total in totals.items()},
        strict_minus_tolerant=str(margin / len(rates)),
        without_one_group=removed,
    )


def run(raw):
    require(sha(raw) == brief()["source"]["sha256"], "expected the pinned AstroOS file")
    folder = ROOT / "public/v1/rounds/next-night"
    challenge, roster, release = [
        (folder / (part + ".json")).read_bytes()
        for part in ("challenge", "roster", "release")
    ]
    meta = load((ROOT / "public/v1/index.json").read_bytes())["rounds"]["next-night"][
        "files"
    ]
    require(sha(release) == meta["release"]["sha256"], "changed release")
    roundcheck.audit(
        challenge,
        roster,
        release,
        meta["challenge"]["sha256"],
        meta["roster"]["sha256"],
    )
    proof = load(release)
    truth = proof["reveal"]["truth"]
    picks = {r["handle"]: r["picks"] for r in proof["entries"].values()}
    excluded, cases = split(raw)
    packet = load(challenge)["cases"]
    require(cases.keys() == packet.keys(), "case set changed")
    groups = {k: defaultdict(list) for k in ("track", "station_time", "station_date")}
    hits = dict.fromkeys(METHODS, 0)
    for key, (station, history, target) in cases.items():
        p = packet[key]
        require(
            station == p["station"]
            and target == roundcheck.utc(p["target_utc"])
            and history == [roundcheck.utc(row[0]) for row in p["history"]],
            "split changed",
        )
        row = {m: int(separation(picks[m][key], truth[key]) <= 30) for m in METHODS}
        for m in METHODS:
            hits[m] += row[m]
        groups["track"][key].append(row)
        groups["station_time"][station, target].append(row)
        groups["station_date"][station, target.date()].append(row)
    require(hits == dict(strict=89, tolerant=88), "reference counts changed")
    return dict(
        sha256=sha(raw),
        release=sha(release),
        excluded=excluded,
        hits=hits,
        **{k: compare(group) for k, group in groups.items()},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        help="Supply the CSV to run the comparison. Omit for the example brief.",
    )
    path = parser.parse_args().input
    print(
        json.dumps(
            run(path.read_bytes()) if path else brief(), indent=2, sort_keys=True
        )
    )
