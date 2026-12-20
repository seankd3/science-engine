"""Reconstruct elapsed forecast time from a staged sky-gaps task, offline."""

import csv
import hashlib
import io
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median

HOUR = 3_600_000_000
HEADER = ["case", "station", "utc", "ra_deg", "dec_deg"]


def clock(value):
    match = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,6}))?Z", value)
    if not match:
        raise ValueError("invalid UTC clock")
    whole, digits = match.groups("")
    return datetime.fromisoformat(whole + "." + digits.ljust(6, "0") + "+00:00")


def split(raw):
    rows = csv.reader(io.StringIO(raw.decode("utf-8")), strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("unexpected columns")
    tracks = defaultdict(set)
    stations = {}
    for key, station, stamp, _, _ in rows:
        t = clock(stamp)
        if not key or not station or stations.setdefault(key, station) != station:
            raise ValueError("missing ID or mixed stations")
        if t in tracks[key]:
            raise ValueError("duplicate clock")
        tracks[key].add(t)

    excluded, cases = {}, {}
    for key, times in sorted(tracks.items()):
        days = {t.date() for t in times}
        if len(days) < 3:
            excluded[key] = dict(
                utc_dates=len(days), reason="fewer than three UTC dates"
            )
            continue
        final = max(days)
        history = sorted(t for t in times if t.date() < final)
        target = min(t for t in times if t.date() == final)
        cases[key] = stations[key], history, target
    return excluded, cases


def measure(raw):
    excluded, cases = split(raw)
    gaps = {
        key: (target - history[-1]) // timedelta(microseconds=1)
        for key, (_, history, target) in cases.items()
    }
    if not gaps:
        raise ValueError("no eligible cases")
    cutoffs = {}
    for limit in (6, 12, 18):
        selected = [key for key, gap in gaps.items() if gap < limit * HOUR]
        cutoffs[str(limit)] = dict(count=len(selected), ids=selected)
    return dict(
        source_sha256=hashlib.sha256(raw).hexdigest(),
        attempted=len(cases) + len(excluded),
        excluded=excluded,
        eligible=len(cases),
        strictly_under_hours=cutoffs,
        minimum_us=min(gaps.values()),
        median_us=median(gaps.values()),
        maximum_us=max(gaps.values()),
        by_case_us=gaps,
    )


def run(folder):
    task = json.loads((folder / "task.json").read_bytes())
    source = task["sources"]["astroos"]["source"]
    raw = (folder / "input-1.csv").read_bytes()
    result = measure(raw)
    if len(raw) != source["bytes"] or result["source_sha256"] != source["sha256"]:
        raise ValueError("source changed")
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, sort_keys=True))
