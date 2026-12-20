"""Offline scoring functions. Python 3.10+."""

import hashlib
import json
import math

ROUNDS = ("marine", "seismic", "astronomy")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(entries):
    result = dict(entries)
    require(len(result) == len(entries), "duplicate key")
    return result


def load(raw):
    return json.loads(raw, object_pairs_hook=unique)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sky_position(v):
    require(
        type(v) is list
        and len(v) == 2
        and all(type(x) in (int, float) for x in v)
        and 0 <= v[0] < 360
        and -90 <= v[1] <= 90,
        "expected [RA, Dec] in degrees",
    )


def separation(a, b):
    sky_position(a)
    sky_position(b)
    x, y = map(math.radians, a)
    u, v = map(math.radians, b)
    h = (
        math.sin((y - v) / 2) ** 2
        + math.cos(y) * math.cos(v) * math.sin((x - u) / 2) ** 2
    )
    return 7200 * math.degrees(math.asin(min(1, math.sqrt(h))))


def evaluate(name, challenge, revealed, response):
    require(name in ROUNDS, "unknown challenge")
    cases = load(challenge)["cases"]
    require(set(cases) == set(revealed) and cases, "missing judge data")
    require(
        set(response) == {"challenge", "method", "handle", "picks"}
        and response["challenge"] == sha(challenge),
        "wrong challenge",
    )
    picks = response["picks"]
    require(
        type(picks) is dict and set(cases) == set(picks),
        "answer every case, null to abstain",
    )
    hits, misses, unused = 0, 0, 0
    used = set()
    for case, value in picks.items():
        if value is None:
            unused += 1
            continue
        if name == "marine":
            require(
                isinstance(value, str) and value in cases[case] and value not in used,
                "invalid match",
            )
            used.add(value)
            correct = value == revealed[case]
        elif name == "astronomy":
            correct = separation(value, revealed[case]) <= 30
        else:
            require(type(value) is int and 8 <= value <= 351, "invalid bin")
            a, b = cases[case]
            c = revealed[case]["third"]
            correct = a[value] >= 9 and all(
                any(trace[t] >= 9 for t in range(value - 2, value + 3))
                for trace in (b, c)
            )
        hits += int(correct)
        misses += int(not correct)
    return dict(matches=hits, misses=misses, abstained=unused, points=hits - misses)
