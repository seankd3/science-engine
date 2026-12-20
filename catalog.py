"""Data sources and processing tasks can be contributed independently. No network on discovery."""

import argparse
import http.client
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import evidence
from host_round import ingest, start
from roundcheck import (
    MAX_ANSWER,
    MAX_PACKET,
    check_answer,
    encode,
    fields,
    fingerprint,
    project,
    read,
    receipt,
    text,
)
from solve import solve
from verify import evaluate, load, require, sha

BASE = Path(__file__).resolve().parent
FORMATS = {
    "astronomy": "astrometry-csv-v1",
    "marine": "pairs-csv-v1",
    "seismic": "stations-csv-v1",
}
ATTRS = ("title", "url", "format", "units", "rights", "attribution", "notes")


def slug(value):
    require(
        type(value) is str and re.fullmatch("[a-z0-9][a-z0-9-]{1,63}", value),
        "invalid ID",
    )
    return value


def dataset(record):
    fields(record, {*ATTRS, "sha256", "bytes"})
    for key in ATTRS:
        text(record[key])
    link = urlsplit(record["url"])
    require(
        link.scheme == "https"
        and link.hostname
        and link.netloc == link.hostname
        and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", link.hostname)
        and not link.query
        and not link.fragment
        and not any(c in record["url"] for c in (" ", "\\", "?", "#"))
        and record["url"].isascii(),
        "expected a public HTTPS link without credentials, query, fragment or port",
    )
    if record["sha256"] is None:
        require(record["bytes"] is None, "missing file checksum")
    else:
        fingerprint(record["sha256"])
        require(
            type(record["bytes"]) is int and 0 < record["bytes"] <= MAX_PACKET,
            "file must be 1 byte to 8 MiB",
        )
    return record


def records(directory):
    for p in sorted((BASE / directory).glob("*.json")):
        yield slug(p.stem), load(read(p, MAX_ANSWER))


def index():
    sources = {k: dataset(v) for k, v in records("datasets")}
    tasks = {}
    for name, item in records("challenges"):
        fields(item, {"dataset", "project"})
        src = slug(item["dataset"])
        require(src in sources, "unknown dataset")
        meta = item["project"]
        info = sources[src]
        meta.update(
            source=info["url"],
            units=info["units"],
            rights=info["rights"] + " " + info["attribution"],
        )
        project(meta)
        require(
            FORMATS[meta["mission"]] == sources[src]["format"]
            and sources[src]["sha256"],
            "wrong format or missing pin",
        )
        tasks[name] = dict(kind="benchmark", **item)
    for name, item in records("questions"):
        fields(item, {"dataset", "project"})
        src = slug(item["dataset"])
        require(
            src in sources and name not in tasks, "missing dataset or duplicate task"
        )
        item["project"]["source"] = sources[src]["url"]
        evidence.validate(name, item["project"])
        tasks[name] = dict(kind="evidence", **item)
    return dict(datasets=sources, challenges=tasks)


def lookup(group, name):
    require(slug(name) in group, "unknown ID")
    return group[name]


def verify_file(info, raw):
    require(
        len(raw) == info["bytes"] and sha(raw) == info["sha256"],
        "dataset bytes or SHA-256 differ",
    )
    return raw


def cache(info):
    fingerprint(info["sha256"])
    return BASE / "state" / "datasets" / info["sha256"]


def save(info, raw):
    dest = cache(info)
    verify_file(info, raw)
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not dest.exists():
        with dest.open("xb") as f:
            f.write(raw)
    verify_file(info, read(dest, MAX_PACKET))
    return dict(verified=info["sha256"], bytes=len(raw))


def fetch(info):
    link = urlsplit(dataset(info)["url"])
    require(
        link.hostname == "raw.githubusercontent.com"
        and re.fullmatch(r"/[\w.-]+/[\w.-]+/[0-9a-f]{40}/[\w./-]+", link.path),
        "fetch supports pinned raw GitHub files only. Use attach for other sources",
    )
    dest = cache(info)
    if dest.exists():
        return save(info, read(dest, MAX_PACKET))
    conn = http.client.HTTPSConnection(link.hostname, timeout=15)
    try:
        conn.request("GET", link.path)
        response = conn.getresponse()
        require(response.status == 200, "source unavailable or redirected")
        return save(info, response.read(info["bytes"] + 1))
    finally:
        conn.close()


