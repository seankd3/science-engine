"""Compare the two NOAA encodings of 2022 station 46042. Optional SciPy check."""

import argparse
import gzip
import hashlib
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from scipy.io import netcdf_file

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
EXPECTED = "b2466a0ea49da884cc8493019a3725c16e75561332b23076725c1def23698165"


def check(value, message):
    if not value:
        raise ValueError(message)


def compare(path):
    source = json.loads((ROOT / "datasets/monterey-2022.json").read_bytes())
    raw = (ROOT / "data/monterey-2022.txt.gz").read_bytes()
    check(hashlib.sha256(raw).hexdigest() == source["sha256"], "text archive changed")
    check(hashlib.sha256(path.read_bytes()).hexdigest() == EXPECTED, "NetCDF changed")
    text = {}
    for line in gzip.decompress(raw).decode("ascii").splitlines()[2:]:
        fields = line.split()
        at = datetime(*map(int, fields[:5]), tzinfo=timezone.utc)
        if at.minute == 40:
            check(at not in text, "duplicate text timestamp")
            text[at] = int(Decimal(fields[8]) * 100)
    copy = {}
    with netcdf_file(path, mmap=False) as f:
        t = f.variables["time"]
        z = f.variables["wave_height"]
        check(t.units == b"seconds since 1970-01-01 00:00:00 UTC", "wrong time units")
        check(z.units == b"meters" and z._FillValue == 99, "wrong units or sentinel")
        for stamp, height in zip(t[:], z[:].ravel(), strict=True):
            at = datetime.fromtimestamp(int(stamp), timezone.utc)
            if at.minute == 40 and at.second == 0:
                cm = float(height) * 100
                check(
                    at not in copy and abs(cm - round(cm)) < 0.001,
                    "unexpected NetCDF row",
                )
                copy[at] = round(cm)
    grid = {
        datetime(2022, 1, 1, 0, 40, tzinfo=timezone.utc) + timedelta(hours=i)
        for i in range(8760)
    }
    check(text.keys() <= grid and copy.keys() <= grid, "off-year timestamps")
    targets = json.loads((BASE / "bounds.json").read_bytes())["days"]
    requests = {
        datetime.fromisoformat(day).replace(
            hour=(row["sampled_gaps"] + row["other_gaps"])[0],
            minute=40,
            tzinfo=timezone.utc,
        )
        for day, row in targets.items()
        if "hit_if" in row
    }
    missing = {k for k in grid if text.get(k, 9900) == 9900}
    check(requests <= missing, "unexpected recovery target")
    return dict(
        netcdf_sha256=EXPECTED,
        slots=len(grid),
        available=len(grid - missing),
        absent=len(grid - text.keys()),
        missing=len(missing & text.keys()),
        differing_slots=sum(text.get(k) != copy.get(k) for k in grid),
        recovered=sum(copy.get(k, 9900) != 9900 for k in missing),
        decisive_slots=len(requests),
        decisive_recovered=sum(copy.get(k, 9900) != 9900 for k in requests),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netcdf", type=Path)
    print(json.dumps(compare(parser.parse_args().netcdf), sort_keys=True))
