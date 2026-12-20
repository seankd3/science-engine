"""Explain how a project used evidence to choose a test. No scientific ruling."""

import argparse
import http.client
import sys
from pathlib import Path

import public_client as client
import research
from roundcheck import (
    MAX_PACKET,
    alias,
    encode,
    fields,
    fingerprint,
    read,
    receipt,
    text,
)
from verify import load, require

PROTOCOL = "science-engine/use-1"


def permissions(base):
    path = base / "public_research.json"
    if not path.exists() and not path.is_symlink():
        return {}
    entries = load(read(path, MAX_PACKET))
    require(type(entries) is dict, "expected profile permissions by question")
    return entries


def build(base, report, opted_in):
    name = report["context"]["id"]
    records = {}
    remaining = MAX_PACKET
    for file in research.folder(base, "uses", name).glob("*.json"):
        require(len(records) < 256, "too many uses for one question")
        raw = read(file, remaining)
        remaining -= len(raw)
        records[file.stem] = load(raw)
    data = dict(
        protocol=PROTOCOL, report=receipt(report), uses=records, profiles=opted_in
    )
    check(report, data)
    return data


def check(report, data):
    """Reconstruct each test's exact evidence from retained proposals and decisions."""
    fields(data, {"protocol", "report", "uses", "profiles"})
    require(
        data["protocol"] == PROTOCOL and data["report"] == receipt(report),
        "wrong research history",
    )
    uses, profiles = data["uses"], data["profiles"]
    require(type(uses) is dict and type(profiles) is list, "invalid use history")
    require(len(encode(data)) <= MAX_PACKET, "use history too large")
    proposals = report["proposals"]
    for token in profiles:
        fingerprint(token)
        require(token in proposals, "unknown profile receipt")
    require(
        profiles == sorted(set(profiles)), "sort profile receipts and remove duplicates"
    )
    # Bound the cost of reconstructing many historical versions from a small file.
    require(
        len(uses) <= 256 and len(uses) * len(encode(report)) <= 64 * 1024**2,
        "too much history for a single question",
    )
    tests = set()
    for key, item in uses.items():
        fields(item, {"test", "proposals", "decisions", "reasons"})
        require(key == receipt(item), "use receipt differs")
        task = client.check_test(item["test"])
        test_id = receipt(task)
        require(test_id not in tests, "test already attributed")
        tests.add(test_id)
        tokens, count = item["proposals"], item["decisions"]
        require(
            type(tokens) is list
            and type(count) is int
            and 0 <= count <= len(report["decisions"]),
            "invalid historical selection",
        )
        for token in tokens:
            fingerprint(token)
            require(token in proposals, "historical proposal missing")
        require(tokens == sorted(set(tokens)), "invalid historical receipts")
        reasons = item["reasons"]
        require(
            type(reasons) is dict and reasons and reasons.keys() <= set(tokens),
            "cite evidence present at the time of the test",
        )
        for reason in reasons.values():
            text(reason, 10)
        past = dict(
            context=report["context"],
            proposals={k: proposals[k] for k in tokens},
            decisions=report["decisions"][:count],
        )
        past["summary"] = research.summarize(
            past["context"], past["proposals"], past["decisions"]
        )
        require(
            receipt(past) == task["basis"], "test basis differs from retained evidence"
        )


def record(base, spec, citations):
    """A steward records a rationale against an existing, current recommendation."""
    report = research.build(base, spec)
    name = spec["id"]
    path = base / "next" / (name + ".json")
    require(not path.parent.is_symlink(), "invalid next directory")
    task = client.check_test(load(read(path, MAX_PACKET)), receipt(report))
    reasons = dict(citations)
    require(len(reasons) == len(citations), "duplicate citation")
    item = dict(
        test=task,
        proposals=sorted(report["proposals"]),
        decisions=len(report["decisions"]),
        reasons=reasons,
    )
    key = receipt(item)
    data = build(base, report, permissions(base).get(name, []))
    require(key not in data["uses"], "use already recorded")
    data["uses"][key] = item
    check(report, data)
    root = research.folder(base, "uses", name)
    root.mkdir(parents=True, exist_ok=True)
    dest = root / (key + ".json")
    with dest.open("xb") as f:
        f.write(encode(item))
    return dict(path=dest.relative_to(base).as_posix(), receipt=key)


