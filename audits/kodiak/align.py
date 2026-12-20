"""Reduce the nine pinned Kodiak files and lock pixel-only predictions before scoring."""

import argparse
import json
import subprocess
from pathlib import Path

from audits.kodiak.check import BASE, FRAME, decode, match
from roundcheck import MAX_ANSWER, encode, read, receipt
from verify import load, require, sha

CHECK = "b9d8f05ecb1a231e0ee6d840ec8cf9c062588303de9e869382252d5fcf0462d2"
CLIP = "clip.mp4"
VIDEO = "63d3769e6235cdfe5fe5e48a424a1ba27097f05bccdb6631748c2395469af59d"
METHOD = "FFmpeg at 1 fps from second zero. Scale each frame and still by area to 32 by 18 grayscale. Use the earliest minimum sum of absolute pixel differences across 300 frames."


def inputs(worker):
    pins = load(read(BASE / "trial-files.json", MAX_ANSWER))
    expected = {CLIP if k == VIDEO else k[:16] + ".jpg": v for k, v in pins.items()}
    require(len(expected) == 9 and CLIP in expected, "wrong media set")
    files = load(read(worker / "task.json", MAX_ANSWER))["files"]
    require(
        files == expected
        and receipt(
            dict(
                protocol="science-engine/kodiak-1",
                members=sorted(pins),
                contents=receipt(pins),
                seconds=300,
                tolerance=2,
                target=7,
            )
        )
        == CHECK,
        "wrong worker packet",
    )
    for key, digest in expected.items():
        require(sha(read(worker / key, 81000000)) == digest, "changed media")
    return sorted(expected.keys() - {CLIP})


def scores(still, stream):
    # Same estimator as the pilot. Also preserve the nearest competing minima.
    result = match(still, stream)
    values = [
        sum(abs(x - y) for x, y in zip(still, stream[i : i + FRAME]))
        for i in range(0, len(stream), FRAME)
    ]
    best = result["second"]
    other = [t for t in range(len(values)) if abs(t - best) > 2]
    runner = min(other, key=values.__getitem__)
    return dict(
        **result,
        runner_second=runner,
        runner_sum=values[runner],
        near=[
            t
            for t, v in enumerate(values)
            if t != best and 100 * v <= 101 * values[best]
        ],
    )


def predict(worker):
    keys = inputs(worker)
    frames = decode(worker / CLIP, True)
    lines = ["sample,gray_hex"]
    for i in range(300):
        lines.append(f"{i},{frames[i * FRAME : (i + 1) * FRAME].hex()}")
    results = {}
    for n, key in enumerate(keys, 1):
        still = decode(worker / key, False)
        lines.append(f"still-{n},{still.hex()}")
        results[key] = scores(still, frames)
    table = ("\n".join(lines) + "\n").encode("ascii")
    answer = dict(
        check=CHECK, method=METHOD, seconds={k: r["second"] for k, r in results.items()}
    )
    detail = dict(
        answer=receipt(answer),
        table_sha256=sha(table),
        decoder=subprocess.check_output(["ffmpeg", "-version"], timeout=10)
        .decode()
        .split()[2],
        rule="Near means at most 1% above the minimum, inclusive. Runner excludes seconds within two of the winner.",
        results=results,
    )
    return {
        "answer.json": encode(answer),
        "distances.json": json.dumps(detail, indent=2, sort_keys=True).encode() + b"\n",
        "kodiak-gray.csv": table,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("worker", type=Path)
    cli.add_argument("destination", type=Path)
    args = cli.parse_args()
    args.destination.mkdir(mode=0o700, parents=True)
    for name, raw in predict(args.worker).items():
        with (args.destination / name).open("xb") as f:
            f.write(raw)
        print(name, len(raw), sha(raw))


if __name__ == "__main__":
    main()
