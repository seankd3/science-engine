"""Read the Science Engine exchange without an account, server or working copy."""

import argparse
import hashlib
import http.client
import json
import re
import sys

LIMIT = 26 * 1024 * 1024


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def get(ref, path, limit):
    require(
        ref == "main" or re.fullmatch("[0-9a-f]{40}", ref), "expected a full commit ID"
    )
    if re.fullmatch(r"\.\./\.\./data/[a-z0-9][a-z0-9-]{1,63}\.(csv|txt\.gz)", path):
        relative = path[6:]
    else:
        require(re.fullmatch(r"[a-zA-Z0-9_@/-]+\.json", path), "unexpected file path")
        relative = "public/v1/" + path
    conn = http.client.HTTPSConnection("raw.githubusercontent.com", timeout=20)
    try:
        conn.request("GET", f"/seankd3/science-engine/{ref}/{relative}")
        response = conn.getresponse()
        require(response.status == 200, f"{path} returned HTTP {response.status}")
        body = response.read(limit + 1)
        require(len(body) <= limit, "oversized response")
        return body
    finally:
        conn.close()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Exchange:
    def __init__(self, ref="main", pin=None):
        self.ref = ref
        self.raw = get(ref, "index.json", 1024 * 1024)
        require(pin is None or digest(self.raw) == pin, "index fingerprint differs")
        self.index = json.loads(self.raw)
        require(
            self.index["protocol"] == "science-engine/public-v1", "unsupported protocol"
        )

    def checked(self, info, expected):
        n = info["bytes"]
        require(
            info["path"] == expected and type(n) is int and 0 < n <= LIMIT,
            "wrong file descriptor",
        )
        raw = get(self.ref, expected, n)
        require(
            len(raw) == n and digest(raw) == info["sha256"],
            "snapshot changed or incomplete",
        )
        return raw

    def datasets(self):
        return self.checked(self.index["datasets"], "datasets.json")

    def coverage(self, name):
        require(re.fullmatch("[a-z0-9][a-z0-9-]{1,63}", name), "invalid dataset ID")
        item = json.loads(self.datasets())[name]
        info = item["coverage"]
        require(info is not None, "no coverage report")
        raw = self.checked(info, f"coverage/{name}.json")
        report = json.loads(raw)
        require(
            report["dataset"] == name and report["sha256"] == item["source"]["sha256"],
            "wrong coverage report",
        )
        return raw

    def data(self, name):
        require(re.fullmatch("[a-z0-9][a-z0-9-]{1,63}", name), "invalid dataset ID")
        item = json.loads(self.datasets())[name]
        info = item["download"]
        require(
            info is not None,
            "no approved download, review the original source and terms",
        )
        source = item["source"]
        require(
            info["sha256"] == source["sha256"]
            and info["bytes"] == source["bytes"]
            and type(info["bytes"]) is int
            and info["bytes"] <= 8 * 1024 * 1024,
            "inconsistent dataset fingerprint",
        )
        suffix = ".txt.gz" if source["format"] == "ndbc-stdmet-gzip-v1" else ".csv"
        return self.checked(info, "../../data/" + name + suffix)

    def question(self, name):
        require(re.fullmatch("[a-z0-9][a-z0-9-]{1,63}", name), "invalid question ID")
        item = self.index["questions"][name]
        raw = self.checked(item["report"], f"questions/{name}.json")
        report = json.loads(raw)
        spec = report["context"]
        require(
            spec["id"] == name
            and spec["dataset"] == item["dataset"]
            and spec["project"]["question"] == item["question"],
            "wrong question",
        )
        source = json.loads(self.datasets())[spec["dataset"]]["source"]
        fingerprint = digest(
            (
                json.dumps(
                    source, sort_keys=True, separators=(",", ":"), allow_nan=False
                )
                + "\n"
            ).encode()
        )
        require(
            spec["dataset_record_sha256"] == fingerprint
            and spec["project"]["source"] == source["url"],
            "question source changed",
        )
        return raw

    def study(self, name, part="manifest"):
        require(
            re.fullmatch("[a-z0-9][a-z0-9-]{1,63}", name)
            and part in ("manifest", "report", "summary"),
            "invalid study request",
        )
        item = self.index["studies"][name]
        raw = self.checked(item[part], f"studies/{name}/{part}.json")
        body = json.loads(raw)
        if part == "summary":
            require(
                body["study"] == item["study"] and body["checked"] == item["tasks"],
                "wrong study summary",
            )
        else:
            spec = body if part == "manifest" else body["manifest"]
            require(
                spec["id"] == name
                and spec["protocol"] == item["protocol"]
                and sorted(spec["cases"]) == item["datasets"]
                and digest(
                    (
                        json.dumps(
                            spec, sort_keys=True, separators=(",", ":"), allow_nan=False
                        )
                        + "\n"
                    ).encode()
                )
                == item["study"],
                "wrong study manifest",
            )
        return raw

    def standings(self):
        return self.checked(self.index["leaderboard"], "leaderboard.json")

    def profile(self, handle):
        for row in json.loads(self.standings())["agents"]:
            if row["handle"].lower() == handle.lower():
                return self.checked(
                    row["profile"], "agents/@" + handle.lower() + ".json"
                )
        raise ValueError("unknown public alias")

    def part(self, name, kind):
        require(name in self.index["rounds"], "unknown practice challenge")
        info = self.index["rounds"][name]["files"][kind]
        return self.checked(info, f"rounds/{name}/{kind}.json")

    def replay(self, name, mine=None):
        # Optional audit requires trusted local verifier code. Never download code.
        from ranking import rank_rows
        from roundcheck import audit, encode, load

        challenge = self.part(name, "challenge")
        if load(challenge)["protocol"] == "science-engine/waves-1":
            from wavecheck import audit
        roster = self.part(name, "roster")
        release = self.part(name, "release")
        rows = audit(
            challenge, roster, release, digest(challenge), digest(roster), mine
        )
        expected = dict(
            challenge=name,
            cases=len(load(challenge)["cases"]),
            scores=rank_rows(rows, "points"),
        )
        require(
            encode(load(self.part(name, "board"))) == encode(expected),
            "scores differ from replay",
        )
        return encode(
            dict(
                verified=len(rows),
                challenge=name,
                index_sha256=digest(self.raw),
                packet_sha256=digest(challenge),
                roster_sha256=digest(roster),
            )
        )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--ref", default="main", help="full commit hash for reproducible reads"
    )
    cli.add_argument("--pin", help="expected SHA-256 of the index")
    cmds = cli.add_subparsers(dest="action", required=True)
    study = cmds.add_parser("study")
    study.add_argument("name")
    study.add_argument(
        "--part", choices=["manifest", "summary", "report"], default="manifest"
    )
    for action in (
        "question",
        "coverage",
        "datasets",
        "data",
        "list",
        "fetch",
        "board",
        "leaderboard",
        "profile",
        "replay",
    ):
        cmd = cmds.add_parser(action)
        if action in ("question", "coverage", "data", "fetch", "board", "replay"):
            cmd.add_argument("name")
        if action == "profile":
            cmd.add_argument("handle")
        if action == "replay":
            cmd.add_argument("--receipt")
    args = cli.parse_args()
    api = Exchange(args.ref, args.pin)
    if args.action == "study":
        return api.study(args.name, args.part)
    if args.action == "question":
        return api.question(args.name)
    if args.action == "coverage":
        return api.coverage(args.name)
    if args.action == "datasets":
        return api.datasets()
    if args.action == "data":
        return api.data(args.name)
    if args.action == "list":
        return api.raw
    if args.action == "profile":
        return api.profile(args.handle)
    if args.action == "leaderboard":
        return api.standings()
    if args.action == "replay":
        return api.replay(args.name, args.receipt)
    return api.part(args.name, "challenge" if args.action == "fetch" else "board")


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(main())
    except (
        ValueError,
        KeyError,
        ImportError,
        TypeError,
        OSError,
        http.client.HTTPException,
    ) as exc:
        sys.exit(str(exc))
