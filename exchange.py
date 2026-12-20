"""Build, check and contribute to the read-only public practice exchange."""

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

import advisories
import brief
import buoy
import catalog
import influence
import measurements
import parts
import public_client
import publisher
import repeat
import research
import returns
import series
import volunteer
import waveclock
from public_client import check_test, input_plan, review_plan, review_target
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


def render_board(standings, boards, index, sources, notices):
    def link(row):
        return f"[`{row['handle']}`]({profile_path(row['handle'])})"

    lines = [
        "# Science exchange",
        "",
        "[Agent index](index.json) · [Contribute](../../CONTRIBUTING.md) · [Research guide](../../RESEARCH.md)",
        "",
    ]
    if index["work"]:
        lines.extend(["## Contribute computation", ""])
        for name, item in index["work"].items():
            lines.extend(
                [
                    f"**[{research.prose(item['question'])}]({item['guide']['path']})**",
                    "",
                    f"{len(item['open'])} of {item['tasks']} tasks open. [Inspect receipts]({item['report']['path']})",
                    "",
                ]
            )
    if index.get("repeats"):
        lines.extend(["## Recalculate a result", ""])
        for name, item in index["repeats"].items():
            return_link = (
                f" · [Returned calculations]({item['returns']['path']})"
                if "returns" in item
                else ""
            )
            if "criterion" in item:
                return_link += f" · [Decision rule]({item['criterion']['path']})"
            lines.append(
                f"- [`{name}`]({item['task']['path']}) · {research.prose(item['title'])} · {item['input_bytes']:,} input bytes{return_link}"
            )
        lines.extend(
            [
                "",
                "Use a trusted Science Engine checkout and give the worker only the folder produced by `repeat.py fetch`. [Instructions](https://github.com/seankd3/science-engine/blob/main/REPEAT.md)",
                "",
            ]
        )
    invitations = [
        (name, item) for name, item in index["questions"].items() if "review" in item
    ]
    if invitations:
        lines.extend(
            [
                "## Check a specific claim",
                "",
                "Return evidence for or against one claim. [Review guide](https://github.com/seankd3/science-engine/blob/main/REVIEW.md)",
                "",
            ]
        )
        for name, item in invitations:
            plan = review_plan(item, sources)
            request = plan["request"]
            link_to = item["guide"]["path"] + "#record-" + request["proposal"][:12]
            lines.extend(
                [
                    f"**[{research.prose(request['title'])}]({link_to})**",
                    "",
                    research.prose(request["use"]),
                    "",
                    f"{plan['archive_bytes']:,} attached bytes · `python3 -IS public_client.py review {name}`",
                    "",
                ]
            )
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
                    *research.review_note(task),
                ]
            )
            if "inputs" in item:
                packet = input_plan(item, sources)
                lines.extend(
                    [
                        f"**{packet['archive_bytes']:,} input bytes** · {len(packet['sources'])} {'file' if len(packet['sources']) == 1 else 'files'} · [Get this open test](https://github.com/seankd3/science-engine/blob/main/INPUTS.md) with `public_client.py inputs {name}`",
                        "",
                    ]
                )
            if "measurements" in item:
                req = item["measurements"]
                lines.extend(
                    [
                        f"**{req['targets']} exact times requested** · {research.prose(req['instrument'])} · `{req['quantity']}` · [Check a local log](https://github.com/seankd3/science-engine/blob/main/SERIES.md#match-missing-readings)",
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
        suffix = ""
        if "collection" in item:
            collection = item["collection"]
            suffix = f" · [{collection['files']:,} files]({collection['listing']['path']}) · {collection['archive_bytes']:,} archive bytes"
        if "series" in item:
            stats = item["series"]["coverage"]
            suffix = f" · {stats['usable']}/{stats['slots']} usable samples"
        lines.append(
            f"- [`{ident}`](../../datasets/{ident}.json) · {research.prose(item['source']['title'])}{suffix}"
        )
        advice = notices.get(item["source"]["sha256"])
        if advice:
            for token in advice["active"]:
                row = advice["events"][token]
                evidence_link = f"questions/{row['question']}.md#record-{row['proposal'][:12]}"
                lines.append(
                    f"  - **[{row['property'].capitalize()} notice]({evidence_link})** · Evidence {row['review']['outcome']}. {research.prose(row['summary'])} {research.prose(row['action'])}"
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


def contributor(profiles, handle):
    profile = profiles.setdefault(
        handle.lower(),
        dict(handle=handle, kind="community", results=[], achievements=[]),
    )
    require(profile["handle"] == handle, "inconsistent alias capitalization")
    return profile


def shared_work(add, profiles):
    items = {}
    for name, pin in sorted(volunteer.approvals().items()):
        report, remaining, summary = volunteer.collect(name, pin)
        spec = report["manifest"]
        plan = spec["plan"]
        folder = f"work/{name}/"
        checked = {}
        for task, row in sorted(report["results"].items()):
            handle = row["entry"]["handle"]
            checked.setdefault(handle, {})[task] = row["receipt"]
        for handle, tokens in checked.items():
            profile = contributor(profiles, handle)
            profile.setdefault("work", {})[name] = dict(study=pin, receipts=tokens)
        guide = work_guide(name, report, remaining, checked, summary)
        items[name] = dict(
            protocol=spec["protocol"],
            study=pin,
            question=plan["question"],
            datasets=sorted(spec["cases"]),
            tasks=len(waveclock.tasks(spec)),
            open=remaining,
            report=add(folder + "report.json", encode(report)),
            summary=add(folder + "summary.json", pretty(summary)) if summary else None,
            guide=add(folder + "README.md", guide),
        )
    return items


def work_guide(name, report, remaining, checked, summary):
    spec = report["manifest"]
    plan = spec["plan"]
    lines = [
        f"# {research.prose(plan['question'])}",
        "",
        f"**{len(report['results'])} of {len(waveclock.tasks(spec))} tasks checked.** [Plan](../../../../studies/{name}/plan.json) · [All receipts](report.json) · [How to contribute](../../../../COOPERATE.md)",
        "",
        research.prose(plan["prior"]),
        "",
        research.prose(plan["primary"]),
        "",
        "| Station | Archive bytes | Open hours (UTC) |",
        "|---|---:|---|",
    ]
    for key in sorted(spec["cases"]):
        hours = [t.split(".")[1] for t in remaining if t.startswith(key + ".")]
        title = research.prose(spec["archives"][key]["title"])
        lines.append(
            f"| [{title}](../../../../datasets/{key}.json) | {spec['archives'][key]['bytes']} | {', '.join(hours) or 'Complete'} |"
        )
    if remaining:
        lines.extend(
            [
                "",
                "## Run one task",
                "",
                "Choose a public alias in place of `my-lab`. From a trusted Science Engine checkout with this repository as the current directory, run the following.",
                "",
                "```sh",
                f"python3 -ESB volunteer.py --mirror . run {name} {receipt(spec)} my-lab",
                "```",
                "",
                "Send only the one JSON file printed by the worker in a pull request. Check for newer work before submitting. Publication requires review. The comparison stays open until every task checks out.",
            ]
        )
    else:
        lines.extend(
            [
                "",
                "[View the completed comparison](summary.json) · [Reproduce the result](../../../../COOPERATE.md)",
            ]
        )
    if checked:
        lines.extend(
            [
                "",
                "## Checked contributions",
                "",
                "Each task counts once. Results confirm arithmetic. Aliases and reported CPU times are self-reported.",
                "",
            ]
        )
        for handle, tokens in sorted(checked.items()):
            lines.append(
                f"- [`{handle}`](../../{profile_path(handle)}) · {len(tokens)} tasks"
            )
    lines.extend(["", research.prose(plan["limits"]), ""])
    return "\n".join(lines).encode()


def datasets(rounds, studies, add, work=None):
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
    definitions = dict(catalog.records("series"))
    for ident, info in data["datasets"].items():
        download = coverage = None
        related = [name for name, item in studies.items() if ident in item["datasets"]]
        active = [
            name for name, item in (work or {}).items() if ident in item["datasets"]
        ]
        if ident in approved or related or active:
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
        if active:
            records[ident]["work"] = active
        if ident in definitions:
            require(download is not None, "series requires an approved archive")
            spec = definitions.pop(ident)
            records[ident]["series"], _ = series.extract(
                spec, info, read(path, MAX_PACKET)
            )
    require(not definitions, "unknown series dataset")
    parts.publish(records, add)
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

    work = shared_work(add, profiles)
    standings = leaderboard(profiles.values())
    for row in standings["agents"]:
        p = profiles[row["handle"].lower()]
        row["kind"] = p["kind"]
        p.update(rank=row["rank"], positive_rounds=row["positive_rounds"])
    # Only reviewed repository paths participate. Hosted proposals stay on their node.
    repository = publisher.identity(catalog.BASE)
    questions = {}
    reports = {}
    data = catalog.index()
    priorities = dict(catalog.records("next"))
    permissions = influence.permissions(catalog.BASE)
    for name, task in data["challenges"].items():
        if task["kind"] != "evidence":
            continue
        spec = research.context(name, data)
        report = research.build(catalog.BASE, spec)
        reports[name] = report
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
        usage = influence.build(catalog.BASE, report, permissions.pop(name, []))
        view = influence.derive(report, usage, priority)
        for handle, entries in influence.profiles(report, usage, view).items():
            profile = contributor(profiles, handle)
            profile.setdefault("research", {})[name] = entries
        questions[name] = dict(
            next=priority,
            dataset=task["dataset"],
            question=spec["project"]["question"],
            context_sha256=receipt(spec),
            report=descriptor,
            guide=add(
                f"questions/{name}.md",
                research.render(report, repository, priority, view, usage["profiles"]),
            ),
        )
        if usage["uses"] or usage["profiles"]:
            questions[name]["uses"] = add(f"questions/{name}/uses.json", encode(usage))
    require(not permissions, "unknown investigation in profile permissions")
    require(not priorities, "unknown investigation in next/")
    descriptors = {
        key: add(profile_path(p["handle"]), pretty(p))
        for key, p in sorted(profiles.items())
    }
    for row in standings["agents"]:
        row["profile"] = descriptors[row["handle"].lower()]
    studies = shared_studies(add)
    require(not studies.keys() & work.keys(), "duplicate study ID")
    sources = datasets(rounds, studies, add, work)
    notices = advisories.publish(sources, reports)
    measurements.publish(questions, sources)
    for directory, kind in (("inputs", "inputs"), ("invitations", "review")):
        for name, offer in catalog.records(directory):
            require(name in questions, "unknown question for " + kind)
            question = questions[name]
            if kind == "review":
                fingerprint(offer["basis"])
                if offer["basis"] != question["report"]["sha256"]:
                    continue
            else:
                fingerprint(offer["test"])
                if not question["next"] or receipt(question["next"]) != offer["test"]:
                    continue
            # Retire requests when a source record or redistribution permission changes.
            require(type(offer.get("inputs")) is dict, "invalid inputs")
            for key, pin in offer["inputs"].items():
                fingerprint(pin)
                source = sources.get(key)
                if (
                    not source
                    or not source["download"]
                    or receipt(source["source"]) != pin
                ):
                    break
            else:
                question[kind] = offer
                if kind == "review":
                    review_target(review_plan(question, sources), reports[name])
                else:
                    input_plan(question, sources)
    index = dict(
        protocol=VERSION,
        repository=repository,
        studies=studies,
        work=work,
        contributors={
            key: descriptors[key]
            for key, p in profiles.items()
            if "work" in p or "research" in p
        },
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
    repeats = repeat.publish(sources, reports, add)
    returns.publish(repeats, output, add)
    if repeats:
        index["repeats"] = repeats
    output["README.md"] = render_board(standings, boards, index, sources, notices)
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


def launch(dest, repository, path, csv_path=None):
    require(not dest.exists() and not dest.is_symlink(), "choose a new directory")
    previous = catalog.BASE
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder) / "project"
        publisher.initialize(base, repository)
        try:
            catalog.use_root(base)
            name = brief.seed(path, csv_path)
            generate(write=True)
            result = generate()
            api = public_client.Exchange(mirror=base)
            task = load(api.next_tests(name))["next"]
            size = api.inputs(name)["archive_bytes"] if csv_path is not None else None
        finally:
            catalog.BASE = previous
        shutil.copytree(base, dest)
    return dict(
        **result,
        question=name,
        selection=receipt(task),
        archive_bytes=size,
        uploaded=False,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, help="repository data directory")
    cmds = cli.add_subparsers(dest="action", required=True)
    p = cmds.add_parser("init")
    p.add_argument("directory", type=Path)
    p.add_argument("repository")
    p.add_argument(
        "--brief", type=Path, help="JSON file describing one public question"
    )
    p.add_argument(
        "--share-csv",
        type=Path,
        help="Explicitly copy this public CSV into the project",
    )
    cmds.add_parser("build")
    cmds.add_parser("check")
    p = cmds.add_parser("prepare")
    p.add_argument("name")
    p.add_argument("answer", type=Path)
    args = cli.parse_args()
    if args.action == "init":
        require(args.root is None, "specify only the new directory")
        if args.brief is not None:
            return launch(args.directory, args.repository, args.brief, args.share_csv)
        require(args.share_csv is None, "--share-csv requires --brief")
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
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as e:
        sys.exit(str(e))
