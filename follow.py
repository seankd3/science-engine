"""Compare a question or shared study across two selected snapshots. Read only."""

import argparse
import http.client
import json
import re
import sys
from collections import Counter

import influence
import public_client as client
import research
from roundcheck import alias, fingerprint, receipt
from verify import require


def additions(before, after):
    """Changing a decision is legitimate. Silently replacing evidence is not."""
    for key, old in before.items():
        require(
            key in after and receipt(old) == receipt(after[key]),
            "earlier evidence missing or changed",
        )
    return sorted(after.keys() - before.keys())


def proposal_changes(old, new, handle):
    prior = research.replay(old)
    current = research.replay(new, previous=prior["head"])
    require(
        receipt(old["context"]) == receipt(new["context"]), "question context changed"
    )
    added = additions(old["proposals"], new["proposals"])
    cut = len(old["decisions"])
    require(
        new["decisions"][:cut] == old["decisions"], "earlier review history changed"
    )
    changes = new["decisions"][cut:]
    proposals = new["proposals"]
    out = dict(
        new_proposals=added,
        decisions=changes,
        review_counts=dict(Counter(r["outcome"] for r in current["latest"].values())),
        decision_head=current["head"],
    )
    if handle:
        out["contributions"] = {
            key: current["latest"][key]
            for key, row in proposals.items()
            if row["proposal"]["handle"].lower() == handle.lower()
        }
    return out


def investigation(before, after, name, handle):
    old, new = [client.decode(api.question(name)) for api in (before, after)]
    tests = []
    for api in (before, after):
        item = api.index["questions"][name]
        task = item.get("next")
        tests.append(
            client.check_test(task, item["report"]["sha256"])
            if task is not None
            else None
        )
    changes = proposal_changes(old, new, handle)
    if any("uses" in api.index["questions"][name] for api in (before, after)):
        prior, previous = influence.read_view(before, name, old, handle)
        current, view = influence.read_view(after, name, new, handle)
        changes.update(
            new_uses=additions(prior, current),
            updated_contributions={
                k: v for k, v in view.items() if previous.get(k) != v
            },
            removed_profile_links=sorted(previous.keys() - view.keys())
            if handle
            else [],
        )
    return dict(
        question=new["context"]["project"]["question"],
        **changes,
        suggestion_changed=tests[0] != tests[1],
        next_test=tests[1],
        scope="Proposal receipts and review history replayed. Scientific sources and reviewer independence require separate checks.",
    )


def computation(before, after, name, handle):
    old, new = [client.decode(api.work(name)) for api in (before, after)]
    study = receipt(new["manifest"])
    require(receipt(old["manifest"]) == study, "different study plans")
    rows = new["results"]
    added = additions(old["results"], rows)
    for api, report in ((before, old), (after, new)):
        item = api.index["work"][name]
        require(
            item["tasks"] == len(item["open"]) + len(report["results"])
            and (item["summary"] is None) == bool(item["open"])
            and item["question"] == report["manifest"]["plan"]["question"],
            "inconsistent study status",
        )
    remaining = after.index["work"][name]["open"]
    out = dict(
        question=new["manifest"]["plan"]["question"],
        study=study,
        previous_tasks=len(old["results"]),
        published_tasks=len(rows),
        added_by_station=dict(Counter(key.split(".")[0] for key in added)),
        remaining_by_station=dict(Counter(key.split(".")[0] for key in remaining)),
        status="open" if remaining else "ready_for_full_replay",
        scope="Task receipts compared. Run volunteer.py verify for archive replay. No scientific conclusion follows from task counts.",
    )
    if handle:
        owned = {
            k: v["receipt"]
            for k, v in rows.items()
            if v["entry"]["handle"].lower() == handle.lower()
        }
        if owned:
            profile = client.decode(after.profile(handle))
            work = profile["work"][name]
            require(
                profile["handle"].lower() == handle.lower()
                and work["study"] == study
                and work["receipts"] == owned,
                "profile differs from published results",
            )
        out["new_profile_receipts"] = {k: owned[k] for k in added if k in owned}
        out["profile_tasks"] = len(owned)
    return out


def compare(before, after, kind, name, handle=None):
    if handle is not None:
        alias(handle)
    require(before.repo == after.repo, "compare one publisher at a time")
    publisher = client.repo_name(before.index["repository"])
    require(after.index["repository"] == publisher, "publisher changed")
    read = {"work": computation, "question": investigation}[kind]
    group = "questions" if kind == "question" else kind

    def basis(api):
        return dict(
            index=client.digest(api.raw),
            report=api.index[group][name]["report"]["sha256"],
        )

    return dict(
        protocol="science-engine/change-1",
        publisher=publisher,
        kind=kind,
        id=name,
        handle=handle,
        before=basis(before),
        after=basis(after),
        **read(before, after, name, handle),
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kind", choices=("question", "work"))
    cli.add_argument("name")
    cli.add_argument(
        "before", help="full commit ID or first local directory with --offline"
    )
    cli.add_argument(
        "after", help="full commit ID or second local directory with --offline"
    )
    source = cli.add_mutually_exclusive_group()
    source.add_argument("--repo", help="GitHub owner/repository")
    source.add_argument("--offline", action="store_true")
    cli.add_argument("--handle")
    cli.add_argument("--before-pin")
    cli.add_argument("--after-pin")
    args = cli.parse_args()
    for pin in (args.before_pin, args.after_pin):
        if pin is not None:
            fingerprint(pin)
    if not args.offline:
        require(
            all(re.fullmatch(r"[0-9a-f]{40}", r) for r in (args.before, args.after)),
            "choose two full commit IDs",
        )

    def snapshot(ref, pin):
        if args.offline:
            return client.Exchange(mirror=ref, pin=pin)
        return client.Exchange(repo=args.repo, ref=ref, pin=pin)

    result = compare(
        snapshot(args.before, args.before_pin),
        snapshot(args.after, args.after_pin),
        args.kind,
        args.name,
        args.handle,
    )
    if not args.offline:
        result["repository"] = args.repo or client.DEFAULT_REPO
        result["before"]["commit"] = args.before
        result["after"]["commit"] = args.after
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2, sort_keys=True, allow_nan=False))
    except (
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
        RecursionError,
        OverflowError,
        OSError,
        http.client.HTTPException,
    ) as exc:
        sys.exit(str(exc))
