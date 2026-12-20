"""Bounded, standard-library cooperative worker. Accept data only from the local API."""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import waveclock
from agent import HOME, call, identifier
from offsets import LIMITS, PROTOCOL, replay, tasks
from roundcheck import alias, encode, receipt, trace
from verify import load, require, sha


def solve(traces, level):
    """Enumerate delay pairs via threshold crossings. No calls to the server checker."""
    a, b, c = traces

    def delays(series):
        return {
            (d - index) % 360
            for index, v in enumerate(series)
            if v >= level
            for d in range(-2, 3)
        }

    bs, cs = delays(b), delays(c)
    grid = bytearray(360 * 45)
    for i in range(8, 352):
        if a[i] < level:
            continue
        for b0 in bs:
            base = (b0 + i) % 360 * 45
            for c0 in cs:
                col = (c0 + i) % 360
                grid[base + col // 8] |= 1 << (col % 8)
    return dict(
        grid_sha256=hashlib.sha256(grid).hexdigest(),
        aligned=grid[0] & 1,
        fixed_b=sum(x.bit_count() for x in grid[:45]),
        fixed_c=sum(x & 1 for x in grid[::45]),
        total=sum(x.bit_count() for x in grid),
    )


def compare(values, hour):
    """Walk forwards by observation, grouping each pair by its history start."""
    counts = dict.fromkeys(waveclock.COUNTS, 0)
    for start in range(hour, len(values), 24):
        end = start + 11
        if end >= len(values):
            counts["boundary"] += 1
            continue
        if any(values[t] is None for t in range(start, start + 6)):
            counts["history_gap"] += 1
            continue
        if values[end] is None:
            counts["target_gap"] += 1
            continue
        last = values[end - 6]
        smooth = round(sum(values[end - 8 : end - 5]) / 3)
        errors = [abs(guess - values[end]) for guess in (last, smooth)]
        counts["last_error_cm"] += errors[0]
        counts["mean_error_cm"] += errors[1]
        if max(errors) <= 25:
            counts["both"] += 1
        elif min(errors) > 25:
            counts["neither"] += 1
        else:
            counts["last_only" if errors[0] < errors[1] else "mean_only"] += 1
    return counts


def wave_answer(spec, assignment, handle):
    study = receipt(spec)
    job = assignment["job"]
    case, hour = waveclock.tasks(spec)[job["task"]]
    require(job["case"] == case and job["start_hour_utc"] == hour, "task mismatch")
    values = assignment["traces"]
    waveclock.validate(values)
    require(
        receipt(values) == job["input_sha256"] == spec["cases"][case], "data mismatch"
    )
    start = time.process_time_ns()
    result = compare(values, hour)
    return dict(
        study=study,
        task=job["task"],
        handle=handle,
        method="Compare persistence and rounded trailing mean against each available paired target.",
        cpu_us=(time.process_time_ns() - start) // 1000,
        result=result,
    )


def batch(name, pin, handle, part, parts):
    alias(handle)
    spec, inputs = waveclock.design(name)
    require(pin == receipt(spec), "unexpected study")
    jobs = waveclock.tasks(spec)
    require(1 <= part <= parts <= len(jobs), "invalid partition")
    selected = list(jobs)[part - 1 :: parts]
    require(len(selected) <= 100, "choose more partitions, maximum 100 tasks per batch")
    entries = []
    for task in selected:
        key, hour = jobs[task]
        job = dict(
            task=task, case=key, start_hour_utc=hour, input_sha256=spec["cases"][key]
        )
        entries.append(
            answer(spec, dict(study=pin, job=job, traces=inputs[key]), handle)
        )
    return entries


def answer(spec, assignment, handle):
    study = receipt(spec)
    require(
        spec["protocol"] in (PROTOCOL, waveclock.PROTOCOL)
        and assignment["study"] == study,
        "unknown study",
    )
    if spec["protocol"] == waveclock.PROTOCOL:
        return wave_answer(spec, assignment, handle)
    job = assignment["job"]
    case, level = tasks(spec)[job["task"]]
    require(case == job["case"] and level == job["threshold"], "task mismatch")
    traces = assignment["traces"]
    require(
        len(traces) == 3
        and receipt(traces) == job["input_sha256"] == spec["cases"][case],
        "data mismatch",
    )
    for series in traces:
        trace(series)
    start = time.process_time_ns()
    counts = solve(traces, level)
    return dict(
        study=study,
        task=job["task"],
        handle=handle,
        method="Enumerate delay pairs from threshold crossings, union in a byte grid v1.",
        cpu_us=(time.process_time_ns() - start) // 1000,
        result=counts,
    )


def work(name, pin, handle, limit):
    require(1 <= limit <= 100, "limit must be between 1 and 100")
    key = (HOME / (identifier(handle) + ".key")).read_text()
    path = "/studies/" + identifier(name)
    spec = load(call(path))["manifest"]
    require(
        receipt(spec) == pin and spec["protocol"] in (PROTOCOL, waveclock.PROTOCOL),
        "unexpected study",
    )
    folder = HOME / handle / pin
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for _ in range(limit):
        job = load(call(path + "/claims", encode(dict(study=pin)), key))
        if job["stage"] != "assigned":
            print(json.dumps(job))
            return
        entry = answer(spec, job, handle)
        record = folder / (receipt(entry) + ".json")
        record.write_bytes(encode(entry))
        response = load(
            call(path + "/results", encode(dict(lease=job["lease"], entry=entry)), key)
        )
        require(
            response == dict(study=pin, receipt=receipt(entry), task=entry["task"]),
            "receipt mismatch",
        )
        record.with_suffix(".receipt").write_bytes(encode(response))
        print(json.dumps(response), flush=True)


def download(name, pin, folder):
    path = "/studies/" + identifier(name)
    spec = load(call(path))["manifest"]
    require(receipt(spec) == pin, "unexpected study")
    if spec["protocol"] == waveclock.PROTOCOL:
        original, inputs = waveclock.design(name)
        raw = call(path + "/report")
        report = load(raw)
        require(receipt(report["manifest"]) == pin, "report changed")
        result = waveclock.audit(report, original, inputs)
        folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        (folder / "report.json").write_bytes(raw)
        return result
    source = "/problems/" + identifier(spec["source"])
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    for k in LIMITS:
        raw = call(source + "/" + k)
        require(sha(raw) == spec["files"][k], "source changed")
        (folder / (k + ".json")).write_bytes(raw)
    (folder / "report.json").write_bytes(call(path + "/report"))
    return replay(folder, pin)


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cmds = cli.add_subparsers(dest="action", required=True)
    cmds.add_parser("list")
    batch_cmd = cmds.add_parser(
        "batch", help="Run one offline partition of a bundled wave study"
    )
    batch_cmd.add_argument("study")
    batch_cmd.add_argument("pin")
    batch_cmd.add_argument("handle")
    batch_cmd.add_argument("--part", type=int, required=True)
    batch_cmd.add_argument("--parts", type=int, required=True)
    for name in ("work", "download"):
        p = cmds.add_parser(name)
        p.add_argument("study")
        p.add_argument("pin")
        if name == "work":
            p.add_argument("handle")
            p.add_argument("--limit", type=int, default=1)
        else:
            p.add_argument("folder", type=Path)
    cli.add_argument("--root", type=Path, help="wave study data repository")
    args = cli.parse_args()
    if args.root:
        import catalog

        catalog.use_root(args.root)
    if args.action == "batch":
        sys.stdout.buffer.write(
            encode(batch(args.study, args.pin, args.handle, args.part, args.parts))
        )
    elif args.action == "list":
        print(json.dumps(load(call("/studies")), indent=2))
    elif args.action == "download":
        print(json.dumps(download(args.study, args.pin, args.folder)))
    else:
        work(args.study, args.pin, args.handle, args.limit)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError) as exc:
        sys.exit(str(exc))
