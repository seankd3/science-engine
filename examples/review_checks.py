"""One-file sensitivity checks for the pinned X-ray and buoy reviews. No network or posting."""

import argparse
import csv
import gzip
import hashlib
import json
import math
from datetime import date
from fractions import Fraction
from pathlib import Path

WAVES = "f7ba6cadfb4e212ac3e1d2c16d601199c4ea85446ba00f3cdf87233b648dc144"
SKY = "837c0c8f5f4c073effb1dcd9b20cc7bc4fcfcda2f53c92ed9dc5429178611115"
ARCSEC = 180 * 3600 / math.pi
STEP = 0.0001  # Check the two sides of each boundary, in arcseconds.


def read(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a regular file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("input too large")
    return data


def pin(value):
    body = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256((body + "\n").encode()).hexdigest()


def position(row, prefix=""):
    return tuple(math.radians(float(row[prefix + k])) for k in ("ra_deg", "dec_deg"))


def relative(center, point):
    """Unit vector minus the center, on local east, north and radial axes."""
    a, d = center
    b, e = point
    # Half angles keep the small radial difference between nearby sources.
    h = 2 * math.sin((b - a) / 2) ** 2
    return (
        math.cos(e) * math.sin(b - a),
        math.sin(e - d) + math.sin(d) * math.cos(e) * h,
        -2 * math.sin((e - d) / 2) ** 2 - math.cos(d) * math.cos(e) * h,
    )


def margin(center, entries):
    offsets = {name: relative(center, point) for name, point in entries.items()}
    first = min(offsets, key=lambda k: math.hypot(*offsets[k]))
    competitors = []
    for name, other in offsets.items():
        if name == first:
            continue
        # The plane through the origin normal to winner - rival bisects the sky.
        x, y, z = (a - b for a, b in zip(offsets[first], other))
        distance = math.atan2(z, math.hypot(x, y))
        if distance <= 0 or math.hypot(x, y) == 0:
            raise ValueError("ambiguous or degenerate field")
        competitors.append((distance, name, math.atan2(-x, -y)))
    distance, rival, bearing = min(competitors)

    def closest(shift):
        angle = distance + shift / ARCSEC
        at = (
            math.sin(angle) * math.sin(bearing),
            math.sin(angle) * math.cos(bearing),
            -2 * math.sin(angle / 2) ** 2,
        )
        return min(offsets, key=lambda k: math.dist(at, offsets[k]))

    sides = [closest(-STEP), closest(STEP)]
    if sides != [first, rival]:
        raise ValueError("boundary not resolved by the two-sided check")
    return dict(
        nearest=first,
        rival=rival,
        shift_arcsec=round(distance * ARCSEC, 6),
        bearing_east_of_north_deg=round(math.degrees(bearing) % 360, 6),
        stable_below_one_arcsec=distance * ARCSEC >= 1,
        sides=sides,
    )


def run(folder):
    packet = json.loads(read(folder / "task.json", 65536))
    request = packet["request"]
    selection = pin(request)
    if (
        selection not in (SKY, WAVES)
        or packet["selection"] != selection
        or pin(packet["target"]) != request["proposal"]
    ):
        raise ValueError("different review")
    (key,) = request["inputs"]
    src = packet["sources"][key]["source"]
    if pin(src) != request["inputs"][key]:
        raise ValueError("changed source")
    path = "input-1.csv" if selection == SKY else "input-1.txt.gz"
    raw = read(folder / path, src["bytes"])
    if hashlib.sha256(raw).hexdigest() != src["sha256"]:
        raise ValueError("changed samples")
    result = field(raw) if selection == SKY else controls(raw)
    return dict(selection=selection, source_sha256=src["sha256"], **result)


def field(raw):
    xmm, *rows = csv.DictReader(raw.decode("ascii").splitlines())
    points = {row["id"]: position(row) for row in rows}
    if len(points) != len(rows) or len(rows) != 14 or xmm["id"] != "9328500003":
        raise ValueError("incomplete field")
    return dict(
        entries=len(points),
        step_arcsec=STEP,
        catalog=margin(position(xmm), points),
        hard=margin(position(xmm, "hard_"), points),
    )


def controls(raw):
    # Decode only the already fingerprinted station archive. Keep valid minute-40 readings.
    days = {}
    for line in gzip.decompress(raw).decode("ascii").splitlines()[2:]:
        row = line.split()
        if row[4] == "40" and row[8] != "99.00":
            day = date(*map(int, row[:3]))
            days.setdefault(day, {})[int(row[3])] = int(row[8].replace(".", ""))
    full = {d for d, v in days.items() if len(v) == 24}
    gap = {d for d, v in days.items() if len(v) == 23}
    pairs = {}
    for d in sorted(gap):
        near = sorted(k for k in full if abs((d - k).days) <= 7)
        if not near or near[0] > d or near[-1] < d:
            continue
        before = max(k for k in near if k < d)
        after = min(k for k in near if k > d)
        other = [max(days[k][h] for h in days[d]) for k in (before, after)]
        pairs[d] = (before, after, max(days[d].values()) - Fraction(sum(other), 2))
    if (len(full), len(gap), len(pairs)) != (127, 133, 114):
        raise ValueError("baseline sample differs")
    baseline = sum(v for _, _, v in pairs.values()) / len(pairs)
    if baseline != Fraction(31, 76):
        raise ValueError("baseline mean differs")
    deletions = {}
    for k in sorted(full):
        retained = [v for a, b, v in pairs.values() if k != a and k != b]
        if len(retained) == len(pairs):
            continue
        if not retained:
            raise ValueError("no remaining pairs")
        mean = sum(retained) / len(retained)
        deletions[k.isoformat()] = dict(remaining=len(retained), mean_cm=str(mean))
    means = {k: Fraction(v["mean_cm"]) for k, v in deletions.items()}
    return dict(
        full=len(full),
        gap=len(gap),
        matched=len(pairs),
        baseline_cm=str(baseline),
        distinct_controls=len(means),
        reversals=sum(v < 0 for v in means.values()),
        zero=sum(v == 0 for v in means.values()),
        lowest=[k for k, v in means.items() if v == min(means.values())],
        highest=[k for k, v in means.items() if v == max(means.values())],
        deletions=deletions,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    print(json.dumps(run(args.folder), sort_keys=True, indent=2))
