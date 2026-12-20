"""Read the Science Engine exchange without an account, server or working copy."""

import argparse
import hashlib
import http.client
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

LIMIT = 26 * 1024 * 1024


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


DEFAULT_REPO = "seankd3/science-engine"
INDEX_LIMIT = 1024 * 1024
SLUG = r"[a-z0-9][a-z0-9-]{1,63}"


def repo_name(repo):
    require(
        type(repo) is str
        and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_.-]{1,100}", repo)
        and repo.split("/")[1] not in (".", ".."),
        "expected owner/repository",
    )
    return repo


def relative_file(path):
    if re.fullmatch(r"\.\./\.\./data/" + SLUG + r"\.(csv|txt\.gz)", path):
        return path[6:]
    require(
        re.fullmatch(r"(?:[a-zA-Z0-9_-]+/)*@?[a-zA-Z0-9_-]+\.json", path),
        "unexpected file path",
    )
    return "public/v1/" + path


def local(root, path, limit):
    dest = root
    for name in relative_file(path).split("/"):
        dest = dest / name
        require(not dest.is_symlink(), "symlinks are not allowed in a mirror")
    require(dest.is_file(), "missing mirror file")
    with dest.open("rb") as f:
        raw = f.read(limit + 1)
    require(len(raw) <= limit, "oversized response")
    return raw


def get(ref, path, limit, *, repo=DEFAULT_REPO):
    repo_name(repo)
    require(
        ref == "main" or re.fullmatch("[0-9a-f]{40}", ref),
        "expected main or a full commit ID",
    )
    relative = relative_file(path)
    conn = http.client.HTTPSConnection("raw.githubusercontent.com", timeout=20)
    try:
        conn.request("GET", f"/{repo}/{ref}/{relative}")
        response = conn.getresponse()
        require(response.status == 200, f"{path} returned HTTP {response.status}")
        body = response.read(limit + 1)
        require(len(body) <= limit, "oversized response")
        return body
    finally:
        conn.close()


def decode(raw):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON key")
        return result

    return json.loads(raw, object_pairs_hook=unique)


def canonical(value):
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def calendar_day(value):
    require(
        type(value) is str and re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", value),
        "expected a UTC date YYYY-MM-DD",
    )
    return date.fromisoformat(value)


def today():
    return datetime.now(timezone.utc).date()


def check_window(window):
    require(
        type(window) is dict
        and set(window) == {"team", "decision", "capacity", "submit_by", "respond_by"},
        "invalid review window",
    )
    for key in ("team", "decision"):
        value = window[key]
        require(
            type(value) is str
            and value.isprintable()
            and 2 <= len(value.strip())
            and len(value) <= 500,
            "invalid team or decision",
        )
    require(
        type(window["capacity"]) is int and 1 <= window["capacity"] <= 1000000,
        "expected a positive response capacity up to one million",
    )
    require(
        calendar_day(window["submit_by"]) <= calendar_day(window["respond_by"]),
        "response date precedes submission date",
    )
    return window


def accepting(window):
    return today() <= calendar_day(window["submit_by"])


def check_test(task, basis=None):
    require(
        type(task) is dict
        and set(task) - {"review_window"}
        == {"basis", "title", "test", "if_yes", "if_no", "stop", "skill"},
        "invalid next test",
    )
    require(
        all(
            type(v) is str and v.isprintable() and v.strip() and len(v) <= 500
            for k, v in task.items()
            if k != "review_window"
        ),
        "invalid test text",
    )
    if "review_window" in task:
        check_window(task["review_window"])
    require(
        re.fullmatch(SLUG, task["skill"])
        and re.fullmatch("[0-9a-f]{64}", task["basis"])
        and (basis is None or task["basis"] == basis),
        "stale or invalid next test",
    )
    return task


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def input_plan(question, feed):
    """Resolve a public offer using metadata only. No prior proposals or scores."""
    offer = question["inputs"]
    require(
        type(offer) is dict
        and set(offer) == {"protocol", "test", "instructions", "inputs"}
        and offer["protocol"] == "science-engine/inputs-1",
        "unknown input packet",
    )
    task = check_test(question["next"], question["report"]["sha256"])
    require(offer["test"] == digest(canonical(task)), "test changed")
    method = offer["instructions"]
    require(
        type(method) is str
        and method.isprintable()
        and 10 <= len(method.strip())
        and len(method) <= 1000,
        "invalid worker instructions",
    )
    files, total = source_files(offer["inputs"], feed)
    require(files, "choose one to eight sources")
    result = dict(
        packet_sha256=digest(canonical(offer)),
        test=offer["test"],
        instructions=method,
        sources=files,
        archive_bytes=total,
    )
    require(len(canonical(result)) <= 65536, "input description too large")
    return result


