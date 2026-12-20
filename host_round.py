"""Create a local round, accept data-only answers, lock its roster, then reveal."""

import argparse
import csv
import io
import os
import re
import secrets
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import roundcheck
from roundcheck import (
    MAX_ANSWER,
    MAX_ENTRIES,
    MAX_PACKET,
    TERMS,
    alias,
    encode,
    read,
    receipt,
    utc,
)
from verify import load, require, sha, sky_position


def checker(meta):
    # Only trusted, locally installed code. Never load modules named by a dataset.
    if isinstance(meta, dict) and meta.get("mission") == "waves":
        import wavecheck

        return wavecheck
    return roundcheck


def standard_utc(value):
    # Python 3.10 accepts either 3 or 6 fractional digits. Preserve the instant.
    match = re.fullmatch(r"(.{19}\.)([0-9]{1,6})Z", value)
    if match:
        prefix, digits = match.groups()
        return prefix + digits.ljust(3 if len(digits) <= 3 else 6, "0") + "Z"
    return value


def tracklets(rows):
    grouped = {}
    for case, station, when, ra, dec in rows:
        alias(case)
        alias(station)
        coord = [float(ra), float(dec)]
        sky_position(coord)
        site, observations = grouped.setdefault(case, (station, {}))
        when = standard_utc(when)
        stamp = utc(when)
        require(
            station == site and stamp not in observations,
            "mixed stations or duplicate timestamp",
        )
        observations[stamp] = [when, *coord]
    cases, truth = {}, {}
    for case, (station, observations) in sorted(grouped.items()):
        dates = sorted({x.date() for x in observations})
        if len(dates) < 3:
            continue
        stamps = sorted(observations)
        history = [observations[t] for t in stamps if t.date() < dates[-1]]
        target = observations[stamps[len(history)]]
        cases[case] = dict(station=station, history=history, target_utc=target[0])
        truth[case] = target[1:]
    return cases, truth


def ingest(meta, raw, *, practice_salt=None):
    checker(meta).project(meta)
    kind = meta["mission"]
    if kind == "waves":
        from buoy import windows

        cases, truth, _ = windows(meta["source"], raw)
        return package(meta, kind, cases, truth, practice_salt)
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    if kind == "astronomy":
        require(
            next(rows, None) == ["case", "station", "utc", "ra_deg", "dec_deg"],
            "wrong astrometry header",
        )
        cases, truth = tracklets(rows)
    else:
        cases, truth = paired_rows(kind, rows)
    return package(meta, kind, cases, truth, practice_salt)


def paired_rows(kind, rows):
    signal = kind == "seismic"
    header = (
        ["case", "bin", "A", "B", "C"]
        if signal
        else ["case", "choice", "km", "years", "shared_id"]
    )
    require(next(rows, None) == header, "expected CSV header " + ",".join(header))
    cases, truth = {}, {}
    for row in rows:
        require(len(row) == 5, "expected five fields per row")
        case, index, *values = row
        alias(case)
        if signal:
            ab = cases.setdefault(case, [[], []])
            c = truth.setdefault(case, {"third": []})["third"]
            require(
                len(c) < 360 and index == str(len(c)), "missing or out-of-order sample"
            )
            for dest, v in zip([*ab, c], values):
                dest.append(float(v))
        else:
            alias(index)
            choices = cases.setdefault(case, {})
            truth.setdefault(case, None)
            require(
                index not in choices and values[2] in ("0", "1"),
                "duplicate choice or invalid label",
            )
            choices[index] = [float(values[0]), int(values[1])]
            if values[2] == "1":
                require(truth[case] is None, "ambiguous shared ID")
                truth[case] = index
    return cases, truth


def package(meta, kind, cases, truth, practice_salt):
    reveal = dict(salt=practice_salt or secrets.token_hex(32), truth=truth)
    checks = checker(meta)
    packet = dict(
        protocol=checks.PROTOCOL,
        version=1,
        project=meta,
        name=kind.title() + " · " + meta["title"],
        task=checks.RULES[kind],
        terms=TERMS,
        cases=cases,
        checker=checks.checker_id(),
        commitment=sha(encode(reveal)),
    )
    checks.validate(packet)
    checks.check_key(packet, reveal)
    require(
        max(len(encode(x)) for x in (packet, reveal)) <= MAX_PACKET,
        "split the cases into smaller rounds",
    )
    return packet, reveal


