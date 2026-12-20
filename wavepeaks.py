"""Replay a fixed-budget wave sampling experiment against the 2023 archive."""

import argparse
import json
from datetime import date, timedelta
from fractions import Fraction
from itertools import combinations
from math import comb
from pathlib import Path

import gaps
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


def fixed_schedule(slots, hours, tolerance):
    """Compare to the full reference on complete days with the schedule fixed."""
    require(
        type(hours) is list
        and all(type(h) is int and 0 <= h < 24 for h in hours)
        and len(hours) == 6
        and sorted(set(hours)) == hours
        and len(slots) % 24 == 0,
        "expected six distinct UTC hours and whole days",
    )
    hits = complete = 0
    misses = []
    months = {}
    for index in range(0, len(slots), 24):
        at = date(2022, 1, 1) + timedelta(days=index // 24)
        month = months.setdefault(
            at.strftime("%Y-%m"), dict(complete=0, misses=0, excluded=0)
        )
        day = slots[index : index + 24]
        if any(type(value) is not int for value in day):
            month["excluded"] += 1
            continue
        complete += 1
        month["complete"] += 1
        loss = max(day) - max(day[h] for h in hours)
        if loss <= tolerance:
            hits += 1
        else:
            month["misses"] += 1
            misses.append(dict(utc_date=at.isoformat(), loss_ticks=loss))
    return dict(
        complete=complete,
        excluded=len(slots) // 24 - complete,
        hits=hits,
        meets_target=10 * hits >= 9 * complete if complete else None,
        months=months,
        misses=misses,
    )


def transfer(api, plan, baseline):
    # Exact search output from the public pre-transfer release 8455676.
    require(
        receipt(baseline)
        == "37b31eacb8847b90ea3de87b855d9e70d20b2fed3fd2b2e19df3540dff909f7e"
        and receipt(plan) == baseline["plan"],
        "baseline plan changed",
    )
    selected = baseline["search"]["6"]["first"]["hours"]
    require(selected == [0, 2, 5, 9, 13, 23], "unexpected frozen schedule")
    records = {}
    for station, key in (
        ("46013", "bodega-2022"),
        ("46042", "monterey-2022"),
        ("41009", "canaveral-2022"),
    ):
        info, slots = series.replay(api, key)
        spec = info["definition"]
        require(
            spec["instrument"] == "NDBC station " + station
            and spec["start"] == "2022-01-01T00:40:00Z"
            and spec["end"] == "2023-01-01T00:40:00Z"
            and spec["quantity"] == "significant-wave-height"
            and spec["unit"] == "m"
            and spec["places"] == 2
            and spec["step_seconds"] == 3600,
            "unexpected station, time or units",
        )
        records[key] = dict(
            series=receipt(info),
            coverage=info["coverage"],
            **fixed_schedule(slots, selected, plan["tolerance_ticks"]),
        )
    return dict(
        baseline=receipt(baseline),
        hours=selected,
        tolerance_ticks=plan["tolerance_ticks"],
        stations=records,
    )


def bounds(api, prior):
    """Use the exact 2022 series and schedule from the published transfer."""
    digest = receipt(prior)
    require(
        digest == "0e195aab2cb76c1094bf733f9ab2aacc90cac81005f563dfc3117e3a985c729b",
        "transfer result changed",
    )
    key = "monterey-2022"
    station = prior["stations"][key]
    _, slots = series.replay(api, key, expected=station["series"])
    result = series.peak_bounds(slots, 24, prior["hours"], prior["tolerance_ticks"])
    complete = result["counts"]["complete"]
    require(
        complete["hit"] == station["hits"]
        and sum(complete.values()) == station["complete"],
        "complete dates disagree with transfer",
    )
    days = result.pop("rows")
    threshold = (9 * len(days) + 9) // 10
    by_date = {
        (date(2022, 1, 1) + timedelta(days=i)).isoformat(): row
        for i, row in enumerate(days)
    }
    return dict(
        transfer=digest,
        series=station["series"],
        dataset=key,
        required_hits=threshold,
        one_gap_decisive=sum("hit_if" in row for row in days),
        days=by_date,
        **result,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mirror", type=Path, default=ROOT)
    parser.add_argument(
        "--calculate",
        action="store_true",
        help="print results without comparing the saved file",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--gaps",
        action="store_true",
        help="check the fixed Monterey one-gap comparison",
    )
    mode.add_argument(
        "--bounds",
        action="store_true",
        help="bound the effect of incomplete Monterey days in 2022",
    )
    mode.add_argument(
        "--transfer", action="store_true", help="apply the fixed 2023 schedule to 2022"
    )
    args = parser.parse_args()
    plan = json.loads((BASE / "plan.json").read_bytes())
    api = client.Exchange(mirror=args.mirror)
    baseline = BASE / "result.json"
    target = baseline
    if args.gaps:
        prior = json.loads((BASE / "bounds.json").read_bytes())
        info, slots = series.replay(api, "monterey-2022", expected=prior["series"])
        result = gaps.audit(info, slots)
        require(result["comparison"]["one_gap"] == 133, "unexpected selection")
        target = BASE / "gaps.json"
    elif args.bounds:
        result = bounds(api, json.loads((BASE / "transfer.json").read_bytes()))
        target = BASE / "bounds.json"
    elif args.transfer:
        result = transfer(api, plan, json.loads(baseline.read_bytes()))
        target = BASE / "transfer.json"
    else:
        result = evaluate(api, plan)
    if not args.calculate:
        saved = json.loads(target.read_bytes())
        require(encode(result) == encode(saved), "saved result differs")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
