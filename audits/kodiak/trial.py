"""Stage the follow-up clip for a separate worker or score a saved return."""

import argparse
import json
import shutil
import sys
from pathlib import Path

import network
import parts
from audits.kodiak.check import BASE, second, select
from roundcheck import MAX_ANSWER, encode, fields, read, receipt, text
from verify import load, require


def pins():
    return load((BASE / "trial-files.json").read_bytes())


def plan():
    records = select("210459", "210959")
    items = {item["id"]: item for _, _, _, item in records}
    require(len(items) == 9, "duplicate member")
    hashes = pins()
    require(hashes.keys() == items.keys(), "selection changed")
    manifest = dict(
        protocol="science-engine/kodiak-1",
        members=sorted(items),
        contents=receipt(hashes),
        seconds=300,
        tolerance=2,
        target=7,
    )
    return dict(
        check=receipt(manifest),
        **manifest,
        read_bytes=sum(it["read_bytes"] for it in items.values()),
        output_bytes=sum(it["output_bytes"] for it in items.values()),
    ), records


def stage(folder, limit):
    info, records = plan()
    require(
        max(info["read_bytes"], info["output_bytes"]) <= limit, "outside packet budget"
    )
    folder.mkdir(mode=0o700, parents=True)
    packet = folder / "worker"
    packet.mkdir(mode=0o700)
    hashes = pins()
    files = {}
    credits = {}
    seconds = {}
    for name, source, spec, item in sorted(records, key=lambda r: r[3]["id"]):
        member = item["id"]
        dest = folder / member
        result = parts.fetch(
            source,
            spec,
            member,
            dest,
            None,
            min(limit, parts.MAX_MEMBER),
            hashes[member],
        )
        label = "clip.mp4" if name.endswith(".mp4") else member[:16] + ".jpg"
        require(label not in files, "ambiguous image ID")
        if label.endswith(".jpg"):
            seconds[label] = None
        files[label] = result["sha256"]
        credits[source["url"]] = dict(
            attribution=source["attribution"], rights=source["rights"]
        )
        shutil.move(dest / "payload.bin", packet / label)
    (packet / "answer.json").write_bytes(
        encode(dict(check=info["check"], method="", seconds=seconds))
    )
    (packet / "task.json").write_bytes(
        encode(
            dict(
                files=files,
                sources=credits,
                instructions="Use pixels alone. Estimate the integer second (0 to 299) of each still in clip.mp4. Leave null to abstain. Fill in method and seconds in answer.json before comparing. Ignore file metadata and external records.",
            )
        )
    )
    return info


def score(answer):
    info, records = plan()
    fields(answer, {"check", "method", "seconds"})
    require(answer["check"] == info["check"], "wrong window")
    text(answer["method"], 10)
    start = second(records[-1][0])
    labels = {
        r["id"][:16] + ".jpg": second(name) - start for name, _, _, r in records[:-1]
    }
    fields(answer["seconds"], set(labels))
    results = {}
    wrong = abstained = hits = 0
    for key, guess in answer["seconds"].items():
        require(
            guess is None or type(guess) is int and 0 <= guess < info["seconds"],
            "invalid second",
        )
        delta = None if guess is None else guess - labels[key]
        results[key] = dict(label=labels[key], guess=guess, delta=delta)
        if guess is None:
            abstained += 1
        else:
            hits += abs(delta) <= info["tolerance"]
            wrong += sum(
                k != key and abs(guess - v) <= info["tolerance"]
                for k, v in labels.items()
            )
    return dict(
        answer=receipt(answer),
        results=results,
        hits=hits,
        abstained=abstained,
        total=len(labels),
        meets_target=hits >= info["target"],
        wrong_label_hits=wrong,
        wrong_label_pairs=len(labels) * (len(labels) - 1),
        scope="Filename agreement only. Abstentions miss every comparison. No scientific credit.",
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    s = cli.add_subparsers(dest="action", required=True)
    s.add_parser("plan")
    p = s.add_parser("fetch")
    p.add_argument("folder", type=Path)
    p.add_argument("--max-bytes", type=int, required=True)
    s.add_parser("score").add_argument("answer", type=Path)
    a = cli.parse_args()
    if a.action == "fetch":
        return stage(a.folder, a.max_bytes)
    if a.action == "score":
        return score(load(read(a.answer, MAX_ANSWER)))
    return plan()[0]


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2, sort_keys=True))
    except network.ERRORS as exc:
        sys.exit(str(exc))