def source_files(pins, feed):
    """Price only approved, exact records. An empty set can represent a text review."""
    require(type(pins) is dict and 0 <= len(pins) <= 8, "too many or invalid sources")
    files = {}
    total = 0
    for i, key in enumerate(sorted(pins), 1):
        require(re.fullmatch(SLUG, key), "invalid input ID")
        item = feed[key]
        source, blob = item["source"], item["download"]
        require(
            digest(canonical(source)) == pins[key] and blob is not None,
            "changed or unavailable input",
        )
        require(
            all(
                type(source.get(field)) is str and source[field].strip()
                for field in ("url", "format", "rights", "attribution", "units")
            ),
            "missing source description or terms",
        )
        size = blob["bytes"]
        suffix = ".txt.gz" if source["format"] == "ndbc-stdmet-gzip-v1" else ".csv"
        require(
            type(size) is int
            and size > 0
            and type(source["bytes"]) is int
            and size == source["bytes"]
            and blob["sha256"] == source["sha256"]
            and re.fullmatch("[0-9a-f]{64}", blob["sha256"])
            and blob["path"] == f"../../data/{key}{suffix}",
            "inconsistent input",
        )
        total += size
        require(total <= 8 * 1024**2, "input packet too large")
        files[key] = dict(file=f"input-{i}{suffix}", source=source)
    return files, total


def review_plan(item, feed):
    request = item["review"]
    require(
        type(request) is dict
        and set(request)
        == {
            "protocol",
            "basis",
            "proposal",
            "skill",
            "title",
            "check",
            "use",
            "stop",
            "inputs",
        }
        and request["protocol"] == "science-engine/review-request-1",
        "invalid review request",
    )
    for key in ("title", "check", "use", "stop"):
        value = request[key]
        require(
            type(value) is str
            and value.isprintable()
            and 10 <= len(value.strip())
            and len(value) <= 500,
            "invalid review text",
        )
    require(re.fullmatch(SLUG, request["skill"]), "invalid review skill")
    for key in ("basis", "proposal"):
        require(
            re.fullmatch("[a-f0-9]{64}", request[key]), "invalid review fingerprint"
        )
    require(request["basis"] == item["report"]["sha256"], "stale review request")
    files, total = source_files(request["inputs"], feed)
    return dict(
        selection=digest(canonical(request)),
        request=request,
        sources=files,
        archive_bytes=total,
    )


def review_target(plan, report):
    request = plan["request"]
    require(digest(canonical(report)) == request["basis"], "review report changed")
    token = request["proposal"]
    target = report["proposals"].get(token)
    require(
        target is not None and digest(canonical(target)) == token,
        "missing review target",
    )
    return target