def start(folder, meta, raw):
    packet, reveal = ingest(meta, raw)
    folder.mkdir(mode=0o700)
    # Host database never goes to players. Derive every export from committed state.
    with closing(sqlite3.connect(folder / "private.db")) as db, db:
        db.execute(
            "CREATE TABLE state (challenge BLOB, reveal BLOB, stage TEXT, frozen TEXT)"
        )
        db.execute(
            "CREATE TABLE entries (handle TEXT PRIMARY KEY COLLATE NOCASE, token TEXT UNIQUE, answer BLOB)"
        )
        db.execute(
            "INSERT INTO state VALUES (?,?, 'open',NULL)",
            (encode(packet), encode(reveal)),
        )
    return operate(folder, "export")


def export(folder, name, raw):
    dest = folder / name
    if dest.exists():
        require(read(dest, len(raw)) == raw, f"{name} changed, refusing to replace")
        return
    temp = folder.parent / (name + "." + secrets.token_hex(12))
    try:
        with temp.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(temp, dest)
        except FileExistsError:
            require(read(dest, len(raw)) == raw, "conflicting export")
    finally:
        temp.unlink(missing_ok=True)


def operate(folder, action, answer=None):
    uri = (folder / "private.db").resolve().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        raw, secret, stage, frozen = db.execute("SELECT * FROM state").fetchone()
        packet = load(raw)
        checks = checker(packet["project"])
        checks.validate(packet)
        cid = sha(raw)
        public = folder / "public"
        public.mkdir(exist_ok=True)
        require(not public.is_symlink(), "expected public directory")
        export(public, "challenge.json", raw)
        if action == "accept":
            require(stage == "open", "submissions closed")
            checks.check_answer(packet, cid, answer)
            require(
                db.execute("SELECT count(*) FROM entries").fetchone()[0] < MAX_ENTRIES,
                "round full",
            )
            token = receipt(answer)
            db.execute(
                "INSERT INTO entries VALUES (?,?,?)",
                (answer["handle"], token, encode(answer)),
            )
            return {"receipt": token}
        if action == "lock":
            require(stage == "open", "already closed")
            stage = "locked"
        elif action == "reveal":
            require(stage == "locked", "lock roster before reveal")
            stage = "revealed"
        else:
            require(action == "export", "unknown action")
        output = {"stage": stage, "challenge": cid}
        files = {}
        if stage != "open":
            entries = {
                t: load(a) for t, a in db.execute("SELECT token,answer FROM entries")
            }
            require(entries, "no entries")
            for token, entry in entries.items():
                checks.check_answer(packet, cid, entry)
                require(receipt(entry) == token, "stored answer changed")
            roster = encode(dict(challenge=cid, receipts=sorted(entries)))
            output["roster"] = sha(roster)
            if action == "lock":
                frozen = output["roster"]
            require(frozen == output["roster"], "locked roster changed")
            files["roster.json"] = roster
            if stage == "revealed":
                proof = encode(
                    dict(roster=sha(roster), reveal=load(secret), entries=entries)
                )
                checks.audit(raw, roster, proof, cid, sha(roster))
                files["release.json"] = proof
        db.execute("UPDATE state SET stage=?, frozen=?", (stage, frozen))
    # Never reveal a key until the closed state is durable. Export is recoverable.
    for name, body in files.items():
        export(public, name, body)
    return output


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    for action in ("start", "accept", "lock", "reveal", "export"):
        cmd = sub.add_parser(action)
        cmd.add_argument("folder", type=Path)
        if action == "start":
            cmd.add_argument("metadata", type=Path)
            cmd.add_argument("input", type=Path)
        if action == "accept":
            cmd.add_argument("answer", type=Path)
    args = p.parse_args()
    if args.action == "start":
        result = start(
            args.folder,
            load(read(args.metadata, MAX_ANSWER)),
            read(args.input, MAX_PACKET),
        )
    else:
        entry = load(read(args.answer, MAX_ANSWER)) if args.action == "accept" else None
        result = operate(args.folder, args.action, entry)
    sys.stdout.buffer.write(encode(result))


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        OSError,
        csv.Error,
        sqlite3.Error,
        RecursionError,
        OverflowError,
    ) as exc:
        sys.exit(f"Round error: {exc}")
