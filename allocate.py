"""Select an exact small portfolio against local priorities and verified releases."""

import argparse
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

import follow
import network
import public_client as client
import repeat
import research
import watch
from roundcheck import encode, fields, fingerprint, read, receipt, text
from verify import load, require

RESOURCES = (
    "review_minutes",
    "instrument_minutes",
    "gpu_seconds",
    "tokens",
    "cpu_seconds",
    "bytes",
)
MAX_CHOICES = 16


def costs(row):
    fields(row, set(RESOURCES))
    for n in row.values():
        require(
            type(n) is int and 0 <= n <= 10**15,
            "use nonnegative integer resource amounts",
        )


def validate_options(budget, skills, options):
    costs(budget)
    require(
        type(skills) is list and len(skills) <= 64,
        "expected a list of available skills",
    )
    for key in skills:
        network.identifier(key)
    require(
        type(options) is dict and 1 <= len(options) <= MAX_CHOICES,
        "choose 1 to 16 options",
    )
    for name, option in options.items():
        network.identifier(name)
        fields(
            option, {"decision", "why", "value", "chance_percent", "cost", "targets"}
        )
        network.identifier(option["decision"])
        text(option["why"], 10)
        chance = option["chance_percent"]
        fields(chance, {"low", "estimate", "high"})
        require(
            type(option["value"]) is int
            and 1 <= option["value"] <= 10**6
            and all(type(x) is int for x in chance.values())
            and 0 <= chance["low"] <= chance["estimate"] <= chance["high"] <= 100,
            "set positive value and ordered integer chances from 0 to 100",
        )
        costs(option["cost"])
        targets = option["targets"]
        require(
            type(targets) is list and 1 <= len(targets) <= 8,
            "use one to eight targets per option",
        )


def validate(policy):
    fields(policy, {"protocol", "budget", "skills", "options"})
    require(
        policy["protocol"] == "science-engine/priorities-1", "unsupported priorities"
    )
    options = policy["options"]
    validate_options(policy["budget"], policy["skills"], options)
    repos = set()
    for option in options.values():
        pins = set()
        for row in option["targets"]:
            expected = {"repo", "kind", "id", "sha256"}
            if type(row) is dict and row.get("kind") in ("work", "repeat"):
                expected.add("report")
                fingerprint(row.get("report"))
            fields(row, expected)
            repos.add(client.repo_name(row["repo"]))
            network.identifier(row["id"])
            require(
                row["kind"] in ("work", "next", "series", "repeat", "review"),
                "unsupported target kind",
            )
            fingerprint(row["sha256"])
            require(row["sha256"] not in pins, "duplicate target in option")
            pins.add(row["sha256"])
    require(len(repos) <= network.MAX_SOURCES, "too many publishers")
    return sorted(repos)


def resolve(api, key, item):
    """Check the actual report, never just the title from discovery."""
    kind, name, pin = key
    target = dict(repo=api.repo, kind=kind, id=name, sha256=pin, index=api.head)
    archive = 0
    if kind == "next":
        delta = follow.compare(api, api, "question", name)
        task = delta["next_test"]
        require(task and receipt(task) == pin, "changed proposal")
        target.update(skill=task["skill"], test=task)
        if item.get("packet_sha256"):
            archive = item["archive_bytes"]
            target.update(archive_bytes=archive, packet_sha256=item["packet_sha256"])
    elif kind == "review":
        packet = api.review(name, expected=pin)
        research.replay(load(api.question(name)))
        archive = packet["archive_bytes"]
        target.update(
            skill=packet["request"]["skill"],
            request=packet["request"],
            archive_bytes=archive,
        )
    elif kind == "repeat":
        task, _, _ = repeat.open_task(api, name, pin)
        _, review = repeat.evidence(api, task)
        archive = item["input_bytes"]
        target.update(
            skill=task["skill"],
            question=task["question"],
            proposal=task["proposal"],
            review=review,
            report=item["report"],
            archive_bytes=archive,
        )
    elif kind == "work":
        delta = follow.compare(api, api, "work", name)
        station = item["dataset"]
        info = api.index["work"][name]
        report = load(api.work(name))
        src = report["manifest"]["archives"][station]
        feed = load(api.datasets())[station]
        require(
            encode(src) == encode(feed["source"]) and feed["download"] is not None,
            "work input changed",
        )
        archive = feed["download"]["bytes"]
        tasks = [k for k in info["open"] if k.startswith(station + ".")]
        require(len(tasks) == item["open"] and tasks, "work retired")
        target.update(
            skill="wave-clock",
            study=delta["study"],
            station=station,
            tasks=tasks,
            report=info["report"]["sha256"],
            archive=src["sha256"],
            archive_bytes=archive,
        )
    else:
        meta = watch.sensor(api, name)
        require(meta["series"] == pin, "series changed")
        archive = item["input_bytes"]
        require(archive is not None, "archive unavailable")
        target.update(
            skill="time-series", samples=meta["samples"], archive_bytes=archive
        )
    return target, archive


