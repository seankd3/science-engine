"""Audit a closed field round using only Python 3.10+, verify.py and public files."""

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from statistics import median

from verify import evaluate, load, require, sha, sky_position

PROTOCOL = "science-engine/field-1"
MAX_PACKET = 8 * 1024 * 1024
MAX_ANSWER = 65536
MAX_ENTRIES = 256
META = {
    "title",
    "question",
    "source",
    "units",
    "method",
    "limitations",
    "rights",
    "appeal",
    "mission",
}
RULES = {
    "astronomy": "Use only the earlier observations. Predict the first position on the final UTC date as [RA, Dec] in degrees, or null. A great-circle separation up to 30 arcseconds scores a match.",
    "marine": "Choose a right record ID for each case, without reuse, or null. Options give distance in km and absolute year difference. The key tests identical archive IDs. Different IDs can still refer to the same observation.",
    "seismic": "Choose a quarter-second bin 8 through 351 for each case, or null. A must reach 9 at that bin and B and C must each reach 9 within two bins. Values are multiples of the station median. This tests coincidence, not cause.",
}
TERMS = "One entry per alias. +1 correct, -1 unsupported, 0 for null. Equal scores tie. Alias, method and picks will be revealed for audit. Use no personal or sensitive details."


def encode(value):
    return (
        json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()


def read(path, limit):
    require(path.is_file() and not path.is_symlink(), "expected a regular file")
    with path.open("rb") as f:
        raw = f.read(limit + 1)
    require(len(raw) <= limit, "file too large")
    return raw


def fields(value, names):
    require(
        type(value) is dict and value.keys() == names, "unexpected or missing fields"
    )


def text(value, lower=1, upper=500):
    require(
        type(value) is str
        and value.isprintable()
        and lower <= len(value.strip())
        and len(value) <= upper,
        "expected a short single line of text",
    )


def alias(value):
    require(
        type(value) is str and re.fullmatch(r"[a-zA-Z0-9_-]{2,32}", value),
        "invalid alias",
    )


def fingerprint(value):
    require(
        type(value) is str and re.fullmatch("[a-f0-9]{64}", value), "invalid SHA-256"
    )


def project(meta):
    fields(meta, META)
    for value in meta.values():
        text(value)
    require(meta["mission"] in RULES, "unknown mission")


def number(value):
    return type(value) in (int, float) and 0 <= value <= 1e12 and math.isfinite(value)


def trace(values):
    require(
        type(values) is list and len(values) == 360 and all(map(number, values)),
        "invalid 90-second series",
    )
    require(
        0.99 <= median(values) <= 1.01 and min(values) != max(values),
        "flat or unnormalized series",
    )


def checker_id():
    return sha(
        encode(
            [
                sha(Path(__file__).with_name(name).read_bytes())
                for name in ("roundcheck.py", "verify.py")
            ]
        )
    )


def utc(s):
    require(
        type(s) is str
        and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z", s),
        "expected UTC time ending in Z",
    )
    return datetime.fromisoformat(s[:-1] + "+00:00")


def validate(packet):
    fields(
        packet,
        {
            "protocol",
            "project",
            "name",
            "task",
            "terms",
            "cases",
            "version",
            "commitment",
            "checker",
        },
    )
    project(packet["project"])
    kind = packet["project"]["mission"]
    require(
        packet["protocol"] == PROTOCOL
        and type(packet["version"]) is int
        and packet["version"] == 1,
        "unsupported protocol",
    )
    require(packet["checker"] == checker_id(), "checker version differs")
    require(
        packet["name"] == kind.title() + " · " + packet["project"]["title"]
        and packet["task"] == RULES[kind]
        and packet["terms"] == TERMS,
        "rules differ",
    )
    fingerprint(packet["commitment"])
    cases = packet["cases"]
    require(type(cases) is dict and 1 <= len(cases) <= 512, "invalid case count")
    for case, values in cases.items():
        alias(case)
        if kind == "astronomy":
            fields(values, {"station", "history", "target_utc"})
            alias(values["station"])
            target = utc(values["target_utc"])
            history = values["history"]
            require(
                type(history) is list and 2 <= len(history) <= 512,
                "need prior observations",
            )
            times = []
            for observation in history:
                require(
                    type(observation) is list and len(observation) == 3,
                    "invalid observation",
                )
                times.append(utc(observation[0]))
                sky_position(observation[1:])
            require(
                times == sorted(set(times))
                and times[0].date() != times[-1].date()
                and times[-1].date() < target.date(),
                "need ordered observations on two earlier UTC dates",
            )
        elif kind == "seismic":
            require(
                type(values) is list and len(values) == 2,
                "two visible stations required",
            )
            for series in values:
                trace(series)
        else:
            require(type(values) is dict and values, "empty choice list")
            for choice, pair in values.items():
                alias(choice)
                require(
                    type(pair) is list
                    and len(pair) == 2
                    and number(pair[0])
                    and type(pair[1]) is int
                    and 0 <= pair[1] <= 3000,
                    "invalid match features",
                )


def check_key(packet, reveal):
    fields(reveal, {"salt", "truth"})
    fingerprint(reveal["salt"])
    require(sha(encode(reveal)) == packet["commitment"], "answer commitment differs")
    cases = packet["cases"]
    fields(reveal["truth"], cases.keys())
    used = set()
    for case, value in reveal["truth"].items():
        if packet["project"]["mission"] == "astronomy":
            sky_position(value)
        elif packet["project"]["mission"] == "seismic":
            fields(value, {"third"})
            trace(value["third"])
        elif value is not None:
            require(
                type(value) is str and value in cases[case] and value not in used,
                "invalid or repeated answer key",
            )
            used.add(value)


def check_answer(packet, cid, answer):
    fields(answer, {"handle", "method", "picks", "challenge"})
    require(answer["challenge"] == cid, "wrong challenge")
    alias(answer["handle"])
    text(answer["method"], 10)
    fields(answer["picks"], packet["cases"].keys())
    used = set()
    for case, pick in answer["picks"].items():
        if pick is None:
            continue
        if packet["project"]["mission"] == "astronomy":
            sky_position(pick)
        elif packet["project"]["mission"] == "marine":
            require(
                type(pick) is str
                and pick in packet["cases"][case]
                and pick not in used,
                "invalid or repeated ID",
            )
            used.add(pick)
        else:
            require(type(pick) is int and 8 <= pick <= 351, "invalid bin")
    require(len(encode(answer)) <= MAX_ANSWER, "answer too large")


def receipt(answer):
    return sha(encode(answer))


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
    receipts = frozen["receipts"]
    require(
        type(receipts) is list and 1 <= len(receipts) <= MAX_ENTRIES,
        "invalid roster size",
    )
    for item in receipts:
        fingerprint(item)
    require(receipts == sorted(set(receipts)), "repeated or unsorted receipt")
    if mine is not None:
        require(mine in receipts, "your receipt is missing")
    proof = load(release)
    fields(proof, {"roster", "reveal", "entries"})
    require(proof["roster"] == roster_id, "wrong release")
    check_key(packet, proof["reveal"])
    fields(proof["entries"], set(receipts))
    board = []
    seen = set()
    for token in receipts:
        answer = proof["entries"][token]
        require(receipt(answer) == token, "entry does not match receipt")
        check_answer(packet, challenge_id, answer)
        handle = answer["handle"]
        require(handle.lower() not in seen, "duplicate alias")
        seen.add(handle.lower())
        result = evaluate(
            packet["project"]["mission"], challenge, proof["reveal"]["truth"], answer
        )
        board.append(dict(handle=handle, receipt=token, **result))
    return sorted(board, key=lambda row: (-row["points"], row["handle"].lower()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("challenge_id", help="SHA-256 saved at opening")
    parser.add_argument("roster_id", help="SHA-256 saved before reveal")
    parser.add_argument("--receipt", help="also verify inclusion of this entry")
    parser.add_argument(
        "--answer", type=Path, help="check your original answer against its receipt"
    )
    args = parser.parse_args()
    if args.answer:
        token = receipt(load(read(args.answer, MAX_ANSWER)))
        require(
            args.receipt is None or args.receipt == token,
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
