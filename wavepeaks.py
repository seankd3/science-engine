"""Replay a fixed-budget wave sampling experiment against the 2023 archive."""

import argparse
import json
from fractions import Fraction
from itertools import combinations
from math import comb
from pathlib import Path

import public_client as client
import series
from roundcheck import encode, receipt
from verify import require

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "audits/wave-peaks"


def coverage_masks(slots, tolerance):
    """Each bit identifies one complete UTC day. A hit can come from any selected hour."""
    hits = [0] * 24
    complete = 0
    for i in range(0, len(slots) - 23, 24):
        day = slots[i : i + 24]
        if all(type(value) is int for value in day):
            cutoff = max(day) - tolerance
            for hour, value in enumerate(day):
                if value >= cutoff:
                    hits[hour] |= 1 << complete
            complete += 1
    return complete, hits


def count_hits(hours, masks):
    covered = 0
    for hour in hours:
        covered |= masks[hour]
    return covered.bit_count()


def search(inputs):
    """Rank all four-hour sets by worst station, then total hits, then earliest tuple."""
    require(inputs and all(days > 0 for days, _ in inputs.values()), "no complete days")
    best = None
    attempts = {}
    for k in range(4, 9):
        qualifying = 0
        first = None
        for hours in combinations(range(24), k):
            hits = {}
            for name, (days, masks) in inputs.items():
                n = count_hits(hours, masks)
                if k > 4 and 10 * n < 9 * days:
                    break
                hits[name] = n
            if k == 4:
                score = min(
                    Fraction(hits[name], days) for name, (days, _) in inputs.items()
                )
                priority = (score, sum(hits.values()))
                if best is None or priority > best:
                    best = priority
                    best_four = dict(hours=hours, hits=hits)
                if score < Fraction(9, 10):
                    continue
            elif len(hits) != len(inputs):
                continue
            qualifying += 1
            if first is None:
                first = dict(hours=hours, hits=hits)
        attempts[str(k)] = dict(tested=comb(24, k), qualifying=qualifying, first=first)
        if qualifying:
            break
    return dict(best_four=best_four, search=attempts)


def evaluate(api, plan):
    block, stride, tolerance = plan["block"], plan["stride"], plan["tolerance_ticks"]
    records = {}
    inputs = {}
    for name in plan["datasets"]:
        info, slots = series.replay(api, name)
        spec = info["definition"]
        require(
            spec["quantity"] == "significant-wave-height"
            and spec["unit"] == "m"
            and spec["places"] == 2
            and spec["step_seconds"] == 3600
            and spec["start"] == "2023-01-01T00:40:00Z"
            and spec["end"] == "2024-01-01T00:40:00Z",
            "wrong time period or units",
        )
        records[name] = dict(
            series=receipt(info),
            coverage=info["coverage"],
            peaks=series.peaks(slots, block, stride, tolerance),
        )
        inputs[name] = coverage_masks(slots, tolerance)
    return dict(plan=receipt(plan), stations=records, **search(inputs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mirror", type=Path, default=ROOT)
    parser.add_argument(
        "--calculate",
        action="store_true",
        help="print results without comparing the saved file",
    )
    args = parser.parse_args()
    plan = json.loads((BASE / "plan.json").read_bytes())
    result = evaluate(client.Exchange(mirror=args.mirror), plan)
    if not args.calculate:
        saved = json.loads((BASE / "result.json").read_bytes())
        require(encode(result) == encode(saved), "saved result differs")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
