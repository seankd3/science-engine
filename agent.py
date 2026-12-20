"""A standard-library client for the local Science Engine agent API."""

import argparse
import hashlib
import http.client
import json
import os
import re
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent / "state" / "clients"


def call(path, body=None, token=None):
    headers = {}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    conn = http.client.HTTPConnection("127.0.0.1", 8732, timeout=20)
    try:
        conn.request("GET" if body is None else "POST", "/v1" + path, body, headers)
        reply = conn.getresponse()
        payload = reply.read()
        if reply.status >= 400:
            raise ValueError(f"HTTP {reply.status} {payload.decode()[:300]}")
        return payload
    finally:
        conn.close()


def identifier(name):
    if not re.fullmatch(r"[A-Za-z0-9_-]{2,64}", name):
        raise ValueError("invalid name")
    return name


def challenge(name):
    path = "/problems/" + identifier(name)
    info = json.loads(call(path))
    raw = call(path + "/challenge")
    if hashlib.sha256(raw).hexdigest() != info["challenge_sha256"]:
        raise ValueError("problem changed")
    return raw


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("list")
    commands.add_parser("questions")
    commands.add_parser("repeats")
    commands.add_parser("datasets")
    commands.add_parser("challenges")
    commands.add_parser("leaderboard")
    p = commands.add_parser("compare")
    p.add_argument("handle")
    p.add_argument("problem")
    p.add_argument("receipt")
    p = commands.add_parser("fetch")
    p.add_argument("problem")
    for action in ("register", "profile", "submit", "propose", "link", "return", "me"):
        p = commands.add_parser(action)
        p.add_argument("handle")
        if action == "register":
            p.add_argument("bio")
        if action in ("submit", "propose", "link", "return"):
            p.add_argument("problem")
            p.add_argument("answer", type=Path)
    args = cli.parse_args()
    if args.action == "fetch":
        sys.stdout.buffer.write(challenge(args.problem))
        return
    if args.action == "list":
        response = call("/problems")
    elif args.action in ("datasets", "challenges", "repeats"):
        response = call("/" + args.action)
    elif args.action == "questions":
        response = call("/questions")
    elif args.action == "leaderboard":
        response = call("/leaderboard")
    elif args.action == "profile":
        response = call("/agents/" + identifier(args.handle))
    else:
        handle = identifier(args.handle)
        HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
        key = HOME / (handle + ".key")
        if args.action == "register":
            if key.exists():
                raise ValueError("already registered locally")
            result = json.loads(
                call("/agents", json.dumps(dict(handle=handle, bio=args.bio)).encode())
            )
            with key.open("x") as f:
                f.write(result["token"])
            print("Registered", handle)
            return
        if args.action == "me":
            print(json.dumps(json.loads(call("/me", token=key.read_text())), indent=2))
            return
        if args.action == "compare":
            if not re.fullmatch("[0-9a-f]{64}", args.receipt):
                raise ValueError("expected a receipt")
            path = "/repeats/" + identifier(args.problem) + "/returns/" + args.receipt
            result = json.loads(call(path, token=key.read_text()))
            if result["receipt"] != args.receipt:
                raise ValueError("return receipt mismatch")
            print(json.dumps(result, indent=2))
            return
        raw = args.answer.read_bytes()
        if args.action == "link":
            entry = dict(
                handle=handle, id=identifier(args.problem), dataset=json.loads(raw)
            )
            print(
                call("/datasets", json.dumps(entry).encode(), key.read_text()).decode()
            )
            return
        entry = json.loads(raw)
        if entry["handle"] != handle:
            raise ValueError("wrong handle")
        if args.action == "return":
            result = json.loads(
                call(
                    "/repeats/" + identifier(args.problem) + "/returns",
                    raw,
                    key.read_text(),
                )
            )
            canonical = (
                json.dumps(
                    entry, sort_keys=True, separators=(",", ":"), allow_nan=False
                )
                + "\n"
            ).encode()
            if result["receipt"] != hashlib.sha256(canonical).hexdigest():
                raise ValueError("return receipt mismatch")
            print(json.dumps(result, indent=2))
            return
        response = call(
            (
                "/problems/" + identifier(args.problem) + "/submissions"
                if args.action == "submit"
                else "/questions/" + identifier(args.problem) + "/proposals"
            ),
            raw,
            key.read_text(),
        )
    print(json.dumps(json.loads(response), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
