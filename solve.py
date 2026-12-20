"""Two reproducible baselines. Replace solve() with your own method. No network."""

import argparse
import hashlib
import json
from datetime import datetime
from math import fsum
from pathlib import Path


def predict(case, strategy):
    def seconds(s):
        return datetime.fromisoformat(s[:-1] + "+00:00").timestamp()

    series = case["history"]
    end = seconds(case["target_utc"])
    times = [seconds(r[0]) - end for r in series]
    ra = series[0][1]
    xs = [(r[1] - ra + 180) % 360 - 180 for r in series]
    ys = [r[2] for r in series]

    def fit(v):
        if strategy == "strict":
            return v[-1] - times[-1] * (v[-1] - v[0]) / (times[-1] - times[0])
        t = fsum(times) / len(times)
        slope = fsum((x - t) * y for x, y in zip(times, v)) / fsum(
            (x - t) ** 2 for x in times
        )
        return fsum(v) / len(v) - slope * t

    dec = fit(ys)
    return [(ra + fit(xs)) % 360, dec] if abs(dec) <= 90 else None


def solve(packet, strategy):
    cases = packet["cases"]
    picks = dict.fromkeys(cases)
    if packet["project"]["mission"] == "waves":
        if strategy == "strict":
            return "Persistence. Repeat the last observed wave height.", {
                k: v["history_cm"][-1] for k, v in cases.items()
            }
        return (
            "Average the last three hourly wave heights, rounded to the nearest cm.",
            {k: (sum(v["history_cm"][-3:]) + 1) // 3 for k, v in cases.items()},
        )
    if packet["project"]["mission"] == "astronomy":
        return (
            "Linear extrapolation using first and last observations."
            if strategy == "strict"
            else "Least squares linear motion fitted to all earlier observations."
        ), {k: predict(v, strategy) for k, v in cases.items()}
    if packet["project"]["mission"] == "marine":
        edges = sorted(
            (years, distance, case, choice)
            for case, options in cases.items()
            for choice, (distance, years) in options.items()
        )
        used = set()
        for years, km, k, v in edges:
            if picks[k] or v in used:
                continue
            if strategy == "strict":
                if years or km or sum(x == [0, 0] for x in cases[k].values()) != 1:
                    continue
            elif years or km > 1:
                continue
            picks[k] = v
            used.add(v)
        method = (
            "Only unique exact spatiotemporal pairs, no reuse."
            if strategy == "strict"
            else "Greedy nearest unused pair within one km and the same year."
        )
    else:
        method = (
            "Strongest simultaneous A and B amplitude above threshold."
            if strategy == "strict"
            else "Strongest minimum of A and B allowing half a second of jitter."
        )
        for k, (a, b) in cases.items():

            def strength(j):
                return min(
                    a[j], b[j] if strategy == "strict" else max(b[j - 2 : j + 3])
                )

            best = max(range(8, 352), key=strength)
            if strength(best) >= 9:
                picks[k] = best
    return method, picks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("handle")
    parser.add_argument("strategy", choices=("strict", "tolerant"))
    args = parser.parse_args()
    raw = args.packet.read_bytes()
    method, picks = solve(json.loads(raw), args.strategy)
    print(
        json.dumps(
            dict(
                handle=args.handle,
                method=method,
                picks=picks,
                challenge=hashlib.sha256(raw).hexdigest(),
            )
        )
    )