def consider(available, skipped, name, option, tasks, cost, skills, limits, **extra):
    missing = sorted({task["skill"] for task in tasks} - set(skills))
    over = {k: cost[k] - limits[k] for k in limits if cost[k] > limits[k]}
    if missing:
        skipped[name] = dict(reason="missing_skills", skills=missing)
    elif over:
        skipped[name] = dict(reason="over_budget", shortfall=over)
    elif option["chance_percent"]["high"] == 0:
        skipped[name] = dict(reason="zero_expected_gain")
    else:
        available[name] = dict(
            decision=option["decision"],
            cost=cost,
            why=option["why"],
            forecast={
                k: option["value"] * chance
                for k, chance in option["chance_percent"].items()
            },
            targets=tasks,
            **extra,
        )


def candidates(db, policy, budget, targets=None):
    repos = validate(policy)
    if targets is None:
        targets = {repo: {} for repo in repos}
    require(
        set(repos) == targets.keys(), "choose exactly the publishers in this policy"
    )
    readers = {}
    for repo in repos:
        api = watch.Reader(db, repo, budget, **targets[repo])
        items = {
            (kind, item["id"], pin): item for kind, pin, item in network.inventory(api)
        }
        readers[repo] = (api, items)
    available = {}
    skipped = {}
    checked = {}
    for name, option in sorted(policy["options"].items()):
        tasks = []
        cost = option["cost"].copy()
        for row in option["targets"]:
            repo = row["repo"]
            key = row["kind"], row["id"], row["sha256"]
            api, items = readers[repo]
            if key not in items or (
                "report" in row and row["report"] != items[key]["report"]
            ):
                skipped[name] = dict(reason="retired_or_changed", target=row)
                break
            window = items[key].get("review_window")
            if window and not client.accepting(window):
                skipped[name] = dict(reason="review_window_closed", target=row)
                break
            if (repo, key) not in checked:
                checked[repo, key] = resolve(api, key, items[key])
            task, archive = checked[repo, key]
            tasks.append(task)
            cost["bytes"] += archive
        else:
            consider(
                available,
                skipped,
                name,
                option,
                tasks,
                cost,
                policy["skills"],
                policy["budget"],
            )
    return available, skipped


def optimize(options, limits):
    """Enumerate feasible sets once. Track the best set that includes each option."""
    require(len(options) <= MAX_CHOICES, "too many options")
    resources = RESOURCES + tuple(k for k in limits if k not in RESOURCES)
    names = sorted(options)
    best = None
    forced = {}
    rows = []
    for name in names:
        choice = options[name]
        rows.append(
            (
                choice["gain_hundredths"],
                tuple(choice["cost"][k] for k in resources),
                {
                    ("decision", choice["decision"]),
                    *(("target", t["sha256"]) for t in choice["targets"]),
                },
                choice.get("downloads", {}),
            )
        )
    caps = tuple(limits[k] for k in resources)

    def visit(start, chosen, used, spent, gain, fetched):
        nonlocal best
        rank = (-gain, spent, chosen)
        if best is None or rank < best:
            best = rank
        for name in chosen:
            if name not in forced or rank < forced[name]:
                forced[name] = rank
        for index in range(start, len(rows)):
            value, amounts, claims, downloads = rows[index]
            if used & claims:
                continue
            total = tuple(a + b for a, b in zip(spent, amounts))
            # Each session option is priced on its own. Deduct objects already
            # included by earlier options exactly once per repeated charge.
            if downloads:
                shared = fetched.intersection(downloads)
                if shared:
                    saved = sum(downloads[d] for d in shared)
                    discount = dict(
                        bytes=saved, response_bytes=saved, reads=len(shared)
                    )
                    total = tuple(
                        n - discount.get(k, 0) for k, n in zip(resources, total)
                    )
            if all(n <= cap for n, cap in zip(total, caps)):
                visit(
                    index + 1,
                    chosen + (names[index],),
                    used | claims,
                    total,
                    gain + value,
                    fetched.union(downloads) if downloads else fetched,
                )

    visit(0, (), set(), (0,) * len(caps), 0, set())
    score, spend, chosen = best
    rejected = {
        name: dict(
            reason="alternative_portfolio",
            best_if_included=list(alt[2]),
            loss_hundredths=alt[0] - score,
        )
        for name, alt in forced.items()
        if name not in chosen
    }
    return dict(
        selected={k: options[k] for k in chosen},
        expected_gain_hundredths=-score,
        planned=dict(zip(resources, spend)),
        remaining={k: limits[k] - v for k, v in zip(resources, spend)},
        skipped=rejected,
    )


