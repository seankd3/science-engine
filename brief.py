"""Translate a first question into regular project records. Never follow a link."""

import csv
import io
import json

import catalog
import public_client
import research
from roundcheck import MAX_ANSWER, MAX_PACKET, fields, read, receipt
from verify import load, require, sha

PROJECT = {"question", "already_known", "acceptance", "limits", "credit", "appeal"}


def share(path, source):
    require(
        source["format"]
        in {"csv", *(f for f in catalog.FORMATS.values() if "-csv-" in f)},
        "expected CSV format",
    )
    raw = read(path, MAX_PACKET)
    if source["sha256"] is not None:
        catalog.verify_file(source, raw)
    try:
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        header = next(rows, [])
        require(
            header
            and all(h.strip() for h in header)
            and len(set(header)) == len(header),
            "expected unique CSV columns",
        )
        count = 0
        for row in rows:
            require(len(row) == len(header), "wrong number of CSV columns")
            count += 1
        require(count and b"\0" not in raw, "expected CSV data")
    except csv.Error as exc:
        raise ValueError("invalid CSV") from exc
    source.update(bytes=len(raw), sha256=sha(raw))
    return raw


def seed(path, csv_path=None):
    """Only used inside a fresh staging directory."""
    config = load(read(path, MAX_ANSWER))
    fields(config, PROJECT | {"id", "dataset", "source", "next"})
    name, key = catalog.slug(config["id"]), catalog.slug(config["dataset"])
    source = config["source"]
    if isinstance(source, dict) and source.keys() == set(catalog.ATTRS):
        source.update(bytes=None, sha256=None)
    catalog.dataset(source)
    task = config["next"]
    require(
        type(task) is dict and "basis" not in task,
        "expected a new test without a basis",
    )
    project = {k: config[k] for k in PROJECT}
    project.update(title=task["title"], method=task["test"])

    def write(filename, obj):
        (catalog.BASE / filename).write_text(
            json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    if csv_path is not None:
        raw = share(csv_path, source)
        (catalog.BASE / f"data/{key}.csv").write_bytes(raw)
        write("public_datasets.json", {key: source["sha256"]})
    write(f"datasets/{key}.json", source)
    write(f"questions/{name}.json", dict(dataset=key, project=project))
    spec = research.context(name, catalog.index())
    task["basis"] = receipt(research.build(catalog.BASE, spec))
    public_client.check_test(task)
    write(f"next/{name}.json", task)
    if csv_path is not None:
        write(
            f"inputs/{name}.json",
            dict(
                protocol="science-engine/inputs-1",
                test=receipt(task),
                inputs={key: receipt(source)},
                instructions=task["test"],
            ),
        )
    return name