def derive(report, data, priority):
    """Generate the per-receipt view. A changed report retires its recommendation."""
    if priority is not None:
        client.check_test(priority, receipt(report))
    # Show smaller evidence histories first. Filesystem order differs across clones.
    links = {}

    def basis_order(key):
        use = data["uses"][key]
        return len(use["proposals"]), use["decisions"], key

    for key in sorted(data["uses"], key=basis_order):
        item = data["uses"][key]
        for token, reason in item["reasons"].items():
            links.setdefault(token, {})[key] = dict(
                title=item["test"]["title"],
                reason=reason,
                current_test=item["test"] == priority,
            )
    replies = {}
    for token, item in report["proposals"].items():
        rel = item["relation"]
        if rel:
            replies.setdefault(rel["receipt"], {})[token] = rel["kind"]
    return {
        token: dict(
            review=review, uses=links.get(token, {}), responses=replies.get(token, {})
        )
        for token, review in report["summary"]["latest"].items()
    }


def profiles(report, data, view):
    result = {}
    for token in data["profiles"]:
        handle = report["proposals"][token]["proposal"]["handle"]
        result.setdefault(handle, {})[token] = view[token]
    return result


def read_view(api, name, report, handle=None):
    """Check the public extension separately so existing investigation receipts survive."""
    info = api.index["questions"][name]
    if "uses" in info:
        require(info["uses"]["bytes"] <= MAX_PACKET, "use history too large")
        data = load(api.checked(info["uses"], f"questions/{name}/uses.json"))
        check(report, data)
    else:
        data = dict(uses={}, profiles=[])
    view = derive(report, data, info.get("next"))
    if handle is not None:
        alias(handle)
        owners = profiles(report, data, view)
        mine = next((h for h in owners if h.lower() == handle.lower()), None)
        raw = api.profile(handle, missing_ok=True)
        profile = load(raw) if raw is not None else {}
        claimed = profile.get("research", {})
        require(
            (mine is None and name not in claimed)
            or (
                mine is not None
                and profile.get("handle") == mine
                and encode(claimed.get(name)) == encode(owners[mine])
            ),
            "profile differs from research history",
        )
        view = owners[mine] if mine is not None else {}
    return data["uses"], view


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="action", required=True)
    write = cmds.add_parser("record")
    write.add_argument("question")
    write.add_argument(
        "--cite", nargs=2, action="append", required=True, metavar=("RECEIPT", "REASON")
    )
    write.add_argument("--root", type=Path)
    show = cmds.add_parser("show")
    show.add_argument("question")
    show.add_argument("--handle")
    show.add_argument("--repo")
    show.add_argument("--ref", default="main")
    show.add_argument("--pin")
    show.add_argument("--mirror", type=Path)
    args = parser.parse_args()
    if args.action == "record":
        import catalog

        catalog.use_root(args.root)
        return record(
            catalog.BASE, research.context(args.question, catalog.index()), args.cite
        )
    api = client.Exchange(args.ref, args.pin, repo=args.repo, mirror=args.mirror)
    report = load(api.question(args.question))
    research.replay(report)
    require("uses" in api.index["questions"][args.question], "no published use history")
    _, view = read_view(api, args.question, report, args.handle)
    require(view or not args.handle, "no opted-in contributions for this alias")
    return dict(
        question=args.question,
        index=client.digest(api.raw),
        handle=args.handle,
        contributions=view,
        scope="Project attribution and review history only. No independent validation of scientific claims.",
    )


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(encode(main()))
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
