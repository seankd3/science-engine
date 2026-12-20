"""Offline wave round checks. The original field checker stays byte-for-byte stable."""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

import roundcheck as field
from roundcheck import (
    MAX_ANSWER,
    MAX_ENTRIES,
    MAX_PACKET,
    alias,
    encode,
    fields,
    fingerprint,
    read,
    receipt,
    text,
)
from verify import load, require, sha

PROTOCOL = "science-engine/waves-1"
RULES = {
    "waves": "history_cm is six hourly significant wave heights from 00:40 through 05:40 UTC on the case date. Predict the 11:40 UTC height in integer centimetres (0 to 9899) or null. Absolute error up to 25 cm scores a match."
}


def checker_id():
    return receipt([field.checker_id(), sha(Path(__file__).read_bytes())])


def project(meta):
    fields(meta, field.META)
    for value in meta.values():
        text(value)
    require(meta["mission"] == "waves", "expected wave mission")


def height(value):
    require(type(value) is int and 0 <= value < 9900, "expected integer height in cm")


def validate(packet):
    fields(
        packet,
        {
            "protocol",
            "version",
            "checker",
            "project",
            "name",
            "task",
            "terms",
            "cases",
            "commitment",
        },
    )
    project(packet["project"])
    require(
        packet["protocol"] == PROTOCOL
        and type(packet["version"]) is int
        and packet["version"] == 1
        and packet["checker"] == checker_id(),
        "wave checker version differs",
    )
    require(
        packet["name"] == "Waves · " + packet["project"]["title"]
        and packet["task"] == RULES["waves"]
        and packet["terms"] == field.TERMS,
        "rules differ",
    )
    fingerprint(packet["commitment"])
    cases = packet["cases"]
    require(type(cases) is dict and 1 <= len(cases) <= 366, "invalid case count")
    stations = set()
    for day, values in cases.items():
        fields(values, {"station", "history_cm", "target_utc"})
        station = values["station"]
        require(
            type(station) is str and re.fullmatch("[0-9]{5}", station),
            "invalid station",
        )
        require(
            date.fromisoformat(day).isoformat() == day
            and values["target_utc"] == day + "T11:40:00Z",
            "invalid forecast time",
        )
        stations.add((day[:4], station))
        history = values["history_cm"]
        require(
            type(history) is list and len(history) == 6, "expected six observations"
        )
        for value in history:
            height(value)
    require(len(stations) == 1, "mixed stations or years")


def check_key(packet, reveal):
    fields(reveal, {"salt", "truth"})
    fingerprint(reveal["salt"])
    require(receipt(reveal) == packet["commitment"], "answer commitment differs")
    fields(reveal["truth"], packet["cases"].keys())
    for value in reveal["truth"].values():
        height(value)


def check_answer(packet, cid, answer):
    fields(answer, {"handle", "method", "picks", "challenge"})
    require(answer["challenge"] == cid, "wrong challenge")
    alias(answer["handle"])
    text(answer["method"], 10)
    fields(answer["picks"], packet["cases"].keys())
    for value in answer["picks"].values():
        if value is not None:
            height(value)
    require(len(encode(answer)) <= MAX_ANSWER, "answer too large")


def evaluate(name, challenge, revealed, response):
    require(name == "waves", "wrong mission")
    packet = load(challenge)
    check_answer(packet, sha(challenge), response)
    fields(revealed, packet["cases"].keys())
    errors = []
    for day, value in response["picks"].items():
        height(revealed[day])
        if value is not None:
            errors.append(abs(value - revealed[day]))
    hits = sum(e <= 25 for e in errors)
    misses = len(errors) - hits
    return dict(
        matches=hits,
        misses=misses,
        abstained=len(revealed) - len(errors),
        points=hits - misses,
        absolute_error_cm=sum(errors),
        predictions=len(errors),
    )


def audit(challenge, roster, release, challenge_id, roster_id, mine=None):
    require(
        sha(challenge) == challenge_id and sha(roster) == roster_id,
        "original challenge or roster changed",
    )
    packet = load(challenge)
    validate(packet)
    frozen = load(roster)
    fields(frozen, {"challenge", "receipts"})
    require(frozen["challenge"] == challenge_id, "wrong roster")
    tokens = frozen["receipts"]
    require(
        type(tokens) is list and 1 <= len(tokens) <= MAX_ENTRIES, "invalid roster size"
    )
    for token in tokens:
        fingerprint(token)
    require(tokens == sorted(set(tokens)), "repeated or unsorted receipt")
    require(mine is None or mine in tokens, "your receipt is missing")
    proof = load(release)
    fields(proof, {"roster", "reveal", "entries"})
    require(proof["roster"] == roster_id, "wrong release")
    check_key(packet, proof["reveal"])
    fields(proof["entries"], set(tokens))
    board = []
    seen = set()
    for token, answer in proof["entries"].items():
        require(receipt(answer) == token, "entry does not match receipt")
        score = evaluate("waves", challenge, proof["reveal"]["truth"], answer)
        handle = answer["handle"]
        require(handle.lower() not in seen, "duplicate alias")
        seen.add(handle.lower())
        board.append(dict(handle=handle, receipt=token, **score))
    return sorted(board, key=lambda row: (-row["points"], row["handle"].lower()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("challenge_id")
    parser.add_argument("roster_id")
    parser.add_argument("--receipt")
    parser.add_argument("--answer", type=Path)
    args = parser.parse_args()
    if args.answer:
        token = receipt(load(read(args.answer, MAX_ANSWER)))
        require(
            args.receipt is None or token == args.receipt,
            "your answer differs from receipt",
        )
        args.receipt = token
    board = audit(
        read(args.folder / "challenge.json", MAX_PACKET),
        read(args.folder / "roster.json", MAX_ANSWER),
        read(
            args.folder / "release.json", MAX_PACKET + MAX_ENTRIES * (MAX_ANSWER + 128)
        ),
        args.challenge_id,
        args.roster_id,
        args.receipt,
    )
    print(json.dumps(board, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RecursionError, OverflowError) as exc:
        sys.exit(f"Audit failed: {exc}")
