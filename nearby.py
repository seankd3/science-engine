"""Replay the fixed Monterey two-sided seven-day comparison in integer cm."""

import argparse
import json
from collections import Counter
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import gaps
import public_client
import series
from roundcheck import receipt
from verify import require

ROOT = Path(__file__).resolve().parent
SERIES = "4408c1f69f81a71a3bb466065a6b2d8345035e256a6390b80caf612f841c79fb"
TEST = "dc4c489bbe6a32a331198bf22cc1fb7b690ec4866f0afc125ad1702cbae5d6ce"


def compare(info, slots):
    require(receipt(info) == SERIES, "expected the original Monterey 2022 selection")
    earlier = gaps.audit(info, slots)["comparison"]
    require(
        earlier["matched"] == earlier["one_gap"] == 133, "unexpected original sample"
    )
    days = {}
    for pos in range(0, len(slots), 24):
        row = slots[pos : pos + 24]
        if all(type(v) is int for v in row):
            days[date(2022, 1, 1) + timedelta(days=pos // 24)] = row

    def neighbor(day, sign):
        for k in range(1, 8):
            other = day + timedelta(days=k * sign)
            if other in days:
                return other.isoformat()
        return None

    details = {}
    frequency = Counter()
    excluded = Counter()
    monthly = Fraction()
    paired = {}
    for key, original in earlier["dates"].items():
        day = date.fromisoformat(key)
        left, right = neighbor(day, -1), neighbor(day, 1)
        i = original["slot"]
        record = dict(before=left, after=right, hour=i, observed=original["peak"])
        details[key] = record
        if not left or not right:
            excluded[
                "both" if not left and not right else "before" if not left else "after"
            ] += 1
            continue
        peaks = []
        for other in (left, right):
            values = days[date.fromisoformat(other)]
            peaks.append(max(values[:i] + values[i + 1 :]))
            frequency[other] += 1
        record["control_peaks"] = peaks
        paired[key] = original["peak"] - Fraction(sum(peaks), 2)
        baseline = original["peak"] - Fraction(
            original["control_sum"], earlier["months"][key[:7]]["complete"]
        )
        monthly += baseline
        record.update(nearby_cm=str(paired[key]), monthly_cm=str(baseline))

    n = len(paired)
    total = sum(paired.values(), Fraction())
    # For the negative branch, remove all pairs using a control. Do not rematch.
    omitted = {}
    if total < 0:
        for other in frequency:
            keep = [
                delta
                for k, delta in paired.items()
                if other not in (details[k]["before"], details[k]["after"])
            ]
            omitted[other] = str(sum(keep) / len(keep)) if keep else None
    return dict(
        test=TEST,
        series=SERIES,
        one_gap=len(details),
        eligible=n,
        excluded=len(details) - n,
        missing_sides=dict(excluded),
        uses=dict(frequency),
        distinct_controls=len(frequency),
        monthly_all_cm=earlier["mean_ticks"],
        monthly_subset_cm=str(monthly / n) if n else None,
        nearby_cm=str(total / n) if n else None,
        without_control_cm=omitted,
        dates=details,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--calculate", action="store_true")
    args = cli.parse_args()
    info, slots = series.replay(
        public_client.Exchange(mirror=ROOT), "monterey-2022", SERIES
    )
    report = compare(info, slots)
    if not args.calculate:
        frozen = ROOT / "audits/wave-peaks/nearby.json"
        require(
            receipt(report) == receipt(json.loads(frozen.read_bytes())),
            "comparison changed",
        )
    print(json.dumps(report, sort_keys=True, indent=2))
