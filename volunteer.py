"""Run or verify one batch of open work against an explicit study revision."""

import argparse
import http.client
import sys
from pathlib import Path

import buoy
import catalog
import public_client
import waveclock
from roundcheck import (
    MAX_ANSWER,
    MAX_PACKET,
    alias,
    encode,
    fields,
    fingerprint,
    read,
    receipt,
)
from verify import load, require


def approvals():
    path = catalog.BASE / "public_work.json"
    if not path.exists():
        return {}
    pins = load(read(path, MAX_ANSWER))
    require(type(pins) is dict, "expected approved work")
    for name, pin in pins.items():
        catalog.slug(name)
        fingerprint(pin)
    return pins


def jobs(spec):
    require(
        spec["protocol"] == waveclock.PROTOCOL and 2 <= len(spec["cases"]) <= 64,
        "unexpected work protocol or size",
    )
    fields(spec["archives"], set(spec["cases"]))
    for key, pin in spec["cases"].items():
        catalog.slug(key)
        fingerprint(pin)
    return waveclock.tasks(spec)


def job(task, spec, assignments):
    require(task in assignments, "unknown assignment")
    case, hour = assignments[task]
    return dict(
        task=task, case=case, start_hour_utc=hour, input_sha256=spec["cases"][case]
    )


def participant(handle):
    alias(handle)
    require(handle.lower() not in catalog.BASELINES, "reserved alias")


def check_batch(spec, inputs, results, batch):
    """A batch is one alias, one station, one or more disjoint hours."""
    require(type(batch) is list and 1 <= len(batch) <= 24, "expected 1 to 24 entries")
    assignments = jobs(spec)
    pin = receipt(spec)
    handle = batch[0]["handle"]
    participant(handle)
    station = job(batch[0]["task"], spec, assignments)["case"]
    added = {}
    for entry in batch:
        task = entry["task"]
        assignment = job(task, spec, assignments)
        require(
            assignment["case"] == station and entry["handle"] == handle,
            "mixed stations or aliases",
        )
        require(
            task not in added and task not in results, "task already covered: " + task
        )
        waveclock.check_entry(entry, pin, assignment, inputs[station])
        added[task] = dict(entry=entry, receipt=receipt(entry))
    return added


def relative(name, batch):
    return (
        Path("studies")
        / catalog.slug(name)
        / "submissions"
        / (receipt(batch) + ".json")
    )


def collect(name, pin):
    """Recheck every accepted file using the original archives. Never read node state."""
    spec, inputs = waveclock.design(name)
    require(receipt(spec) == pin, "work plan changed")
    folder = catalog.BASE / "studies" / name / "submissions"
    require(not folder.is_symlink(), "unsafe submissions directory")
    results = {}
    if folder.exists():
        require(folder.is_dir(), "expected submissions directory")
        for path in sorted(folder.iterdir()):
            raw = read(path, MAX_ANSWER)
            batch = load(raw)
            require(
                raw == encode(batch) and path == catalog.BASE / relative(name, batch),
                "unexpected batch bytes or filename",
            )
            results.update(check_batch(spec, inputs, results, batch))
    report = dict(manifest=spec, results=results)
    require(len(encode(report)) <= MAX_PACKET, "work report too large")
    remaining = sorted(set(jobs(spec)) - results.keys())
    summary = None if remaining else waveclock.audit(report, spec, inputs)
    return report, remaining, summary


def task_order(pin, handle, candidates):
    """Use the same per-alias order for discovery and execution."""
    return sorted(candidates, key=lambda k: receipt([pin, handle.lower(), k]))


def select(spec, results, handle, station, limit, budget):
    participant(handle)
    require(type(limit) is int and 1 <= limit <= 24, "limit must be 1 to 24")
    assignments = jobs(spec)
    if station is not None:
        require(station in spec["cases"], "unknown station")
    # Stable per-alias order disperses simultaneous picks without a reservation server.
    candidates = [
        k
        for k, (s, _) in assignments.items()
        if k not in results and station in (None, s)
    ]
    require(candidates, "no open work for selection")
    candidates = [
        k for k in candidates if spec["archives"][assignments[k][0]]["bytes"] <= budget
    ]
    require(candidates, "no open archive within budget")
    pin = receipt(spec)
    candidates = task_order(pin, handle, candidates)
    station = assignments[candidates[0]][0]
    return sorted([k for k in candidates if assignments[k][0] == station][:limit])


def station_values(api, spec, station, budget):
    """Read one approved station and verify the measurement grid."""
    src = catalog.dataset(spec["archives"][station])
    match = buoy.SOURCE.fullmatch(src["url"])
    require(src["format"] == buoy.FORMAT and match, "unexpected station format")
    require(
        type(src["bytes"]) is int and src["bytes"] <= budget, "archive exceeds budget"
    )
    raw = api.data(station, expected=src)
    values = waveclock.series(raw, int(match[2]))
    waveclock.validate(values)
    require(receipt(values) == spec["cases"][station], "station measurements changed")
    return raw, values


