"""Compare Kodiak ROV stills to one video by content, then reveal label errors."""

import argparse
import json
import subprocess
from pathlib import Path

import parts
from roundcheck import read, receipt
from verify import load, require, sha

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
CLIP = "EX2306_VID_20230824T210000Z_ROVHD_Low.mp4"
WIDTH, HEIGHT = 32, 18
FRAME = WIDTH * HEIGHT


def select(start="210000", end="210500"):
    records = []
    for kind in ("images", "videos"):
        key = "kodiak-" + kind
        source = load((ROOT / f"datasets/{key}.json").read_bytes())
        spec = parts.validate(
            load((ROOT / f"collections/{key}.json").read_bytes()), source
        )
        for item in parts.listing(spec)["items"]:
            name = item["path"].split("/")[-1]
            if name == f"EX2306_VID_20230824T{start}Z_ROVHD_Low.mp4" or (
                f"EX2306_IMG_20230824T{start}Z" <= name < f"EX2306_IMG_20230824T{end}Z"
                and name.endswith("_ROVHD.jpg")
            ):
                records.append((name, source, spec, item))
    require(
        len(records) == 9 and records[-1][0].endswith(".mp4"),
        "window selection changed",
    )
    return records


def inputs(folder, fetch, maximum):
    records = select()
    pins = load((BASE / "inputs.json").read_bytes())
    require({row[0] for row in records} == pins.keys(), "unexpected inputs")
    total = sum(item["read_bytes"] for _, _, _, item in records)
    require(total <= maximum, "outside pilot budget")
    paths = {}
    for name, source, spec, item in records:
        pin = pins[name]
        require(item["id"] == pin["member"], "collection changed")
        dest = folder / name
        require(not dest.is_symlink(), "invalid folder")
        if fetch and not dest.exists():
            parts.fetch(
                source,
                spec,
                item["id"],
                dest,
                None,
                min(maximum, parts.MAX_MEMBER),
                pin["sha256"],
            )
        path = dest / "payload.bin"
        require(sha(read(path, item["output_bytes"])) == pin["sha256"], "changed media")
        paths[name] = path
    return paths, total


def decode(path, video):
    filters = (
        "fps=1:start_time=0," if video else ""
    ) + f"scale={WIDTH}:{HEIGHT}:flags=area,format=gray"
    # Only fingerprinted media. Demuxer, protocol, thread count and output are bounded.
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-xerror",
        "-threads",
        "1",
        "-filter_threads",
        "1",
        "-protocol_whitelist",
        "file",
        "-f",
        "mov" if video else "mjpeg",
        "-i",
        str(path.resolve()),
        "-map",
        "0:v:0",
        "-an",
        "-vf",
        filters,
        "-frames:v",
        "301" if video else "1",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    raw = subprocess.check_output(cmd, timeout=90)
    require(
        len(raw) == (300 if video else 1) * FRAME,
        "unexpected decoded duration or frame count",
    )
    return raw


def match(still, stream):
    require(
        len(still) == FRAME and len(stream) >= FRAME and len(stream) % FRAME == 0,
        "unexpected image size",
    )
    scores = []
    for i in range(0, len(stream), FRAME):
        candidate = stream[i : i + FRAME]
        scores.append(sum(abs(a - b) for a, b in zip(still, candidate)))
    index = scores.index(min(scores))
    return dict(second=index, error_sum=scores[index], ties=scores.count(scores[index]))


def second(filename):
    at = filename.split("T")[1][:6]
    return int(at[:2]) * 3600 + int(at[2:4]) * 60 + int(at[4:])


def evaluate(paths):
    stream = decode(paths[CLIP], True)
    predictions = {
        key: match(decode(path, False), stream)
        for key, path in paths.items()
        if key != CLIP
    }
    # Only now use the labels for scoring.
    labels = {key: second(key) - second(CLIP) for key in predictions}
    wrong = 0
    for key, r in predictions.items():
        r["label_second"] = labels[key]
        r["delta"] = r["second"] - labels[key]
        wrong += sum(
            other != key and abs(r["second"] - t) <= 2 for other, t in labels.items()
        )
    return dict(
        clip=CLIP,
        frames=len(stream) // FRAME,
        results=predictions,
        hits=sum(abs(r["delta"]) <= 2 for r in predictions.values()),
        wrong_label_hits=wrong,
        wrong_label_pairs=len(labels) * (len(labels) - 1),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--fetch", action="store_true", help="download missing members from NOAA"
    )
    parser.add_argument("--max-bytes", type=int, default=80_000_000)
    parser.add_argument("--calculate", action="store_true")
    a = parser.parse_args()
    paths, total = inputs(a.folder, a.fetch, a.max_bytes)
    outcome = dict(
        member_bytes=total,
        inputs=receipt(load((BASE / "inputs.json").read_bytes())),
        **evaluate(paths),
    )
    print(json.dumps(outcome, sort_keys=True, indent=2))
    if not a.calculate:
        require(
            outcome == load((BASE / "result.json").read_bytes()),
            "saved result differs, compare decoders",
        )


if __name__ == "__main__":
    main()
