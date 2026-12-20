"""Rebuild an open request and compare local instrument records at exact UTC times."""

import argparse
import json
import os
import sys
from datetime import timedelta
from pathlib import Path

import catalog
import network
import public_client as client
import research
import series
from roundcheck import (
    MAX_ANSWER,
    MAX_PACKET,
    encode,
    fields,
    fingerprint,
    read,
    receipt,
)
from verify import load, require

PROTOCOL = "science-engine/one-gap-1"
MAX_LOGS = 8
IDENTITY = ("instrument", "quantity", "unit", "places")


def validate(rule):
    fields(
        rule,
        {
            "protocol",
            "test",
            "dataset",
            "series",
            "block",
            "offsets",
            "tolerance_ticks",
            "required_hits",
            "valid_ticks",
        },
    )
    require(rule["protocol"] == PROTOCOL, "unknown measurement request")
    fingerprint(rule["test"])
    fingerprint(rule["series"])
    catalog.slug(rule["dataset"])
    require(type(rule["required_hits"]) is int, "expected integer hit target")
    limits = rule["valid_ticks"]
    require(
        limits is None
        or (
            type(limits) is list
            and len(limits) == 2
            and all(type(v) is int for v in limits)
            and limits[0] <= limits[1]
        ),
        "invalid reading range",
    )
    require(len(encode(rule)) <= 4096, "request too large")


def check_range(rule, values):
    limits = rule["valid_ticks"]
    if limits is not None:
        require(
            all(limits[0] <= v <= limits[1] for v in values if type(v) is int),
            "reading outside study range, check quality and missing codes",
        )


def request(rule, info, slots):
    """Each target is the only gap in a distinct unresolved block."""
    validate(rule)
    require(
        receipt(info) == rule["series"] and receipt(slots) == info["samples_sha256"],
        "measurement grid changed",
    )
    spec = info["definition"]
    check_range(rule, slots)
    bounds = series.peak_bounds(
        slots, rule["block"], rule["offsets"], rule["tolerance_ticks"]
    )
    lower, upper = bounds["lower_hits"], bounds["upper_hits"]
    goal = rule["required_hits"]
    require(lower < goal <= upper, "decision already settled or impossible target")
    start = series.stamp(spec["start"])
    targets = {}
    for i, row in enumerate(bounds["rows"]):
        if "hit_if" not in row:
            continue
        (gap,) = row["sampled_gaps"] + row["other_gaps"]
        index = i * rule["block"] + gap
        utc = start + timedelta(seconds=index * spec["step_seconds"])
        targets[utc.isoformat() + "Z"] = dict(
            slot=index, original=slots[index], hit_if=row["hit_if"]
        )
    require(targets, "no decisive one-gap observations")
    summary = dict(
        rule=rule,
        **{k: spec[k] for k in IDENTITY},
        blocks=len(bounds["rows"]),
        lower_hits=lower,
        upper_hits=upper,
        targets=len(targets),
        targets_sha256=receipt(targets),
    )
    return summary, targets


def publish(questions, feed):
    """Retire requests when either the exact test or the source series expires."""
    for name, rule in catalog.records("requests"):
        validate(rule)
        require(name in questions, "unknown request question")
        q = questions[name]
        source = feed.get(rule["dataset"], {})
        if (
            not q["next"]
            or receipt(q["next"]) != rule["test"]
            or receipt(source.get("series")) != rule["series"]
        ):
            continue
        meta = source["source"]
        path = catalog.bundled_path(rule["dataset"], meta)
        raw = read(path, MAX_PACKET)
        info, slots = series.extract(source["series"]["definition"], meta, raw)
        q["measurements"], _ = request(rule, info, slots)


def verify_request(api, name, expected=None):
    task = load(api.next_tests(catalog.slug(name)))
    research.replay(task["record"])
    summary = api.index["questions"][name].get("measurements")
    require(summary is not None, "no live measurement request")
    rule = summary["rule"]
    validate(rule)
    require(rule["test"] == receipt(task["next"]), "request test changed")
    require(expected is None or receipt(summary) == expected, "request changed")
    return summary


