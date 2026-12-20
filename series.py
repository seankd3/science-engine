"""Publish or replay a regular series of observations from approved data."""

import argparse
import http.client
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import buoy
import gaps
import public_client as client
from roundcheck import MAX_PACKET, encode, fields, read, receipt, text
from verify import load, require, sha

PROTOCOL = "science-engine/series-1"
TIME = "%Y-%m-%dT%H:%M:%SZ"
MAX_SLOTS = 100_000
MISSING = ("absent", "missing", "flagged")
MEASUREMENT = (
    "instrument",
    "quantity",
    "unit",
    "places",
    "start",
    "end",
    "step_seconds",
    "timing",
    "calibration",
    "uncertainty",
)


def stamp(value):
    require(
        type(value) is str
        and re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value
        ),
        "expected UTC time YYYY-MM-DDTHH:MM:SSZ",
    )
    return datetime.strptime(value, TIME)


def wave_spec(source):
    match = buoy.SOURCE.fullmatch(source["url"])
    require(match, "expected NDBC station-year")
    station, year = match[1], int(match[2])
    return dict(
        instrument=f"NDBC station {station}",
        quantity="significant-wave-height",
        unit="m",
        places=2,
        start=f"{year}-01-01T00:40:00Z",
        end=f"{year + 1}-01-01T00:40:00Z",
        step_seconds=3600,
        timing="Hourly analysis grid at minute 40 UTC. Other archive rows excluded.",
        calibration="Unknown for this deployment.",
        uncertainty="Unknown. Two decimal places describe reporting precision.",
    )


def grid(spec, source):
    fields(spec, {"protocol", "source", *MEASUREMENT})
    require(
        spec["protocol"] == PROTOCOL and spec["source"] == receipt(source),
        "source description or protocol differs",
    )
    if source["format"] == buoy.FORMAT:
        require(
            all(spec[k] == v for k, v in wave_spec(source).items()),
            "wrong NDBC measurement definition",
        )
    else:
        require(source["format"] == "csv", "unsupported series input")
    for field in (
        "instrument",
        "quantity",
        "unit",
        "calibration",
        "uncertainty",
        "timing",
    ):
        text(spec[field])
    require(re.fullmatch(client.SLUG, spec["quantity"]), "use a short quantity ID")
    places, step = spec["places"], spec["step_seconds"]
    require(type(places) is int and 0 <= places <= 9, "expected 0 to 9 decimal places")
    require(type(step) is int and 1 <= step <= 31_536_000, "invalid sampling interval")
    start = stamp(spec["start"])
    count, remainder = divmod(stamp(spec["end"]) - start, timedelta(seconds=step))
    require(0 < count <= MAX_SLOTS and not remainder, "use 1 to 100000 complete slots")
    return start, step, count


def ticks(value, places):
    require(
        re.fullmatch(r"-?[0-9]{1,12}(?:\.[0-9]{1,9})?", value),
        "expected a plain decimal reading",
    )
    whole, _, fraction = value.partition(".")
    require(len(fraction) <= places, "reading exceeds declared decimal places")
    return int(whole + fraction.ljust(places, "0"))


def csv_rows(raw, places):
    # A deliberately narrow CSV dialect. No comments, extra columns or executable cells.
    require(raw.count(b"\n") <= MAX_SLOTS + 1, "too many sensor rows")
    lines = raw.decode("ascii").replace("\r\n", "\n").removesuffix("\n").split("\n")
    require(
        1 < len(lines) <= MAX_SLOTS + 1 and lines[0] == "utc,value,status",
        "expected utc,value,status and 1 to 100000 rows",
    )
    for line in lines[1:]:
        require(len(line) <= 64, "invalid sensor row length")
        at, value, status = line.split(",")
        require(status in ("ok", "missing", "flagged"), "unknown reading status")
        if status == "missing":
            require(not value, "missing readings must be empty")
        else:
            number = ticks(value, places)
        yield stamp(at), number if status == "ok" else status