def assess(choices, limits):
    """Bound regret of the chosen set when each success chance can vary freely."""

    def score(name, key):
        return choices[name]["forecast"][key]

    def solve(values):
        return optimize(
            {k: dict(choices[k], gain_hundredths=v) for k, v in values.items() if v},
            limits,
        )

    estimates = {k: score(k, "estimate") for k in choices}
    result = solve(estimates)
    for k, v in estimates.items():
        if not v:
            result["skipped"][k] = dict(reason="zero_estimate")
    # The terms common to any rival set and our selection cancel exactly.
    selected = result["selected"]
    adverse = {k: score(k, "low" if k in selected else "high") for k in choices}
    rival = solve(adverse)
    retained = sum(adverse[k] for k in selected)
    loss = rival["expected_gain_hundredths"] - retained
    result["sensitivity"] = dict(
        max_regret_hundredths=loss,
        selected_at_low_hundredths=retained,
        best_at_adverse_hundredths=rival["expected_gain_hundredths"],
        alternative=sorted(rival["selected"]) if loss else [],
    )
    return result


def plan(policy, budget, targets=None):
    with closing(sqlite3.connect(":memory:")) as db:
        watch.setup(db)
        choices, skipped = candidates(db, policy, budget, targets)
    result = assess(choices, policy["budget"])
    result["skipped"].update(skipped)
    body = dict(
        protocol="science-engine/allocation-1", priorities=receipt(policy), **result
    )
    return dict(
        plan=body,
        receipt=receipt(body),
        metadata=dict(reads=budget.reads, bytes_charged=budget.charged),
    )


def reserve(result, expected, folder, cycle):
    """Create at most one local allocation per named cycle, including concurrent callers."""
    fingerprint(expected)
    network.identifier(cycle)
    require(
        result["receipt"] == expected == receipt(result["plan"]),
        "plan changed, inspect a new plan",
    )
    require(result["plan"]["selected"], "nothing to allocate")
    require(not folder.is_symlink(), "invalid allocation directory")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = folder / (cycle + ".json")
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(encode(dict(cycle=cycle, **result)))
            f.flush()
            os.fsync(f.fileno())
            os.link(temp, dest)
        except FileExistsError:
            raise ValueError("allocation cycle already reserved") from None
        finally:
            temp.unlink(missing_ok=True)
    return dict(
        reserved=cycle, receipt=expected, selected=sorted(result["plan"]["selected"])
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("policy", type=Path)
    watch.source_options(cli)
    cli.add_argument("--reserve", metavar="CYCLE")
    cli.add_argument("--expect", metavar="PLAN_RECEIPT")
    cli.add_argument("--folder", type=Path, default=Path("state/allocations"))
    args = cli.parse_args()
    require(
        (args.reserve is None) == (args.expect is None), "use --reserve with --expect"
    )
    result = plan(
        load(read(args.policy, 65536)),
        watch.Budget(args.max_bytes, args.max_reads),
        watch.target_options(args),
    )
    if args.reserve is not None:
        return reserve(result, args.expect, args.folder, args.reserve)
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2, sort_keys=True, allow_nan=False))
    except (*network.ERRORS, sqlite3.Error) as exc:
        sys.exit(str(exc))
