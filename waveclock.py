"""Verify a paired, multi-station wave forecast study from the pinned raw archives."""

import argparse
import calendar
import sys
from pathlib import Path

import buoy
from roundcheck import (
    MAX_ANSWER,
    MAX_PACKET,
    alias,
    encode,
    fields,
    fingerprint,
    read,
    receipt,
    text,
)
from verify import load, require, sha

PROTOCOL = "science-engine/wave-clock-1"
COUNTS = (
    "boundary",
    "history_gap",
    "target_gap",
    "both",
    "last_only",
    "mean_only",
    "neither",
    "last_error_cm",
    "mean_error_cm",
)


def series(raw, year):
    values = [None] * ((365 + calendar.isleap(year)) * 24)
    for stamp, height in buoy.observations(raw, year):
        if stamp.minute == 40:
            values[(stamp.timetuple().tm_yday - 1) * 24 + stamp.hour] = height
    return values


def validate(values):
    require(
        type(values) is list
        and len(values) in (365 * 24, 366 * 24)
        and all(v is None or type(v) is int and 0 <= v < 9900 for v in values),
        "invalid hourly heights",
    )


def design(name):
    # Only exact, locally bundled catalog files. No link fetching or private cache.
    import catalog

    directory = catalog.BASE / "studies" / catalog.slug(name)
    require(
        not directory.is_symlink() and not directory.parent.is_symlink(),
        "invalid study directory",
    )
    plan = load(read(directory / "plan.json", MAX_ANSWER))
    fields(
        plan,
        {
            "protocol",
            "id",
            "reference",
            "sources",
            "prior",
            "question",
            "sampling",
            "methods",
            "primary",
            "secondary",
            "limits",
        },
    )
    require(plan["protocol"] == PROTOCOL and plan["id"] == name, "unexpected plan")
    sources = plan["sources"]
    require(
        type(sources) is dict
        and 2 <= len(sources) <= 64
        and plan["reference"] in sources,
        "expected reference and comparisons",
    )
    catalog_data = catalog.index()["datasets"]
    inputs = {}
    records = {}
    seen = set()
    for key, pin in sorted(sources.items()):
        fingerprint(pin)
        src = catalog.lookup(catalog_data, key)
        match = buoy.SOURCE.fullmatch(src["url"])
        require(
            len(key) <= 36
            and src["format"] == buoy.FORMAT
            and match
            and src["sha256"] == pin,
            "wrong station source",
        )
        require(match[1] not in seen and pin not in seen, "repeated station or archive")
        seen.update([match[1], pin])
        path = catalog.bundled_path(key, src)
        require(not path.parent.is_symlink(), "expected a bundled archive")
        values = series(catalog.verify_file(src, read(path, MAX_PACKET)), int(match[2]))
        validate(values)
        inputs[key] = values
        records[key] = src
    spec = dict(
        id=name,
        protocol=PROTOCOL,
        plan=plan,
        archives=records,
        cases={k: receipt(v) for k, v in inputs.items()},
    )
    return spec, inputs


def tasks(spec):
    return {
        f"{key}.{hour:02d}": (key, hour)
        for key in sorted(spec["cases"])
        for hour in range(24)
    }


