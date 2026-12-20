"""Leased work on released observations. Only the operator can create studies."""

import argparse
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

import offsets
import waveclock
from roundcheck import encode, fields, fingerprint, receipt, text
from verify import load, require

ROOT = Path(__file__).resolve().parent / "state" / "exchange"
LEASE_SECONDS = 300


class Conflict(ValueError):
    pass


@contextmanager
def connect(root, write=False):
    db = sqlite3.connect(root / "agents.db")
    db.row_factory = sqlite3.Row
    try:
        with db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def setup(root):
    with connect(root) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS studies(
            name TEXT PRIMARY KEY, pin TEXT UNIQUE NOT NULL, manifest BLOB NOT NULL, design TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS inputs(
            digest TEXT PRIMARY KEY, traces BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS work(
            study TEXT NOT NULL, task TEXT NOT NULL, digest TEXT NOT NULL, threshold INTEGER NOT NULL,
            handle TEXT, lease TEXT, expires INTEGER, entry BLOB, receipt TEXT UNIQUE,
            PRIMARY KEY(study, task));
        CREATE INDEX IF NOT EXISTS work_owner ON work(study,handle,expires);
        """)


def engine(spec):
    protocol = spec["protocol"]
    require(protocol in (offsets.PROTOCOL, waveclock.PROTOCOL), "study unavailable")
    return waveclock if protocol == waveclock.PROTOCOL else offsets


def start(root, name, source):
    for key in (name, source):
        require(re.fullmatch("[a-z0-9-]{2,64}", key), "invalid name")
    public = root / source / "public"
    require(
        not public.parent.is_symlink()
        and not public.is_symlink()
        and (public / "release.json").is_file(),
        "source must be released",
    )
    spec, traces = offsets.design(name, source, public)
    return register(root, spec, traces)


def register(root, spec, traces):
    name = spec["id"]
    pin = receipt(spec)
    design_id = receipt(
        [spec["protocol"], sorted(spec["cases"].values()), spec.get("thresholds")]
    )
    with connect(root, True) as db:
        require(
            not db.execute(
                "SELECT 1 FROM studies WHERE name=? OR design=?", (name, design_id)
            ).fetchone(),
            "study name or experiment already registered",
        )
        db.execute(
            "INSERT INTO studies VALUES (?,?,?,?)", (name, pin, encode(spec), design_id)
        )
        for case, series in traces.items():
            db.execute(
                "INSERT OR IGNORE INTO inputs VALUES (?,?)",
                (spec["cases"][case], encode(series)),
            )
        db.executemany(
            "INSERT INTO work(study,task,digest,threshold) VALUES (?,?,?,?)",
            [
                (name, task, spec["cases"][case], level)
                for task, (case, level) in engine(spec).tasks(spec).items()
            ],
        )
    return describe(root, name)


def lookup(db, name):
    row = db.execute("SELECT * FROM studies WHERE name=?", (name,)).fetchone()
    require(row is not None, "unknown study")
    spec = load(row["manifest"])
    require(
        receipt(spec) == row["pin"],
        "study unavailable",
    )
    engine(spec)
    return row["pin"], spec


def describe(root, name):
    with connect(root) as db:
        pin, spec = lookup(db, name)
        total, done, active = db.execute(
            """SELECT COUNT(*),COUNT(receipt),
            COUNT(CASE WHEN receipt IS NULL AND expires>? THEN 1 END) FROM work WHERE study=?""",
            (int(time.time()), name),
        ).fetchone()
    require(total == len(engine(spec).tasks(spec)), "study coverage changed")
    path = "/v1/studies/" + name
    return dict(
        id=name,
        study=pin,
        manifest=spec,
        tasks=total,
        checked=done,
        leased=active,
        available=total - active - done,
        stage="complete" if done == total else "open",
        claims=path + "/claims",
        results=path + "/results",
        report=path + "/report",
        summary=path + "/summary",
        leaderboard=path + "/leaderboard",
        lease_seconds=LEASE_SECONDS,
    )


def catalog(root):
    with connect(root) as db:
        names = [r[0] for r in db.execute("SELECT name FROM studies ORDER BY name")]
    return [describe(root, name) for name in names]


def claim(root, name, handle, body):
    fields(body, {"study"})
    with connect(root, True) as db:
        pin, spec = lookup(db, name)
        require(body["study"] == pin, "wrong study")
        now = int(time.time())
        row = db.execute(
            """SELECT * FROM work WHERE study=? AND handle=?
            AND receipt IS NULL AND expires>?""",
            (name, handle, now),
        ).fetchone()
        if row is None:
            row = db.execute(
                """SELECT * FROM work WHERE study=? AND receipt IS NULL
                AND (expires IS NULL OR expires<=?) ORDER BY rowid LIMIT 1""",
                (name, now),
            ).fetchone()
            if row is None:
                first = db.execute(
                    "SELECT min(expires) FROM work WHERE study=? AND receipt IS NULL",
                    (name,),
                ).fetchone()[0]
                return dict(stage="busy" if first else "complete", retry_at=first)
            db.execute(
                "UPDATE work SET handle=?, lease=?, expires=? WHERE study=? AND task=?",
                (handle, secrets.token_hex(32), now + LEASE_SECONDS, name, row["task"]),
            )
            row = db.execute(
                "SELECT * FROM work WHERE study=? AND task=?", (name, row["task"])
            ).fetchone()
        job = assignment(row, spec)
        traces = recordings(db, job)
        return dict(
            stage="assigned",
            study=pin,
            lease=row["lease"],
            expires=row["expires"],
            job=job,
            traces=traces,
        )


def assignment(row, spec):
    case, level = engine(spec).tasks(spec)[row["task"]]
    require(
        level == row["threshold"] and spec["cases"][case] == row["digest"],
        "task changed",
    )
    # The stored integer is a threshold for offsets and a UTC start hour for waves.
    key = "start_hour_utc" if engine(spec) is waveclock else "threshold"
    return dict(task=row["task"], case=case, input_sha256=row["digest"], **{key: level})


def recordings(db, job):
    row = db.execute(
        "SELECT traces FROM inputs WHERE digest=?", (job["input_sha256"],)
    ).fetchone()
    require(row is not None, "missing recordings")
    series = load(row[0])
    require(receipt(series) == job["input_sha256"], "changed recordings")
    return series


def submit(root, name, handle, body):
    fields(body, {"lease", "entry"})
    fingerprint(body["lease"])
    entry = body["entry"]
    require(
        type(entry) is dict
        and entry.get("handle") == handle
        and type(entry.get("task")) is str,
        "wrong agent or task",
    )
    text(entry["task"], 1, 40)
    token = receipt(entry)
    # Never run the science check under a database write lock.
    with connect(root) as db:
        pin, spec = lookup(db, name)
        row = db.execute(
            "SELECT * FROM work WHERE study=? AND task=?", (name, entry["task"])
        ).fetchone()
        if not row or row["handle"] != handle or row["lease"] != body["lease"]:
            raise Conflict("no matching lease")
        job = assignment(row, spec)
        result = dict(study=pin, task=job["task"], receipt=token)
        if row["receipt"]:
            if row["receipt"] == token:
                return result
            raise Conflict("task already completed")
        traces = recordings(db, job)
    engine(spec).check_entry(entry, pin, job, traces)
    args = (name, job["task"], handle, body["lease"])
    with connect(root, True) as db:
        changed = db.execute(
            """UPDATE work SET entry=?,receipt=? WHERE study=? AND task=?
            AND handle=? AND lease=? AND receipt IS NULL AND expires>?""",
            (encode(entry), token, *args, int(time.time())),
        ).rowcount
        if (
            not changed
            and not db.execute(
                """SELECT 1 FROM work WHERE study=? AND task=?
                AND handle=? AND lease=? AND receipt=?""",
                (*args, token),
            ).fetchone()
        ):
            raise Conflict("lease expired or already submitted")
    return result


def report(root, name):
    with connect(root) as db:
        pin, spec = lookup(db, name)
        results = {}
        for row in db.execute(
            "SELECT * FROM work WHERE study=? ORDER BY task", (name,)
        ):
            if not row["receipt"]:
                raise Conflict("incomplete study")
            entry = load(row["entry"])
            require(
                receipt(entry) == row["receipt"]
                and entry["study"] == pin
                and entry["task"] == row["task"]
                and entry["handle"] == row["handle"],
                "changed result",
            )
            results[row["task"]] = dict(receipt=row["receipt"], entry=entry)
        fields(results, set(engine(spec).tasks(spec)))
    return dict(manifest=spec, results=results)


def contributions(root):
    with connect(root) as db:
        return [
            dict(r)
            for r in db.execute("""SELECT study, handle, COUNT(*) AS checked
                 FROM work WHERE receipt IS NOT NULL GROUP BY study, handle
                 ORDER BY study, checked DESC, handle COLLATE NOCASE""")
        ]


def history(root, handle):
    with connect(root) as db:
        return [
            dict(r)
            for r in db.execute(
                """SELECT study,task,receipt FROM work
            WHERE handle=? AND receipt IS NOT NULL ORDER BY study,task""",
                (handle,),
            )
        ]


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("name")
    cli.add_argument("released_problem", nargs="?")
    cli.add_argument(
        "--wave-clock",
        action="store_true",
        help="Use a bundled wave-clock plan instead of a released round",
    )
    cli.add_argument("--root", type=Path, help="wave study data repository")
    args = cli.parse_args()
    if args.root:
        import catalog

        catalog.use_root(args.root)
    if bool(args.released_problem) == args.wave_clock:
        cli.error("supply a released problem or --wave-clock")
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    setup(ROOT)
    if args.wave_clock:
        result = register(ROOT, *waveclock.design(args.name))
    else:
        result = start(ROOT, args.name, args.released_problem)
    print(encode(result).decode(), end="")