def run(
    api,
    name,
    pin,
    handle=None,
    station=None,
    limit=1,
    budget=MAX_PACKET,
    batch=None,
    mine=None,
):
    """Read one public report and just the station selected for this batch."""
    fingerprint(pin)
    report = load(api.work(name))
    spec = report["manifest"]
    results = report["results"]
    require(receipt(spec) == pin, "unexpected study revision")
    assignments = jobs(spec)
    if mine is not None:
        fingerprint(mine)
        matches = [row["entry"] for row in results.values() if row["receipt"] == mine]
        require(len(matches) == 1, "missing contributor receipt")
        batch = matches
        handle = batch[0]["handle"]
        participant(handle)
        profile = load(api.profile(handle))
        credit = profile["work"][name]
        require(
            profile["handle"] == handle
            and credit["study"] == pin
            and credit["receipts"].get(batch[0]["task"]) == mine,
            "missing profile credit",
        )
    if batch is None:
        tasks = select(spec, results, handle, station, limit, budget)
        station = assignments[tasks[0]][0]
    else:
        require(
            type(batch) is list and 1 <= len(batch) <= 24, "expected 1 to 24 entries"
        )
        station = job(batch[0]["task"], spec, assignments)["case"]
    raw, values = station_values(api, spec, station, budget)
    if batch is None:
        from worker import wave_answer

        batch = [
            wave_answer(
                spec, dict(job=job(t, spec, assignments), traces=values), handle
            )
            for t in tasks
        ]
    checked = check_batch(
        spec, {station: values}, {} if mine is not None else results, batch
    )
    if mine is not None:
        return batch, dict(
            study=pin,
            handle=handle,
            task=batch[0]["task"],
            receipt=mine,
            status="replayed from archive and present on public profile",
        )
    handle = batch[0]["handle"]
    for row in results.values():
        prior = row["entry"]["handle"]
        require(
            prior.lower() != handle.lower() or prior == handle,
            "alias capitalization differs",
        )
    path = relative(name, batch)
    return batch, dict(
        path=path.as_posix(),
        study=pin,
        handle=handle,
        archive_bytes=len(raw),
        receipts={k: v["receipt"] for k, v in checked.items()},
        status="checked locally, awaiting public review",
    )


def save(batch, details):
    path = Path(details["path"])
    for folder in reversed(path.parents):
        require(not folder.is_symlink(), "unsafe submission path")
        folder.mkdir(exist_ok=True)
    # Also prevent a retry against the same snapshot from creating a second file.
    for prior in path.parent.glob("*.json"):
        rows = load(read(prior, MAX_ANSWER))
        require(
            not set(details["receipts"]).intersection(row["task"] for row in rows),
            "overlaps a local batch: " + prior.name,
        )
    raw = encode(batch)
    require(len(raw) <= MAX_ANSWER, "batch too large")
    with path.open("xb") as f:
        f.write(raw)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group()
    source.add_argument("--repo")
    source.add_argument("--mirror", type=Path)
    cli.add_argument("--ref", default="main")
    cli.add_argument("--pin", help="expected index SHA-256")
    cli.add_argument(
        "--max-bytes",
        type=int,
        default=MAX_PACKET,
        help="limit the station archive only",
    )
    commands = cli.add_subparsers(dest="action", required=True)
    for verb in ("run", "inspect", "verify"):
        p = commands.add_parser(verb)
        p.add_argument("name")
        p.add_argument("study", help="study fingerprint from the approved plan")
        if verb == "verify":
            p.add_argument("receipt")
        elif verb == "inspect":
            p.add_argument("file", type=Path)
        else:
            p.add_argument("handle")
            p.add_argument("--station")
            p.add_argument("--limit", type=int, default=1)
    a = cli.parse_args()
    api = public_client.Exchange(a.ref, a.pin, repo=a.repo, mirror=a.mirror)
    if a.action == "verify":
        _, details = run(api, a.name, a.study, budget=a.max_bytes, mine=a.receipt)
    elif a.action == "inspect":
        raw = read(a.file, MAX_ANSWER)
        batch = load(raw)
        require(raw == encode(batch) and batch is not None, "expected canonical batch")
        _, details = run(api, a.name, a.study, budget=a.max_bytes, batch=batch)
    else:
        batch, details = run(
            api, a.name, a.study, a.handle, a.station, a.limit, a.max_bytes
        )
        save(batch, details)
    return details


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(encode(main()))
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        RecursionError,
        OSError,
        http.client.HTTPException,
    ) as exc:
        sys.exit(str(exc))
