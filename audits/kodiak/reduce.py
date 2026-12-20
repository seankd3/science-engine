"""Recreate the open CPHD inputs from the pinned six media files. No scoring."""

import argparse
import json
import subprocess
from pathlib import Path

import parts
from audits.kodiak.camera import plan
from audits.kodiak.check import BASE, FRAME, ROOT, decode
from public_client import Exchange
from roundcheck import read, receipt
from verify import load, require, sha


def selected():
    info = plan()
    require(
        info == load((BASE / "camera.json").read_bytes()), "changed camera selection"
    )
    pins = load((BASE / "camera-files.json").read_bytes())
    require(
        {r["id"] for w in info["windows"] for r in [w["video"], *w["stills"]]}
        == pins.keys(),
        "wrong camera pins",
    )
    return info, pins


def media(folder, info, pins, maximum):
    api = Exchange(mirror=ROOT)
    needed = []
    paths = {}
    for w in info["windows"]:
        for group, rows in (("images", w["stills"]), ("videos", [w["video"]])):
            for row in rows:
                key = row["id"]
                dest = folder / key
                require(not dest.is_symlink(), "unsafe member directory")
                paths[key] = dest / "payload.bin"
                if not dest.exists():
                    needed.append((group, row))
    if needed:
        require(
            maximum is not None
            and sum(r["read_bytes"] for _, r in needed) <= maximum
            and sum(r["output_bytes"] for _, r in needed) <= maximum,
            "missing members or insufficient fetch budget",
        )
        for group, row in needed:
            source, spec = parts.open_list(api, "kodiak-" + group, info[group])
            key = row["id"]
            parts.fetch(
                source,
                spec,
                key,
                folder / key,
                None,
                max(row["read_bytes"], row["output_bytes"]),
                pins[key],
            )
    for key, path in paths.items():
        require(sha(read(path, parts.MAX_MEMBER)) == pins[key], "changed camera file")
    return paths


def extract(folder, maximum=None):
    info, pins = selected()
    paths = media(folder, info, pins, maximum)
    tables = {}
    for letter, w in zip("ab", info["windows"]):
        frames = decode(paths[w["video"]["id"]], True)
        rows = ["sample,gray_hex"]
        rows.extend(
            f"{i},{frames[i * FRAME : (i + 1) * FRAME].hex()}" for i in range(300)
        )
        # Use content order rather than archive order. Do not encode offsets.
        for i, item in enumerate(sorted(w["stills"], key=lambda r: pins[r["id"]]), 1):
            sample = decode(paths[item["id"]], False)
            rows.append(f"still-{i},{sample.hex()}")
        tables[f"cphd-{letter}"] = ("\n".join(rows) + "\n").encode("ascii")
    return tables


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument(
        "--fetch",
        type=int,
        metavar="MAX_BYTES",
        help="Explicitly download missing NOAA members within each read and output cap",
    )
    args = cli.parse_args()
    require(
        not args.output.exists() and not args.output.is_symlink(),
        "choose a new output folder",
    )
    data = extract(args.folder, args.fetch)
    args.output.mkdir(mode=0o700, parents=True)
    for name, raw in data.items():
        with (args.output / (name + ".csv")).open("xb") as f:
            f.write(raw)
    print(
        json.dumps(
            dict(
                decoder=subprocess.check_output(["ffmpeg", "-version"], timeout=10)
                .decode()
                .split()[2],
                selection=receipt(plan()),
                files={k: dict(bytes=len(v), sha256=sha(v)) for k, v in data.items()},
            ),
            indent=2,
        )
    )
