"""Reference worker for the example packets. Give it only a packet folder."""

import csv
import gzip
import hashlib
import json
import math
import sys
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

LIMIT = 8 * 1024 * 1024


def read(folder, name):
    path = folder / name
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected regular input")
    with path.open("rb") as f:
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("oversized input")
    return data


def kodiak_errors(raw, *, brightness=False, still_count=8):
    # Read only the packet. No archive timestamps, labels or reference results.
    reader = csv.reader(raw.decode("ascii").splitlines())
    if next(reader, None) != ["sample", "gray_hex"]:
        raise ValueError("invalid pixel header")
    frames = []
    errors = {}
    for i, (key, pixels) in enumerate(reader):
        expected = str(i) if i < 300 else f"still-{i - 299}"
        if i >= 300 + still_count or key != expected or len(pixels) != 1152:
            raise ValueError("invalid sample")
        sample = bytes.fromhex(pixels)
        if len(sample) != 576:
            raise ValueError("invalid frame")
        if brightness:
            sample = bytes(sorted(sample))
        if i < 300:
            frames.append(sample)
        else:
            errors[key] = [
                sum(abs(x - y) for x, y in zip(sample, frame)) for frame in frames
            ]
    if len(errors) != still_count:
        raise ValueError("incomplete samples")
    return errors


def kodiak(raw):
    return {key: row.index(min(row)) for key, row in kodiak_errors(raw).items()}


def xray(raw):
    # Chord length between unit vectors on the celestial sphere.
    def vector(row, prefix=""):
        a, d = (math.radians(float(row[prefix + key])) for key in ("ra_deg", "dec_deg"))
        return math.cos(d) * math.cos(a), math.cos(d) * math.sin(a), math.sin(d)

    xmm, *sources = csv.DictReader(raw.decode("ascii").splitlines())
    key = "2CXO J121033.5+392433"
    (match,) = [r for r in sources if r["id"] == key]
    ratio = Decimal(xmm["flux_hard"]) / Decimal(match["flux_broad"])
    results = {"ratio-milli": round(ratio * 1000)}
    for prefix, label in [("", "catalog"), ("hard_", "hard")]:
        centre = vector(xmm, prefix)
        order = sorted((math.dist(centre, vector(r)), r["id"]) for r in sources)
        radius = 2 * math.sin(math.radians(11.3 / 3600) / 2)
        results[label + "-count"] = sum(d <= radius for d, _ in order)
        results[label + "-rank"] = 1 + [s for _, s in order].index(key)
    return results


def read_ocean(raw):
    import io

    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        table = f.read(LIMIT + 1)
    if len(table) > LIMIT:
        raise ValueError("oversized table")
    labels, _, *rows = table.decode("ascii").splitlines()
    column = labels.split().index("WVHT")
    first = date(2022, 1, 1)
    values = {first + timedelta(days=i): [None] * 24 for i in range(365)}
    for line in rows:
        row = line.split()
        if row[4] == "40" and row[column] != "99.00":
            values[date(*map(int, row[:3]))][int(row[3])] = int(
                Decimal(row[column]) * 100
            )
    return values


def matched(raw):
    values = read_ocean(raw)
    controls = [(d, row) for d, row in values.items() if None not in row]
    pairs = []
    unmatched = 0
    for d, row in values.items():
        if row.count(None) != 1:
            continue
        hour = row.index(None)
        reference = [
            max(r[:hour] + r[hour + 1 :])
            for date, r in controls
            if date.month == d.month
        ]
        if not reference:
            unmatched += 1
            continue
        peak = max(v for v in row if v is not None)
        pairs.append((d.month, peak - Fraction(sum(reference), len(reference))))

    def mean(skip):
        terms = [v for m, v in pairs if m != skip]
        return sum(terms, Fraction()) / len(terms)

    avg = mean(None)
    omitted = [mean(m) for m in range(1, 13)]
    return {
        "matched": len(pairs),
        "unmatched": unmatched,
        "mean-num": avg.numerator,
        "mean-den": avg.denominator,
        "omit-min": round(min(omitted) * 100),
        "omit-max": round(max(omitted) * 100),
        "omit-positive": sum(v > 0 for v in omitted),
    }


