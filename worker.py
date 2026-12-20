"""Bounded, standard-library cooperative worker. Accept data only from the local API."""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

from agent import HOME, call, identifier
from offsets import LIMITS, PROTOCOL, replay, tasks
from roundcheck import encode, receipt, trace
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


def answer(spec, assignment, handle):
    study = receipt(spec)
    require(
        spec["protocol"] == PROTOCOL and assignment["study"] == study, "unknown study"
    )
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
    require(receipt(spec) == pin and spec["protocol"] == PROTOCOL, "unexpected study")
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
    for name in ("work", "download"):
        p = cmds.add_parser(name)
        p.add_argument("study")
        p.add_argument("pin")
        if name == "work":
            p.add_argument("handle")
            p.add_argument("--limit", type=int, default=1)
        else:
            p.add_argument("folder", type=Path)
    args = cli.parse_args()
    if args.action == "list":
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