def extract(spec, source, raw):
    """Return a dense grid. Never substitute a measurement for a gap."""
    start, step, count = grid(spec, source)
    require(
        type(source["bytes"]) is int
        and len(raw) == source["bytes"] <= MAX_PACKET
        and sha(raw) == source["sha256"],
        "measurement file changed",
    )
    slots = ["absent"] * count
    wave = source["format"] == buoy.FORMAT
    rows = buoy.observations(raw, start.year) if wave else csv_rows(raw, spec["places"])
    previous = None
    outside = 0
    for at, value in rows:
        require(previous is None or at > previous, "duplicate or unordered timestamp")
        previous = at
        slot, extra = divmod(at - start, timedelta(seconds=step))
        if extra or not 0 <= slot < count:
            require(wave, "reading outside the declared grid")
            outside += 1
            continue
        slots[slot] = "missing" if value is None else value
    gaps = {reason: slots.count(reason) for reason in MISSING}
    coverage = dict(
        slots=count, usable=count - sum(gaps.values()), **gaps, off_grid=outside
    )
    return dict(
        definition=spec, coverage=coverage, samples_sha256=receipt(slots)
    ), slots


def peaks(slots, block, stride, tolerance=0):
    """Paired maxima, using the same complete blocks for every phase."""
    require(
        type(block) is int
        and type(stride) is int
        and 2 <= stride < block <= len(slots)
        and stride <= 256
        and block % stride == 0,
        "use a block that is a multiple of the stride, with stride 2 to 256",
    )
    require(
        type(tolerance) is int and tolerance >= 0,
        "expected a nonnegative tolerance in integer ticks",
    )
    periods, tail = divmod(len(slots), block)
    offsets = [
        dict(offset=i, lower=0, beyond_tolerance=0, loss_ticks=0, max_loss_ticks=None)
        for i in range(stride)
    ]
    complete = 0
    for i in range(periods):
        segment = slots[i * block : (i + 1) * block]
        if any(type(x) is not int for x in segment):
            continue
        complete += 1
        peak = max(segment)
        for row in offsets:
            loss = peak - max(segment[row["offset"] :: stride])
            row["lower"] += int(loss > 0)
            row["beyond_tolerance"] += int(loss > tolerance)
            row["loss_ticks"] += loss
            row["max_loss_ticks"] = max(row["max_loss_ticks"] or 0, loss)
    return dict(
        block=block,
        stride=stride,
        complete=complete,
        excluded=periods - complete,
        tail_slots=tail,
        tolerance_ticks=tolerance,
        offsets=offsets if complete else [],
    )


def peak_bounds(slots, block, offsets, tolerance=0):
    """Bound hit counts over all integer completions of a fixed sampling grid."""
    require(
        type(block) is int
        and 2 <= block <= len(slots) <= MAX_SLOTS
        and len(slots) % block == 0,
        "expected whole blocks",
    )
    require(
        type(offsets) is list
        and 0 < len(offsets) < block
        and all(type(i) is int and 0 <= i < block for i in offsets)
        and sorted(set(offsets)) == offsets,
        "expected sorted distinct offsets within a block",
    )
    require(
        type(tolerance) is int and tolerance >= 0,
        "expected nonnegative integer tolerance",
    )
    require(all(type(x) is int or x in MISSING for x in slots), "invalid sample")
    other = sorted(set(range(block)) - set(offsets))
    rows = []
    counts = {k: dict(hit=0, miss=0, unresolved=0) for k in ("complete", "incomplete")}
    for i in range(0, len(slots), block):
        values = slots[i : i + block]

        def group(indices):
            known = [values[j] for j in indices if type(values[j]) is int]
            gaps = [j for j in indices if type(values[j]) is not int]
            return max(known, default=None), gaps

        sampled, inside = group(offsets)
        outside, beyond = group(other)
        # A missing scheduled value can only increase the sampled peak.
        # A missing other value can only increase its competitor.
        if not beyond and sampled is not None and sampled + tolerance >= outside:
            outcome = "hit"
        elif not inside and outside is not None and sampled + tolerance < outside:
            outcome = "miss"
        else:
            outcome = "unresolved"
        counts["incomplete" if inside or beyond else "complete"][outcome] += 1
        row = dict(
            sampled=sampled,
            other=outside,
            sampled_gaps=inside,
            other_gaps=beyond,
            outcome=outcome,
        )
        if outcome == "unresolved" and len(inside) + len(beyond) == 1:
            row["hit_if"] = (
                dict(at_least=outside - tolerance)
                if inside
                else dict(at_most=sampled + tolerance)
            )
        rows.append(row)
    return dict(
        block=block,
        offsets=offsets,
        tolerance_ticks=tolerance,
        counts=counts,
        lower_hits=sum(c["hit"] for c in counts.values()),
        upper_hits=len(rows) - sum(c["miss"] for c in counts.values()),
        rows=rows,
    )