def match(summary, info, original, logs):
    """Match local series without imputation, votes or interpolating timestamps."""
    require(len(logs) <= MAX_LOGS, "too many logs")
    rule = summary["rule"]
    rebuilt, targets = request(rule, info, original)
    require(encode(summary) == encode(rebuilt), "request differs from observations")
    baseline = info["definition"]
    start = series.stamp(baseline["start"])
    step = timedelta(seconds=baseline["step_seconds"])
    hits_by_slot = {t["slot"]: {} for t in targets.values()}
    sources = {}
    for other, values in logs:
        spec = other["definition"]
        key = receipt(other)
        require(key not in sources, "duplicate log")
        require(receipt(values) == other["samples_sha256"], "log changed")
        require(
            all(spec[k] == baseline[k] for k in IDENTITY),
            "instrument, quantity, unit or precision differs",
        )
        check_range(rule, values)
        offset = series.stamp(spec["start"]) - start
        stride = timedelta(seconds=spec["step_seconds"])
        aligned = known = disagreements = 0
        for i, v in enumerate(values):
            if v == "absent":
                continue
            slot, extra = divmod(offset + i * stride, step)
            if extra or not 0 <= slot < len(original):
                continue
            aligned += 1
            if slot in hits_by_slot:
                hits_by_slot[slot][key] = v
            elif type(original[slot]) is int and type(v) is int:
                known += 1
                disagreements += original[slot] != v
        sources[key] = dict(
            aligned_rows=aligned, known_pairs=known, disagreements=disagreements
        )

    counts = dict(no_row=0, missing=0, flagged=0, conflict=0, hit=0, miss=0)
    filled = original.copy()
    for row in targets.values():
        matches = hits_by_slot[row["slot"]]
        row["readings"] = matches
        available = {v for v in matches.values() if type(v) is int}
        if not matches:
            status = "no_row"
        elif (
            len(available) > 1
            or (available and "flagged" in matches.values())
            or any(
                sources[k]["disagreements"]
                for k, v in matches.items()
                if type(v) is int
            )
        ):
            status = "conflict"
        elif not available:
            status = "flagged" if "flagged" in matches.values() else "missing"
        else:
            (v,) = available
            ((relation, threshold),) = row["hit_if"].items()
            hit = v >= threshold if relation == "at_least" else v <= threshold
            status = "hit" if hit else "miss"
            filled[row["slot"]] = v
        row["status"] = status
        counts[status] += 1

    updated = series.peak_bounds(
        filled, rule["block"], rule["offsets"], rule["tolerance_ticks"]
    )
    low, high = updated["lower_hits"], updated["upper_hits"]
    require(
        low == summary["lower_hits"] + counts["hit"]
        and high == summary["upper_hits"] - counts["miss"],
        "threshold and replay disagree",
    )
    return dict(
        request=summary,
        logs=sources,
        counts=counts,
        targets=targets,
        if_verified=dict(
            lower_hits=low,
            upper_hits=high,
            misses_needed_to_rule_out=max(0, high - rule["required_hits"] + 1),
            hits_needed_to_reach=max(0, rule["required_hits"] - low),
        ),
        scope="Private candidates in integer ticks. Verify original observations, timing, calibration and quality before drawing conclusions. Copies provide no independent evidence.",
    )


def main():
    import sensor

    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("question")
    where = cli.add_mutually_exclusive_group(required=True)
    where.add_argument("--mirror", type=Path)
    where.add_argument("--ref", help="Full commit ID for a public release")
    cli.add_argument("--repo", help="Public repository with --ref")
    cli.add_argument("--pin", help="Expected exchange index digest")
    cli.add_argument("--expect", help="Expected measurement request digest")
    cli.add_argument("--max-bytes", type=int, default=MAX_PACKET)
    cli.add_argument(
        "--log",
        nargs=2,
        action="append",
        type=Path,
        metavar=("METADATA", "CSV"),
        default=[],
    )
    a = cli.parse_args()
    require(len(a.log) <= MAX_LOGS, "too many logs")
    if a.ref is not None:
        require(
            len(a.ref) == 40 and all(c in "0123456789abcdef" for c in a.ref),
            "use a full commit ID",
        )
    api = client.Exchange(ref=a.ref or "main", mirror=a.mirror, repo=a.repo, pin=a.pin)
    summary = verify_request(api, a.question, a.expect)
    rule = summary["rule"]
    info, original = series.replay(api, rule["dataset"], rule["series"], a.max_bytes)
    # Complete all public reads before opening any owner-selected files.
    logs = []
    for meta, csv in a.log:
        _, local, slots = sensor.readings(
            load(read(meta, MAX_ANSWER)), read(csv, MAX_PACKET)
        )
        logs.append((local, slots))
    print(json.dumps(match(summary, info, original, logs), sort_keys=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except network.ERRORS as exc:
        sys.exit(f"Cannot check measurements: {exc}")
