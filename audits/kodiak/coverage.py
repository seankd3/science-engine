"""Find uncertain camera joins from labels alone. No media access."""

import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import parts
from public_client import Exchange
from verify import require

ROOT = Path(__file__).resolve().parents[2]


def time(row):
    value = Path(row["path"]).name.split("_")[2]
    return datetime.strptime(value, "%Y%m%dT%H%M%SZ")


def candidates(still, clips, duration, margin):
    """Is the same unique match guaranteed across all allowed relative offsets?"""
    possible = []
    definite = []
    for start, row in clips:
        delta = int((still - start).total_seconds())
        if -margin <= delta < duration + margin:
            possible.append(row)
        if margin <= delta < duration - margin:
            definite.append(row)
    return possible, len(possible) == len(definite) == 1


def estimate(stills, clips, duration, margin):
    unresolved = []
    needed = {}
    for stamp, row in stills:
        options, unique = candidates(stamp, clips, duration, margin)
        if not unique:
            unresolved.append(dict(still=row["id"], clips=[r["id"] for r in options]))
            for item in [row, *options]:
                needed[item["id"]] = item["read_bytes"]
    return dict(
        margin_seconds=margin,
        stable=len(stills) - len(unresolved),
        flagged=len(unresolved),
        clips=len(needed) - len(unresolved),
        read_bytes=sum(needed.values()),
        **({"cases": unresolved} if margin == 2 else {}),
    )


def report():
    api = Exchange(mirror=ROOT)
    pins = {}

    def rows(kind, suffix):
        key = "kodiak-" + kind
        _, spec = parts.open_list(api, key)
        view = parts.listing(spec, suffix)
        pins[key] = view["collection"]
        return sorted(
            ((time(item), item) for item in view["items"]), key=lambda r: r[0]
        )

    stills = rows("images", "_ROVHD.jpg")
    clips = rows("videos", "_ROVHD_Low.mp4")
    require(stills and clips, "missing camera")
    intervals = Counter(
        int((b - a).total_seconds()) for (a, _), (b, _) in zip(clips, clips[1:])
    )
    duration = 300
    return dict(
        collections=pins,
        stills=len(stills),
        clips=len(clips),
        all_read_bytes=sum(row["read_bytes"] for _, row in stills + clips),
        assumed_seconds=duration,
        start_spacing_seconds={str(k): v for k, v in intervals.items()},
        scenarios=[estimate(stills, clips, duration, m) for m in (0, 1, 2, 5, 10)],
        scope="Nominal windows from labels only. No measured durations, clock bounds or accuracy estimates.",
    )


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