def replay(api, name, expected=None, maximum=MAX_PACKET):
    require(re.fullmatch(client.SLUG, name), "invalid dataset ID")
    item = load(api.datasets())[name]
    source = item["source"]
    published = item.get("series")
    require(published is not None, "no published series")
    require(
        expected is None or receipt(published) == expected, "series fingerprint differs"
    )
    spec = published["definition"]
    grid(spec, source)
    require(
        type(source["bytes"]) is int and 0 < source["bytes"] <= maximum <= MAX_PACKET,
        "outside input budget",
    )
    actual, slots = extract(spec, source, api.data(name, expected=source))
    require(encode(actual) == encode(published), "series differs from archive")
    return actual, slots


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cmds = cli.add_subparsers(dest="action", required=True)
    p = cmds.add_parser("prepare")
    p.add_argument("name")
    p.add_argument("--root", type=Path)
    p.add_argument("--file", type=Path)
    for key in MEASUREMENT:
        p.add_argument(
            "--" + key.replace("_", "-"),
            type=int if key in ("places", "step_seconds") else str,
        )
    p = cmds.add_parser("read")
    p.add_argument("name")
    p.add_argument("--mirror", type=Path)
    p.add_argument("--repo")
    p.add_argument("--ref", default="main")
    p.add_argument("--pin")
    p.add_argument("--expect", help="series fingerprint from discovery")
    p.add_argument("--max-bytes", type=int, default=MAX_PACKET)
    p.add_argument("--samples", action="store_true")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--gaps",
        action="store_true",
        help="audit missing runs and compare matched daily peaks",
    )
    mode.add_argument("--bound-peaks", type=int, metavar="BLOCK")
    p.add_argument(
        "--offsets", type=int, nargs="+", help="scheduled positions, starting at zero"
    )
    mode.add_argument("--peaks", nargs=2, type=int, metavar=("BLOCK", "STRIDE"))
    p.add_argument(
        "--tolerance-ticks", type=int, help="allow this much loss when counting misses"
    )
    args = cli.parse_args()
    if args.action == "prepare":
        import catalog

        catalog.use_root(args.root)
        source = catalog.lookup(catalog.index()["datasets"], args.name)
        details = {
            k: getattr(args, k) for k in MEASUREMENT if getattr(args, k) is not None
        }
        if source["format"] == buoy.FORMAT:
            require(not details, "NDBC wave definition is fixed")
            details = wave_spec(source)
        spec = dict(protocol=PROTOCOL, source=receipt(source), **details)
        raw = (
            read(args.file, MAX_PACKET)
            if args.file
            else catalog.source_bytes(args.name, source)
        )
        extract(spec, source, raw)
        return spec
    require(
        args.tolerance_ticks is None or args.peaks or args.bound_peaks is not None,
        "choose a peak analysis for --tolerance-ticks",
    )
    require(
        (args.bound_peaks is None) == (args.offsets is None),
        "use --bound-peaks with --offsets",
    )
    api = client.Exchange(args.ref, args.pin, repo=args.repo, mirror=args.mirror)
    info, slots = replay(api, args.name, args.expect, args.max_bytes)
    out = dict(dataset=args.name, index=sha(api.raw), series=receipt(info), **info)
    if args.gaps:
        out["audit"] = gaps.audit(info, slots)
    if args.samples:
        out["samples"] = slots
    if args.bound_peaks is not None:
        out["bounds"] = peak_bounds(
            slots, args.bound_peaks, args.offsets, args.tolerance_ticks or 0
        )
    if args.peaks:
        out["peaks"] = peaks(slots, *args.peaks, tolerance=args.tolerance_ticks or 0)
    return out


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(encode(main()))
    except (
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
        OverflowError,
        RecursionError,
        OSError,
        http.client.HTTPException,
    ) as exc:
        sys.exit(str(exc))
