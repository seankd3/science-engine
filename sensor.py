"""Check a local CSV. Optionally make a new, self-contained project on disk."""

import argparse
import json
import os
import sys
from pathlib import Path

import catalog
import exchange
import gaps
import network
import public_client
import publisher
import series
from roundcheck import MAX_ANSWER, MAX_PACKET, encode, fields, read, receipt
from verify import load, require, sha


def readings(config, raw):
    fields(config, {"repository", "dataset", "source", "measurement"})
    fields(config["source"], set(catalog.ATTRS) - {"format"})
    fields(config["measurement"], set(series.MEASUREMENT))
    public_client.repo_name(config["repository"])
    catalog.slug(config["dataset"])
    source = catalog.dataset(
        dict(**config["source"], format="csv", bytes=len(raw), sha256=sha(raw))
    )
    spec = dict(
        **config["measurement"], protocol=series.PROTOCOL, source=receipt(source)
    )
    info, slots = series.extract(spec, source, raw)
    return source, info, slots


def inspect(config, raw):
    source, info, slots = readings(config, raw)
    return dict(
        repository=config["repository"],
        dataset=config["dataset"],
        source=source,
        series=info,
        audit=gaps.audit(info, slots),
    )


def prepare(config, raw, folder=None, expected=None):
    report = inspect(config, raw)
    pin = receipt(report)
    result = dict(receipt=pin, **report)
    if folder is None:
        require(expected is None, "choose a new directory with --create")
        return result
    require(expected == pin, "inspect the current readings and metadata before copying")
    name = report["dataset"]
    publisher.initialize(folder, report["repository"])
    (folder / "data" / (name + ".csv")).write_bytes(raw)
    (folder / "datasets" / (name + ".json")).write_bytes(encode(report["source"]))
    (folder / "series" / (name + ".json")).write_bytes(
        encode(report["series"]["definition"])
    )
    (folder / "public_datasets.json").write_bytes(encode({name: sha(raw)}))
    original = catalog.BASE
    try:
        catalog.use_root(folder)
        exchange.generate(True)
        exchange.generate()
    finally:
        catalog.BASE = original
    api = public_client.Exchange(mirror=folder)
    info, slots = series.replay(api, name, receipt(report["series"]))
    require(gaps.audit(info, slots) == report["audit"], "reader and owner disagree")
    return dict(
        receipt=pin,
        local_project=str(folder),
        dataset=name,
        series=receipt(info),
        index=sha(api.raw),
        status="Local copy includes the full CSV. Nothing uploaded.",
    )


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("metadata", type=Path)
    cli.add_argument("readings", type=Path)
    cli.add_argument("--create", type=Path)
    cli.add_argument("--expect")
    a = cli.parse_args()
    result = prepare(
        load(read(a.metadata, MAX_ANSWER)),
        read(a.readings, MAX_PACKET),
        a.create,
        a.expect,
    )
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except network.ERRORS as exc:
        sys.exit(str(exc))