class Exchange:
    def __init__(self, ref="main", pin=None, *, repo=None, mirror=None):
        require(
            mirror is None or (repo is None and ref == "main"),
            "choose either a mirror or a repository revision",
        )
        self.ref = ref
        self.repo = (
            repo_name(DEFAULT_REPO if repo is None else repo)
            if mirror is None
            else None
        )
        self.mirror = Path(mirror).resolve(strict=True) if mirror is not None else None
        self.raw = self.read("index.json", INDEX_LIMIT)
        require(pin is None or digest(self.raw) == pin, "index fingerprint differs")
        self.index = decode(self.raw)
        require(
            self.index["protocol"] == "science-engine/public-v1", "unsupported protocol"
        )

    def read(self, path, limit):
        if self.mirror is not None:
            return local(self.mirror, path, limit)
        if self.repo == DEFAULT_REPO:
            return get(self.ref, path, limit)
        return get(self.ref, path, limit, repo=self.repo)

    def read_blob(self, path, limit, sha256):
        """A local reader may reuse bytes. checked() always verifies them."""
        return self.read(path, limit)

    def checked(self, info, expected):
        n = info["bytes"]
        require(
            info["path"] == expected and type(n) is int and 0 < n <= LIMIT,
            "wrong file descriptor",
        )
        raw = self.read_blob(expected, n, info["sha256"])
        require(
            len(raw) == n and digest(raw) == info["sha256"],
            "snapshot changed or incomplete",
        )
        return raw

    def datasets(self):
        return self.checked(self.index["datasets"], "datasets.json")

    def coverage(self, name):
        require(re.fullmatch("[a-z0-9][a-z0-9-]{1,63}", name), "invalid dataset ID")
        item = decode(self.datasets())[name]
        info = item["coverage"]
        require(info is not None, "no coverage report")
        raw = self.checked(info, f"coverage/{name}.json")
        report = decode(raw)
        require(
            report["dataset"] == name and report["sha256"] == item["source"]["sha256"],
            "wrong coverage report",
        )
        return raw

    def data(self, name, expected=None):
        require(re.fullmatch("[a-z0-9][a-z0-9-]{1,63}", name), "invalid dataset ID")
        return self.archive(name, decode(self.datasets())[name], expected)

    def archive(self, name, item, expected=None):
        """Read one approved input from an already checked dataset feed."""
        require(re.fullmatch(SLUG, name), "invalid dataset ID")
        info = item["download"]
        require(
            info is not None,
            "no approved download, review the original source and terms",
        )
        source = item["source"]
        require(
            expected is None or canonical(source) == canonical(expected),
            "study archive changed",
        )
        require(
            info["sha256"] == source["sha256"]
            and info["bytes"] == source["bytes"]
            and type(info["bytes"]) is int
            and info["bytes"] <= 8 * 1024 * 1024,
            "inconsistent dataset fingerprint",
        )
        suffix = ".txt.gz" if source["format"] == "ndbc-stdmet-gzip-v1" else ".csv"
        return self.checked(info, "../../data/" + name + suffix)

    def inputs(self, name, dest=None, maximum=0, expected=None, only=None):
        require(re.fullmatch(SLUG, name), "invalid question ID")
        item = self.index["questions"][name]
        require("inputs" in item, "no active inputs for this question")
        feed = decode(self.datasets())
        plan = input_plan(item, feed)
        require(
            expected is None or expected == plan["packet_sha256"],
            "input selection changed",
        )
        return self.stage(plan, feed, dest, maximum, only)

    def reviews(self):
        feed = decode(self.datasets())
        return {
            name: review_plan(item, feed)
            for name, item in self.index["questions"].items()
            if "review" in item
        }

    def review(self, name, dest=None, maximum=0, expected=None):
        require(re.fullmatch(SLUG, name), "invalid question ID")
        item = self.index["questions"][name]
        require("review" in item, "no active review request")
        feed = decode(self.datasets())
        plan = review_plan(item, feed)
        require(
            expected is None or plan["selection"] == expected, "review request changed"
        )
        report = decode(self._question(name, feed))
        plan.update(
            target=review_target(plan, report),
            project=report["context"]["project"],
            question_source=feed[item["dataset"]]["source"],
            status=report["summary"]["latest"][plan["request"]["proposal"]],
        )
        relation = plan["target"]["relation"]
        if relation is not None:
            parent = report["proposals"][relation["receipt"]]
            require(
                digest(canonical(parent)) == relation["receipt"],
                "changed related evidence",
            )
            plan["related"] = parent
        require(len(canonical(plan)) <= 65536, "review description too large")
        return self.stage(plan, feed, dest, maximum, None)

    def stage(self, plan, feed, dest, maximum, only):
        require(
            only is None or (dest is not None and only in plan["sources"]),
            "choose a listed input and destination",
        )
        if dest is not None:
            require(
                not dest.exists() and not dest.is_symlink(), "choose a new input folder"
            )
            selected = [only] if only is not None else list(plan["sources"])
            require(
                sum(feed[k]["source"]["bytes"] for k in selected) <= maximum,
                "outside input budget",
            )
            # Finish all reads and content checks before creating the worker folder.
            data = {
                plan["sources"][k]["file"]: self.archive(k, feed[k]) for k in selected
            }
            dest.mkdir(mode=0o700, parents=True)
            for filename, raw in data.items():
                with (dest / filename).open("xb") as out:
                    out.write(raw)
            with (dest / "task.json").open("xb") as out:
                out.write(canonical(plan))
            return dict(
                plan, staged=selected, staged_bytes=sum(map(len, data.values()))
            )
        return plan

    def next_tests(self, name=None):
        questions = self.index.get("questions", {})
        if name is not None:
            item = questions[name]
            task = check_test(item["next"], item["report"]["sha256"])
            report = decode(self.question(name))
            return canonical(dict(next=task, record=report))
        return canonical(
            {
                key: check_test(item["next"], item["report"]["sha256"])
                for key, item in questions.items()
                if item.get("next") is not None
            }
        )

    def question(self, name):
        return self._question(name, None)

    def _question(self, name, feed):
        require(re.fullmatch("[a-z0-9][a-z0-9-]{1,63}", name), "invalid question ID")
        item = self.index["questions"][name]
        raw = self.checked(item["report"], f"questions/{name}.json")
        report = decode(raw)
        spec = report["context"]
        require(
            spec["id"] == name
            and spec["dataset"] == item["dataset"]
            and spec["project"]["question"] == item["question"],
            "wrong question",
        )
        if feed is None:
            feed = decode(self.datasets())
        source = feed[spec["dataset"]]["source"]
        fingerprint = digest(canonical(source))
        require(
            spec["dataset_record_sha256"] == fingerprint
            and spec["project"]["source"] == source["url"],
            "question source changed",
        )
        if "context_sha256" in item:
            require(
                digest(canonical(spec)) == item["context_sha256"],
                "question context changed",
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
        body = decode(raw)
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
                and digest(canonical(spec)) == item["study"],
                "wrong study manifest",
            )
        return raw

    def work(self, name, mine=None):
        require(re.fullmatch(SLUG, name), "invalid work ID")
        item = self.index["work"][name]
        raw = self.checked(item["report"], f"work/{name}/report.json")
        report = decode(raw)
        spec = report["manifest"]
        require(
            spec["id"] == name
            and spec["protocol"] == item["protocol"] == "science-engine/wave-clock-1"
            and digest(canonical(spec)) == item["study"]
            and sorted(spec["cases"]) == item["datasets"]
            and 2 <= len(spec["cases"]) <= 64,
            "wrong work manifest",
        )
        pending = {f"{key}.{hour:02d}" for key in spec["cases"] for hour in range(24)}
        tokens = set()
        for task, row in report["results"].items():
            entry = row["entry"]
            require(
                task in pending
                and entry["task"] == task
                and entry["study"] == item["study"]
                and digest(canonical(entry)) == row["receipt"],
                "wrong work receipt",
            )
            pending.remove(task)
            tokens.add(row["receipt"])
        require(sorted(pending) == item["open"], "inconsistent open tasks")
        require(mine is None or mine in tokens, "missing contributor receipt")
        return raw

    def standings(self):
        return self.checked(self.index["leaderboard"], "leaderboard.json")

    def profile(self, handle, *, missing_ok=False):
        item = self.index.get("contributors", {}).get(handle.lower())
        if item is not None:
            return self.checked(item, "agents/@" + handle.lower() + ".json")
        for row in decode(self.standings())["agents"]:
            if row["handle"].lower() == handle.lower():
                return self.checked(
                    row["profile"], "agents/@" + handle.lower() + ".json"
                )
        if missing_ok:
            return None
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
    source = cli.add_mutually_exclusive_group()
    source.add_argument("--repo", help="GitHub owner/repository")
    source.add_argument(
        "--mirror", type=Path, help="local repository root, offline only"
    )
    cli.add_argument(
        "--ref", default="main", help="full commit hash for reproducible reads"
    )
    cli.add_argument("--pin", help="expected SHA-256 of the index")
    cmds = cli.add_subparsers(dest="action", required=True)
    work = cmds.add_parser("work")
    work.add_argument("name")
    work.add_argument("--receipt")
    inputs = cmds.add_parser("inputs")
    inputs.add_argument("name")
    inputs.add_argument("--out", type=Path)
    inputs.add_argument("--max-bytes", type=int, default=0)
    inputs.add_argument("--expect")
    inputs.add_argument("--only", help="fetch just one named source into a new folder")
    review = cmds.add_parser("review")
    review.add_argument("name", nargs="?")
    review.add_argument("--out", type=Path)
    review.add_argument("--max-bytes", type=int, default=0)
    review.add_argument("--expect")
    task = cmds.add_parser("next")
    task.add_argument("name", nargs="?")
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
    api = Exchange(args.ref, args.pin, repo=args.repo, mirror=args.mirror)
    if args.action == "work":
        return api.work(args.name, args.receipt)
    if args.action == "inputs":
        return canonical(
            api.inputs(args.name, args.out, args.max_bytes, args.expect, args.only)
        )
    if args.action == "review":
        if not args.name:
            require(
                args.out is None and args.expect is None,
                "choose a question to stage or pin",
            )
            return canonical(api.reviews())
        return canonical(api.review(args.name, args.out, args.max_bytes, args.expect))
    if args.action == "next":
        return api.next_tests(args.name)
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
        RecursionError,
        OSError,
        http.client.HTTPException,
    ) as exc:
        sys.exit(str(exc))
