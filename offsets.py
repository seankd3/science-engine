"""Replay an entire cooperative timing study using only released files and Python 3.10+."""

import argparse
from pathlib import Path

from roundcheck import (
    MAX_ANSWER,
    MAX_ENTRIES,
    MAX_PACKET,
    alias,
    audit,
    encode,
    fields,
    fingerprint,
    read,
    receipt,
    text,
)
from verify import load, require, sha

PROTOCOL = "science-engine/offsets-1"
THRESHOLDS = [8, 9, 10, 11, 12]
N = 360
LIMITS = dict(
    challenge=MAX_PACKET,
    roster=MAX_ANSWER,
    release=MAX_PACKET + MAX_ENTRIES * (MAX_ANSWER + 128),
)
RULE = (
    "For each circular delay b,c in 0..359 look for any i=8..351 with A[i]>=threshold "
    "and both max(B[(i+d-b)%360]) and max(C[(i+d-c)%360]) >=threshold, "
    "taking d=-2..2 separately for each. Pack hits in b order, 45 bytes per row, "
    "little endian with bit c. Return SHA-256 of the 16200 bytes as grid_sha256, "
    "plus aligned (0 or 1 at b=c=0), fixed_b (b=0 row count), fixed_c (c=0 column count), "
    "and total (all hit cells). All counts include the aligned cell."
)


def design(name, source, public):
    files = {
        key: read(public / (key + ".json"), limit) for key, limit in LIMITS.items()
    }
    hashes = {k: sha(raw) for k, raw in files.items()}
    audit(**files, challenge_id=hashes["challenge"], roster_id=hashes["roster"])
    packet = load(files["challenge"])
    project = packet["project"]
    require(project["mission"] == "seismic", "need a revealed seismic round")
    truth = load(files["release"])["reveal"]["truth"]
    traces = {k: [*ab, truth[k]["third"]] for k, ab in packet["cases"].items()}
    spec = dict(
        protocol=PROTOCOL,
        id=name,
        source=source,
        files=hashes,
        project=project,
        question="How often does at least one three-station coincidence survive changes to station timing?",
        rule=RULE,
        thresholds=THRESHOLDS,
        alignments_per_task=N * N,
        limitations="Exploratory sensitivity check on selected derived windows. Shifts overlap and preserve transients. Counts are not independent trials, a significance test or evidence of cause.",
        cases={k: receipt(v) for k, v in traces.items()},
    )
    return spec, traces


def tasks(spec):
    return {
        f"{case}.{level}": (case, level)
        for case in sorted(spec["cases"])
        for level in spec["thresholds"]
    }


def check_grid(traces, level):
    """Use circular bit rotations. At A bin i, detector peaks j allow delays i-j +/-2."""
    a, b, c = traces
    mask = (1 << N) - 1

    def rotate(bits, n):
        return ((bits << n) | (bits >> (N - n))) & mask

    def near(series):
        bits = sum(1 << (-j % N) for j, x in enumerate(series) if x >= level)
        return (
            bits
            | rotate(bits, 1)
            | rotate(bits, 2)
            | rotate(bits, N - 1)
            | rotate(bits, N - 2)
        )

    left, right = near(b), near(c)
    rows = [0] * N
    for i in range(8, 352):
        if a[i] >= level:
            options = rotate(left, i)
            cols = rotate(right, i)
            while options:
                low = options & -options
                rows[low.bit_length() - 1] |= cols
                options ^= low
    return dict(
        grid_sha256=sha(b"".join(row.to_bytes(45, "little") for row in rows)),
        aligned=rows[0] & 1,
        fixed_b=rows[0].bit_count(),
        fixed_c=sum(row & 1 for row in rows),
        total=sum(row.bit_count() for row in rows),
    )


def check_entry(entry, study, job, traces):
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
    require(receipt(traces) == job["input_sha256"], "changed recordings")
    expected = check_grid(traces, job["threshold"])
    require(encode(entry["result"]) == encode(expected), "grid or counts do not replay")


def summarize(report):
    spec = report["manifest"]
    data = report["results"]
    rows = []
    for level in spec["thresholds"]:
        values = [data[f"{case}.{level}"]["entry"]["result"] for case in spec["cases"]]
        hits = sum(x["aligned"] for x in values)
        rows.append(
            dict(
                threshold=level,
                windows=len(values),
                aligned=hits,
                windows_with_any_possible_hit=sum(v["total"] > 0 for v in values),
                shifted_hits=sum(v["total"] for v in values) - hits,
                shifted_window_pairs=len(values) * (N * N - 1),
                c_only_hits=sum(v["fixed_b"] for v in values) - hits,
                c_only_window_pairs=len(values) * (N - 1),
            )
        )
    return dict(
        study=receipt(spec),
        checked=len(data),
        alignment_cells=len(data) * N * N,
        question=spec["question"],
        limitations=spec["limitations"],
        counting="Each window counts at most once per delay pair. Shifted counts exclude (0,0). C-only counts keep A and B fixed.",
        thresholds=rows,
    )


def replay(folder, pin, mine=(), report_pin=None):
    fingerprint(pin)
    report = load(read(folder / "report.json", MAX_PACKET))
    fields(report, {"manifest", "results"})
    if report_pin is not None:
        require(receipt(report) == report_pin, "completed report changed")
    spec = report["manifest"]
    require(receipt(spec) == pin, "study differs from saved fingerprint")
    original, traces = design(spec["id"], spec["source"], folder)
    require(receipt(original) == pin, "source data or protocol changed")
    work = tasks(spec)
    fields(report["results"], set(work))
    seen = set()
    for task, (case, level) in work.items():
        row = report["results"][task]
        fields(row, {"receipt", "entry"})
        entry = row["entry"]
        require(row["receipt"] == receipt(entry), "bad receipt")
        check_entry(
            entry,
            pin,
            dict(task=task, threshold=level, input_sha256=spec["cases"][case]),
            traces[case],
        )
        seen.add(row["receipt"])
    require(set(mine) <= seen, "missing contributor receipt")
    return summarize(report)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("study_sha256")
    cli.add_argument("--receipt", action="append", default=[])
    cli.add_argument(
        "--report-pin", help="Saved fingerprint of the completed result and attribution"
    )
    args = cli.parse_args()
    print(
        encode(
            replay(args.folder, args.study_sha256, args.receipt, args.report_pin)
        ).decode(),
        end="",
    )
