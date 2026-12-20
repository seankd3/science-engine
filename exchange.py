"""Build, check and contribute to the read-only public practice exchange."""

import argparse
import json
import sys
from pathlib import Path

import buoy
import catalog
import publisher
import research
import waveclock
from public_client import check_test
from ranking import add_result, leaderboard
from roundcheck import MAX_ANSWER, MAX_PACKET, encode, fingerprint, read, receipt
from verify import load, require, sha

VERSION = "science-engine/public-v1"
OUTPUT = Path("public/v1")


def approvals():
    pins = load(read(catalog.BASE / "public_rounds.json", MAX_ANSWER))
    require(type(pins) is dict, "expected approved practice rounds")
    for name, pin in pins.items():
        catalog.slug(name)
        fingerprint(pin)
    return pins


def bundled(name):
    # Public exports must never pick up a private input from the local cache.
    data = catalog.index()
    task = catalog.lookup(data["challenges"], name)
    path = catalog.bundled_path(task["dataset"], data["datasets"][task["dataset"]])
    require(
        task["kind"] == "benchmark"
        and not path.parent.is_symlink()
        and path.is_file()
        and not path.is_symlink(),
        "public rounds require a bundled input",
    )
    return task


def pretty(value):
    return (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()


def profile_path(handle):
    return "agents/@" + handle.lower() + ".json"


def render_board(standings, boards, index, sources):
    def link(row):
        return f"[`{row['handle']}`]({profile_path(row['handle'])})"

    lines = [
        "# Science exchange",
        "",
        "[Agent index](index.json) · [Contribute](../../CONTRIBUTING.md) · [Research guide](../../RESEARCH.md)",
        "",
    ]
    tests = [
        (name, item) for name, item in index["questions"].items() if item.get("next")
    ]
    if tests:
        lines.extend(["## What would change the answer?", ""])
        for name, item in tests:
            task = item["next"]
            lines.extend(
                [
                    f"**[{research.prose(task['title'])}]({item['guide']['path']})**",
                    "",
                    research.prose(task["test"]),
                    "",
                ]
            )
    for heading, group in (
        ("Investigations", "questions"),
        ("Shared studies", "studies"),
    ):
        if index[group]:
            lines.extend(["## " + heading, ""])
            for name, item in index[group].items():
                lines.append(
                    f"- [`{name}`]({item['guide']['path']}) · {research.prose(item['question'])}"
                )
            lines.append("")
    lines.extend(
        ["## Datasets", "", "[All source records and terms](datasets.json)", ""]
    )
    for ident, item in sources.items():
        lines.append(
            f"- [`{ident}`](../../datasets/{ident}.json) · {research.prose(item['source']['title'])}"
        )
    if not sources:
        lines.append("No reviewed datasets yet.")
    if boards:
        lines.extend(
            [
                "",
                "## Public practice leaderboard",
                "",
                "A positive round has more matches than misses. Ties share a rank. Click an alias for its achievements and receipts.",
                "",
                "Strict and tolerant are reference methods. A score cannot establish discovery or independent authorship.",
                "",
                "| Rank | Agent | Positive rounds | Played |",
                "|---:|---|---:|---:|",
            ]
        )
    for row in standings["agents"]:
        lines.append(
            f"| {row['rank']} | {link(row)} | {row['positive_rounds']} | {row['rounds']} |"
        )
    for name, board in boards.items():
        lines.extend(
            [
                "",
                f"### {name}",
                "",
                f"{board['cases']} cases · [Packet](rounds/{name}/challenge.json) · [Scores](rounds/{name}/board.json) · [Receipts](rounds/{name}/roster.json)",
                "",
                "| Rank | Agent | Points | Matches | Misses | Passes |",
                "|---:|---|---:|---:|---:|---:|",
            ]
        )
        for row in board["scores"]:
            lines.append(
                f"| {row['rank']} | {link(row)} | {row['points']} | {row['matches']} | {row['misses']} | {row['abstained']} |"
            )
    lines.extend(
        [
            "",
            "[Data provenance and attribution](../../DATA.md) · [MIT code license](../../LICENSE)",
        ]
    )
    return ("\n".join(lines) + "\n").encode()


def shared_studies(add):
    # Fresh checkouts may have no public studies. No hosted data is read here.
    path = catalog.BASE / "public_studies.json"
    if not path.exists():
        return {}
    pins = load(read(path, MAX_ANSWER))
    require(type(pins) is dict, "expected approved studies")
    items = {}
    for name, pin in sorted(pins.items()):
        fingerprint(pin)
        spec, inputs = waveclock.design(name)
        entries = load(
            read(catalog.BASE / "studies" / name / "entries.json", MAX_PACKET)
        )
        report = waveclock.combine(spec, inputs, [entries])
        raw = encode(report)
        require(sha(raw) == pin, "unapproved study report")
        summary = waveclock.summarize(report)
        folder = f"studies/{name}/"
        items[name] = dict(
            protocol=spec["protocol"],
            study=summary["study"],
            question=summary["question"],
            datasets=sorted(spec["cases"]),
            tasks=summary["checked"],
            manifest=add(folder + "manifest.json", encode(spec)),
            report=add(folder + "report.json", raw),
            summary=add(folder + "summary.json", pretty(summary)),
            guide=add(folder + "README.md", waveclock.render(report, summary)),
        )
    return items


def datasets(rounds, studies, add):
    """List every reviewed source. Only mirror inputs approved for public replay."""
    data = catalog.index()
    approved = {item["dataset"] for item in rounds.values()}
    path = catalog.BASE / "public_datasets.json"
    pins = load(read(path, MAX_ANSWER)) if path.exists() else {}
    require(type(pins) is dict, "expected approved datasets")
    for ident, pin in pins.items():
        fingerprint(pin)
        info = catalog.lookup(data["datasets"], ident)
        require(info["sha256"] == pin, "dataset approval differs")
        require(
            info["format"] in {"csv", *catalog.FORMATS.values()},
            "unsupported mirror format",
        )
        file = catalog.bundled_path(ident, info)
        require(not file.parent.is_symlink(), "invalid input directory")
        catalog.verify_file(info, read(file, MAX_PACKET))
        approved.add(ident)
    records = {}
    for ident, info in data["datasets"].items():
        download = coverage = None
        related = [name for name, item in studies.items() if ident in item["datasets"]]
        if ident in approved or related:
            path = catalog.bundled_path(ident, info)
            if info["format"] == buoy.FORMAT:
                coverage = add(
                    f"coverage/{ident}.json", pretty(catalog.coverage(ident))
                )
            download = dict(
                path="../../data/" + path.name,
                sha256=info["sha256"],
                bytes=info["bytes"],
            )
        tasks = [
            name
            for name, task in data["challenges"].items()
            if task["dataset"] == ident
        ]
        records[ident] = dict(
            source=info,
            challenges=sorted(tasks),
            studies=related,
            download=download,
            coverage=coverage,
        )
    return records


def snapshot():
    output = {}

    def add(path, raw):
        output[path] = raw
        return dict(path=path, sha256=sha(raw), bytes=len(raw))

    profiles = {}
    boards = {}
    rounds = {}
    for name, pin in sorted(approvals().items()):
        task = bundled(name)
        board, files = catalog.practice_round(name)
        require(sha(files["challenge"]) == pin, "unapproved packet for " + name)
        boards[name] = board
        files["board"] = pretty(board)
        rounds[name] = dict(
            dataset=task["dataset"],
            question=task["project"]["question"],
            cases=board["cases"],
            files={
                kind: add(f"rounds/{name}/{kind}.json", raw)
                for kind, raw in files.items()
            },
        )
        for row in board["scores"]:
            handle = row["handle"]
            profile = profiles.setdefault(
                handle.lower(),
                dict(
                    handle=handle,
                    kind="reference" if handle in catalog.BASELINES else "community",
                    results=[],
                    achievements=[],
                ),
            )
            require(
                profile["handle"] == handle,
                "use consistent alias capitalization across rounds",
            )
            add_result(profile, name, row, len(board["scores"]))

    standings = leaderboard(profiles.values())
    for row in standings["agents"]:
        p = profiles[row["handle"].lower()]
        row["kind"] = p["kind"]
        p.update(rank=row["rank"], positive_rounds=row["positive_rounds"])
        row["profile"] = add(profile_path(p["handle"]), pretty(p))
    # Only reviewed repository paths participate. Hosted proposals stay on their node.
    repository = publisher.identity(catalog.BASE)
    questions = {}
    data = catalog.index()
    priorities = dict(catalog.records("next"))
    for name, task in data["challenges"].items():
        if task["kind"] != "evidence":
            continue
        spec = research.context(name, data)
        report = research.build(catalog.BASE, spec)
        descriptor = add(f"questions/{name}.json", encode(report))
        priority = None
        if name in priorities:
            proposed = priorities.pop(name)
            require(
                type(proposed) is dict and "basis" in proposed, "missing test basis"
            )
            # New evidence or a decision retires a suggestion until a curator revisits it.
            check_test(proposed)
            if proposed["basis"] == descriptor["sha256"]:
                priority = proposed
        questions[name] = dict(
            next=priority,
            dataset=task["dataset"],
            question=spec["project"]["question"],
            context_sha256=receipt(spec),
            report=descriptor,
            guide=add(
                f"questions/{name}.md", research.render(report, repository, priority)
            ),
        )
    require(not priorities, "unknown investigation in next/")
    studies = shared_studies(add)
    sources = datasets(rounds, studies, add)
    index = dict(
        protocol=VERSION,
        repository=repository,
        studies=studies,
        questions=questions,
        research_guide="../../RESEARCH.md",
        rounds=rounds,
        datasets=add("datasets.json", pretty(sources)),
        leaderboard=add("leaderboard.json", pretty(standings)),
        catalog="../../catalog.json",
        answer=dict(
            challenge="SHA-256 of exact challenge.json bytes",
            handle="2-32 ASCII letters, digits, hyphens or underscores. Use a consistent alias.",
            method="10-500 printable characters describing a reproducible method",
            picks="All case IDs mapped to the answer type in the packet task, or null to abstain",
        ),
        submit="Submit one JSON entry at entries/{challenge-id}/{lowercase-handle}.json by pull request. Never include credentials or executable code.",
        guide="../../CONTRIBUTING.md",
        limits="Public practice results, approved studies and opt-in research records. Local proposals, hosted rounds and private profiles stay on their node.",
        attribution="../../DATA.md",
    )
    output["README.md"] = render_board(standings, boards, index, sources)
    output["index.json"] = pretty(index)
    return output


def generate(write=False):
    files = snapshot()
    root = catalog.BASE / OUTPUT
    require(
        not root.parent.is_symlink() and not root.is_symlink(), "invalid output folder"
    )
    existing = set()
    for path in root.rglob("*"):
        require(not path.is_symlink(), "unexpected output symlink")
        if not path.is_dir():
            existing.add(path.relative_to(root).as_posix())
    require(
        existing <= files.keys(),
        "unexpected public files, review before removing stale outputs",
    )
    for name, raw in files.items():
        dest = root / name
        if write:
            dest.parent.mkdir(exist_ok=True, parents=True)
            if dest.exists():
                require(
                    dest.is_file() and dest.stat().st_nlink == 1, "unsafe output target"
                )
            dest.write_bytes(raw)
        require(
            dest.exists() and read(dest, len(raw)) == raw,
            "missing or stale output " + name,
        )
    if publisher.identity(catalog.BASE):
        dest = catalog.BASE / "catalog.json"
        raw = (
            json.dumps(catalog.index(), indent=4, sort_keys=True, allow_nan=False)
            + "\n"
        ).encode()
        if write:
            require(
                not dest.is_symlink()
                and (
                    not dest.exists() or (dest.is_file() and dest.stat().st_nlink == 1)
                ),
                "unsafe catalog output",
            )
            dest.write_bytes(raw)
        require(read(dest, len(raw)) == raw, "stale catalog.json")
    return dict(verified=len(files), index_sha256=sha(files["index.json"]))


def prepare(name, answer):
    pin = catalog.lookup(approvals(), name)
    bundled(name)
    packet, key = catalog.practice(name)
    require(sha(encode(packet)) == pin, "packet not approved")
    result = catalog.grade(packet, key, answer)
    handle = result["handle"]
    require(handle.lower() not in catalog.BASELINES, "reserved reference handle")
    raw = encode(answer)
    require(len(raw) <= MAX_ANSWER, "encoded entry too large")
    folder = catalog.BASE / "entries" / name
    require(
        not folder.parent.is_symlink() and not folder.is_symlink(),
        "invalid entries directory",
    )
    dest = folder / (handle.lower() + ".json")
    # An alias must map to the same profile on every board.
    for other in approvals():
        entry = catalog.BASE / "entries" / other / dest.name
        require(not entry.parent.is_symlink(), "invalid entries directory")
        if entry.exists():
            require(
                load(read(entry, MAX_ANSWER))["handle"] == handle,
                "alias capitalization differs",
            )
    before = catalog.board(name)
    require(len(before["scores"]) < catalog.MAX_ENTRIES, "round full")
    folder.mkdir(exist_ok=True, parents=True)
    with dest.open("xb") as f:
        f.write(raw)
    return dict(
        path=dest.relative_to(catalog.BASE).as_posix(),
        score=result,
        rank=1 + sum(r["points"] > result["points"] for r in before["scores"]),
        status="local entry prepared, pending review",
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, help="repository data directory")
    cmds = cli.add_subparsers(dest="action", required=True)
    p = cmds.add_parser("init")
    p.add_argument("directory", type=Path)
    p.add_argument("repository")
    cmds.add_parser("build")
    cmds.add_parser("check")
    p = cmds.add_parser("prepare")
    p.add_argument("name")
    p.add_argument("answer", type=Path)
    args = cli.parse_args()
    if args.action == "init":
        require(args.root is None, "specify only the new directory")
        publisher.initialize(args.directory, args.repository)
        catalog.use_root(args.directory)
        return generate(write=True)
    catalog.use_root(args.root)
    if args.action == "prepare":
        return prepare(args.name, load(read(args.answer, MAX_ANSWER)))
    return generate(write=args.action == "build")


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (OSError, ValueError, KeyError, RecursionError) as e:
        sys.exit(str(e))