def ocean(raw):
    values = read_ocean(raw)
    counts = dict(
        complete=0,
        **{
            "lower-hits": 0,
            "upper-hits": 0,
            "partial-hits": 0,
            "partial-misses": 0,
            "decisive": 0,
        },
    )
    hours = {0, 2, 5, 9, 13, 23}
    for series in values.values():
        # Evaluate both extreme completions, never estimate an actual missing value.
        def hit(favourable):
            full = [
                x
                if x is not None
                else (10**6 if (i in hours) == favourable else -(10**6))
                for i, x in enumerate(series)
            ]
            return max(full) - max(full[i] for i in hours) <= 25

        worst, best = hit(False), hit(True)
        n = series.count(None)
        counts["complete"] += n == 0
        counts["lower-hits"] += worst
        counts["upper-hits"] += best
        counts["partial-hits"] += n > 0 and worst
        counts["partial-misses"] += n > 0 and not best
        counts["decisive"] += n == 1 and best != worst
    return counts


def solve(folder):
    packet = json.loads(read(folder, "task.json"))
    keys = sorted(packet["sources"])
    if keys not in (
        ["cmp-field"],
        ["kodiak-gray"],
        ["monterey-2022"],
        ["bodega-2022", "canaveral-2022", "monterey-2022"],
    ):
        raise ValueError("unsupported demonstration packet")
    results = {}
    for i, key in enumerate(keys, 1):
        suffix = ".csv" if key in {"cmp-field", "kodiak-gray"} else ".txt.gz"
        raw = read(folder, f"input-{i}" + suffix)
        info = packet["sources"][key]["source"]
        if (
            len(raw) != info["bytes"]
            or hashlib.sha256(raw).hexdigest() != info["sha256"]
        ):
            raise ValueError("changed worker input")
        if key == "cmp-field":
            results = xray(raw)
            method = "Sort unit-vector chord lengths, compare against the 11.3 arcsec chord and divide decimal fluxes."
        elif key == "kodiak-gray" and "gray-1" in packet["task"]["measures"]:
            rows = kodiak_errors(raw, brightness=True)
            results = {
                f"gray-{i}": row.index(min(row))
                for i, row in enumerate(rows.values(), 1)
            }
            method = "Sort each sample independently by unsigned brightness. Minimize summed absolute differences, taking the earliest second on ties."
        elif key == "kodiak-gray":
            results = kodiak(raw)
            method = "Decode unsigned bytes. Take the first minimum of summed absolute differences against all 300 frames for each still."
        elif keys == ["monterey-2022"] and "mean-num" in packet["task"]["measures"]:
            results = matched(raw)
            method = "Pair each 23-hour peak with the mean of same-month complete dates at those hours. Repeat excluding each month using exact fractions."
        else:
            counts = ocean(raw)
            method = "Read minute 40 in integer cm. Evaluate the daily schedule with gaps set to opposite extremes inside and outside the schedule."
            if len(keys) == 1:
                results = counts
            else:
                prefix = key.split("-")[0]
                results[prefix + "-days"] = counts["complete"]
                results[prefix + "-hits"] = (
                    counts["lower-hits"] - counts["partial-hits"]
                )
                method = "Read minute 40 in integer cm, exclude incomplete UTC dates and compare daily maxima to the six fixed readings."
    if results.keys() != packet["task"]["measures"].keys():
        raise ValueError("unsupported measures")
    return dict(check=packet["check"], results=results, method=method, exposure="seen")


if __name__ == "__main__":
    print(json.dumps(solve(Path(sys.argv[1])), indent=2, sort_keys=True))
