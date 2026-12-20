"""Mask one known hour at a time on every complete day. No new observations."""

import gzip
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

import measurements
import public_client
import sensor
import series
from roundcheck import receipt
from verify import load, require

ROOT = Path(__file__).resolve().parents[2]
DATA = "monterey-2022"


def owner(source, spec, rows, title):
    # Make a derived CSV on the same grid entirely in memory.
    config = dict(
        repository="example/monterey",
        dataset="test",
        source=dict(
            title=title,
            url=source["url"],
            units=source["units"],
            rights=source["rights"],
            attribution=source["attribution"],
            notes="Derived mask experiment on the same archived readings.",
        ),
        measurement={k: spec[k] for k in series.MEASUREMENT},
    )
    csv = "utc,value,status\n" + "".join(
        f"{utc},{value},ok\n" for utc, value in sorted(rows.items())
    )
    _, info, slots = sensor.readings(config, csv.encode("ascii"))
    return info, slots


def experiment(api):
    summary = measurements.verify_request(api, "wave-peaks")
    rule = summary["rule"]
    require(
        rule["dataset"] == DATA
        and rule["offsets"] == [0, 2, 5, 9, 13, 23]
        and rule["block"] == 24
        and rule["tolerance_ticks"] == 25,
        "different experiment",
    )
    source = load(api.datasets())[DATA]["source"]
    info, slots = series.replay(api, DATA, rule["series"])
    spec = info["definition"]
    # Independent reference from the unmodified text, in decimal metres.
    raw = api.data(DATA, expected=source)
    lines = gzip.decompress(raw).decode("ascii").splitlines()
    col = lines[0].split().index("WVHT")
    original = {}
    for line in lines[2:]:
        fields = line.split()
        if fields[4] == "40" and fields[col] != "99.00":
            day = "-".join(fields[:3])
            original.setdefault(day, {})[int(fields[3])] = Decimal(fields[col])
    complete = {day: r for day, r in original.items() if len(r) == 24}
    truth = {
        d: "hit"
        if max(r.values()) - max(r[h] for h in (0, 2, 5, 9, 13, 23)) <= Decimal("0.25")
        else "miss"
        for d, r in complete.items()
    }
    all_rows = {
        f"{d}T{h:02}:40:00Z": v for d, r in original.items() for h, v in r.items()
    }
    initial = measurements.match(summary, info, slots, [])
    known_targets = set(initial["targets"])
    totals = Counter()
    trials = []
    for hour in range(24):
        masked = all_rows.copy()
        held = {}
        for day in complete:
            key = f"{day}T{hour:02}:40:00Z"
            held[key] = masked.pop(key)
        base, grid = owner(source, spec, masked, "Masked archive")
        candidate = owner(source, spec, held, "Withheld controls")
        plan = dict(rule, series=receipt(base))
        test, _ = measurements.request(plan, base, grid)
        report = measurements.match(test, base, grid, [candidate])
        requested = set(report["targets"]) - known_targets
        require(
            requested <= held.keys() and known_targets <= report["targets"].keys(),
            "unexpected target",
        )
        require(
            all(report["targets"][t]["status"] == "no_row" for t in known_targets),
            "original gap filled",
        )
        resolved = series.peak_bounds(grid, 24, rule["offsets"], 25)["rows"]
        counts = Counter()
        for t in held:
            if t in requested:
                result = report["targets"][t]["status"]
                counts["requested_" + result] += 1
            else:
                day = (series.stamp(t) - series.stamp(spec["start"])).days
                result = resolved[day]["outcome"]
                counts["already_" + result] += 1
            require(result == truth[t[:10]], "failed to recover a known classification")
        require(
            (report["if_verified"]["lower_hits"], report["if_verified"]["upper_hits"])
            == (summary["lower_hits"], summary["upper_hits"]),
            "wrong restored bounds",
        )
        totals.update(counts)
        trials.append(dict(hidden_utc_hour=hour, **counts))
    return dict(
        source_sha256=source["sha256"],
        series=rule["series"],
        request=receipt(summary),
        complete_days=len(complete),
        direct_classification=dict(Counter(truth.values())),
        hidden_cases=len(complete) * 24,
        counts=dict(totals),
        original_targets=len(known_targets),
        trials=trials,
        scope="Retrospective check using the same complete dates 24 times. No additional observations or estimates for existing gaps.",
    )


if __name__ == "__main__":
    print(
        json.dumps(
            experiment(public_client.Exchange(mirror=ROOT)), indent=2, sort_keys=True
        )
    )