def measure(values, hour):
    """Reference checker, indexed by day and start. Gaps are disjoint."""
    counts = dict.fromkeys(COUNTS, 0)
    for i in range(hour, len(values), 24):
        if i + 11 >= len(values):
            counts["boundary"] += 1
            continue
        history = values[i : i + 6]
        target = values[i + 11]
        if None in history:
            counts["history_gap"] += 1
        elif target is None:
            counts["target_gap"] += 1
        else:
            last = abs(history[5] - target)
            mean = abs((history[3] + history[4] + history[5] + 1) // 3 - target)
            counts["last_error_cm"] += last
            counts["mean_error_cm"] += mean
            counts[
                (("neither", "mean_only"), ("last_only", "both"))[last <= 25][
                    mean <= 25
                ]
            ] += 1
    return counts


def check_entry(entry, study, job, values):
    fields(entry, {"study", "task", "handle", "method", "cpu_us", "result"})
    alias(entry["handle"])
    text(entry["method"], 10)
    require(
        entry["study"] == study and entry["task"] == job["task"],
        "wrong work assignment",
    )
    cost = entry["cpu_us"]
    require(
        type(cost) is int and 0 <= cost <= 10**12, "expected integer CPU microseconds"
    )
    require(receipt(values) == job["input_sha256"], "changed observations")
    expected = measure(values, job["start_hour_utc"])
    require(
        encode(entry["result"]) == encode(expected),
        "paired counts or errors do not replay",
    )


def totals(rows):
    out = {key: sum(row[key] for row in rows) for key in COUNTS}
    pairs = sum(out[k] for k in ("both", "last_only", "mean_only", "neither"))
    out["pairs"] = pairs
    out["starts"] = pairs + out["boundary"] + out["history_gap"] + out["target_gap"]
    for name in ("last", "mean"):
        out[name + "_mae_cm"] = (
            round(out[name + "_error_cm"] / pairs, 3) if pairs else None
        )
    return out


def summarize(report):
    spec = report["manifest"]
    stations = {}
    for name in sorted(spec["cases"]):
        results = [
            report["results"][f"{name}.{hour:02d}"]["entry"]["result"]
            for hour in range(24)
        ]
        total = totals(results)
        hours = dict(last=0, mean=0, tied=0, empty=0)
        for row in results:
            delta = row["last_error_cm"] - row["mean_error_cm"]
            winner = "last" if delta < 0 else "mean" if delta > 0 else "tied"
            hours[winner if totals([row])["pairs"] else "empty"] += 1
        stations[name] = dict(**total, start_hours_by_lower_error=hours)
    tests = [row for name, row in stations.items() if name != spec["plan"]["reference"]]
    answer = (
        all(row["last_error_cm"] < row["mean_error_cm"] for row in tests)
        if all(row["pairs"] for row in tests)
        else None
    )
    return dict(
        study=receipt(spec),
        question=spec["plan"]["question"],
        checked=len(report["results"]),
        last_better_at_all_additional_stations=answer,
        stations=stations,
        limitations=spec["plan"]["limits"],
    )


def audit(report, spec, inputs, mine=()):
    fields(report, {"manifest", "results"})
    pin = receipt(spec)
    require(receipt(report["manifest"]) == pin, "source or study changed")
    jobs = tasks(spec)
    fields(report["results"], set(jobs))
    tokens = set()
    for task, (case, hour) in jobs.items():
        row = report["results"][task]
        fields(row, {"entry", "receipt"})
        token = receipt(row["entry"])
        require(token == row["receipt"], "changed contribution")
        check_entry(
            row["entry"],
            pin,
            dict(task=task, start_hour_utc=hour, input_sha256=spec["cases"][case]),
            inputs[case],
        )
        tokens.add(token)
    require(set(mine) <= tokens, "missing contributor receipt")
    return summarize(report)


def combine(spec, inputs, batches):
    results = {}
    for batch in batches:
        require(type(batch) is list and batch, "empty batch")
        for entry in batch:
            task = entry["task"]
            require(task not in results, "overlapping tasks")
            results[task] = dict(entry=entry, receipt=receipt(entry))
    report = dict(manifest=spec, results=results)
    require(len(encode(report)) <= MAX_PACKET, "study report too large")
    audit(report, spec, inputs)
    return report


def render(report, summary):
    spec = report["manifest"]
    answer = summary["last_better_at_all_additional_stations"]
    answer_text = {True: "Yes", False: "No", None: "Insufficient coverage"}[answer]
    lines = [
        "# Six-hour wave predictions",
        "",
        f"Did repeating the last reading give lower mean absolute error than averaging the last three at every additional station? **{answer_text}.**",
        "",
        "[Study plan](manifest.json) · [Checked results](summary.json) · [All contributions](report.json) · [Repeat or extend this study](../../../../COOPERATE.md)",
        "",
        "Lower error is better. The last column counts start hours at which the last reading won, the mean won, the errors tied or there were no pairs, in that order.",
        "",
        "| Station | Role | Paired windows | Last error (cm) | Mean error (cm) | Hours |",
        "|---|---|---:|---:|---:|---|",
    ]
    for key, row in summary["stations"].items():
        role = "Reference" if key == spec["plan"]["reference"] else "Additional"
        hours = row["start_hours_by_lower_error"]
        lines.append(
            f"| [{key}](../../../../datasets/{key}.json) | {role} | {row['pairs']} | {row['last_mae_cm']} | {row['mean_mae_cm']} | {hours['last']} / {hours['mean']} / {hours['tied']} / {hours['empty']} |"
        )
    lines.extend(
        [
            "",
            "## Coverage",
            "",
            "Each start counts once. Exclusions are applied from left to right. The final four columns show whether each method was within 25 cm of the recorded target.",
            "",
            "| Dataset | Starts | Past year end | History gap | Target gap | Both | Last only | Mean only | Neither |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for key, row in summary["stations"].items():
        lines.append(
            "| "
            + key
            + " | "
            + " | ".join(str(row[k]) for k in ("starts", *COUNTS[:7]))
            + " |"
        )
    cpu = sum(row["entry"]["cpu_us"] for row in report["results"].values())
    lines.extend(
        [
            "",
            f"{summary['checked']} checked tasks. Workers reported {cpu:,} CPU microseconds for the comparison loops. This excludes loading, checking, coordination and transfer. The checker verifies the counts and errors. It cannot certify elapsed time or contributor identity.",
            "",
            "These are overlapping historical windows. Uneven coverage and correlated weather limit the comparison. No operational forecast or significance claim follows. The measurements come from NOAA/NWS NDBC. This analysis is unofficial.",
            "",
        ]
    )
    return ("\n".join(lines)).encode()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cmds = cli.add_subparsers(dest="action", required=True)
    for action in ("plan", "combine", "replay"):
        p = cmds.add_parser(action)
        p.add_argument("name")
        if action == "combine":
            p.add_argument("files", nargs="+", type=Path)
        elif action == "replay":
            p.add_argument("report", type=Path)
            p.add_argument("--receipt", action="append", default=[])
            p.add_argument("--pin")
    cli.add_argument("--root", type=Path, help="wave study data repository")
    args = cli.parse_args()
    if args.root:
        import catalog

        catalog.use_root(args.root)
    spec, inputs = design(args.name)
    if args.action == "plan":
        return dict(study=receipt(spec), manifest=spec, tasks=len(tasks(spec)))
    if args.action == "combine":
        return combine(spec, inputs, (load(read(p, MAX_PACKET)) for p in args.files))
    raw = read(args.report, MAX_PACKET)
    require(args.pin is None or sha(raw) == args.pin, "report fingerprint differs")
    return audit(load(raw), spec, inputs, args.receipt)


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(encode(main()))
    except (KeyError, TypeError, ValueError, OSError, RecursionError) as exc:
        sys.exit(str(exc))