def material(name):
    data = index()
    task = lookup(data["challenges"], name)
    require(task["kind"] == "benchmark", "this challenge needs evidence review")
    ident = task["dataset"]
    info = data["datasets"][ident]
    bundled = BASE / "data" / (ident + ".csv")
    file = bundled if bundled.exists() else cache(info)
    require(file.exists(), "attach or fetch the pinned dataset first")
    return task["project"], verify_file(info, read(file, MAX_PACKET))


def practice(name):
    meta, raw = material(name)
    packet, key = ingest(
        meta, raw, practice_salt=receipt(["public-practice-v1", name, meta, sha(raw)])
    )
    return packet, key


def grade(packet, key, entry):
    raw = encode(packet)
    check_answer(packet, sha(raw), entry)
    return dict(
        handle=entry["handle"],
        receipt=receipt(entry),
        **evaluate(packet["project"]["mission"], raw, key["truth"], entry),
    )


def board(name):
    packet, key = practice(name)
    rows = []
    for strategy in ("strict", "tolerant"):
        method, picks = solve(packet, strategy)
        rows.append(
            grade(
                packet,
                key,
                dict(
                    challenge=receipt(packet),
                    handle=strategy,
                    method=method,
                    picks=picks,
                ),
            )
        )
    used = {row["handle"] for row in rows}
    folder = BASE / "entries" / name
    require(not folder.is_symlink(), "invalid entries directory")
    for path in sorted(folder.glob("*.json")):
        entry = load(read(path, MAX_ANSWER))
        row = grade(packet, key, entry)
        handle = row["handle"]
        require(
            handle.lower() == path.stem and handle.lower() not in used,
            "wrong filename or duplicate handle",
        )
        used.add(handle.lower())
        rows.append(row)
    rows.sort(key=lambda row: (-row["points"], row["handle"].lower()))
    for i, row in enumerate(rows):
        row["rank"] = (
            rows[i - 1]["rank"]
            if i and rows[i - 1]["points"] == row["points"]
            else i + 1
        )
    return dict(challenge=name, cases=len(packet["cases"]), scores=rows)


def open_task(name, root):
    task = lookup(index()["challenges"], name)
    root.mkdir(exist_ok=True, parents=True, mode=0o700)
    if task["kind"] == "evidence":
        evidence.setup(root)
        return evidence.register(root, name, task["project"])
    return start(root / name, *material(name))


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cmd = cli.add_subparsers(dest="action", required=True)
    cmd.add_parser("list")
    add = cmd.add_parser(
        "link", help="prepare a dataset description, without downloading anything"
    )
    for field in ATTRS:
        add.add_argument("--" + field, required=True)
    add.add_argument(
        "--file", type=Path, help="pin a local copy, without publishing it"
    )
    for act in ("attach", "fetch", "packet", "board", "grade", "open"):
        p = cmd.add_parser(act)
        p.add_argument("id")
        if act in ("grade", "attach"):
            p.add_argument("file", type=Path)
    args = cli.parse_args()
    if args.action == "list":
        return index()
    if args.action == "link":
        raw = read(args.file, MAX_PACKET) if args.file else None
        return dataset(
            dict(
                **{k: getattr(args, k) for k in ATTRS},
                sha256=sha(raw) if raw is not None else None,
                bytes=len(raw) if raw is not None else None,
            )
        )
    if args.action in ("fetch", "attach"):
        info = lookup(index()["datasets"], args.id)
        return (
            fetch(info)
            if args.action == "fetch"
            else save(info, read(args.file, MAX_PACKET))
        )
    if args.action == "open":
        return open_task(args.id, BASE / "state" / "exchange")
    if args.action == "board":
        return board(args.id)
    packet, key = practice(args.id)
    if args.action == "packet":
        return packet
    if args.action == "grade":
        return grade(packet, key, load(read(args.file, MAX_ANSWER)))


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(encode(main()))
    except (ValueError, OSError, KeyError, RecursionError) as exc:
        sys.exit(str(exc))
