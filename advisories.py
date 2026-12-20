"""Project statements about an exact file. Keep evidence, decisions and advice distinct."""

import catalog
import follow
import research
from roundcheck import MAX_ANSWER, encode, fields, fingerprint, receipt, text
from verify import load, require

PROPERTIES = (
    "interpretation",
    "timing",
    "values",
    "coverage",
    "calibration",
    "attribution",
)


def histories(feed):
    """Index one append-only history per distinct input, even when it has aliases."""
    by_hash = {}
    for name, item in feed.items():
        if "advisories" not in item:
            continue
        catalog.slug(name)
        source = catalog.dataset(item["source"])
        key = source["sha256"]
        fingerprint(key)
        rows = item["advisories"]
        require(key not in by_hash, "duplicate advisory history for one file")
        require(
            type(rows) is list
            and 1 <= len(rows) <= 64
            and len(encode(rows)) <= MAX_ANSWER,
            "invalid advisory history",
        )
        by_hash[key] = rows
    return by_hash


def replay(feed, rows, report_for):
    """Recompute the latest advice. A withdrawal is an event, never a deletion."""
    events, active, reports = {}, {}, {}
    for row in rows:
        fields(
            row,
            {
                "sha256",
                "question",
                "proposal",
                "property",
                "summary",
                "action",
                "status",
                "replaces",
            },
        )
        name = catalog.slug(row["question"])
        token = row["proposal"]
        fingerprint(token)
        text(row["summary"], 10)
        text(row["action"], 10)
        require(
            row["property"] in PROPERTIES and row["status"] in ("open", "withdrawn"),
            "invalid advisory",
        )
        if name not in reports:
            report = report_for(name)
            research.replay(report)
            spec = report["context"]
            source = catalog.dataset(feed[spec["dataset"]]["source"])
            require(
                spec["id"] == name and receipt(source) == spec["dataset_record_sha256"],
                "advisory evidence changed source",
            )
            reports[name] = report
        report = reports[name]
        source = feed[report["context"]["dataset"]]["source"]
        require(
            source["sha256"] == row["sha256"] and token in report["proposals"],
            "unlinked advisory evidence",
        )
        key, previous = receipt(row), row["replaces"]
        require(key not in events, "duplicate advisory")
        if previous is not None:
            fingerprint(previous)
            require(
                previous in active and active[previous]["property"] == row["property"],
                "replace a current advisory about the same property",
            )
            del active[previous]
        else:
            require(row["status"] == "open", "withdrawal requires a current advisory")
        latest = report["summary"]["latest"][token]
        decision = (
            report["decisions"][latest["decision"] - 1]
            if "decision" in latest
            else None
        )
        events[key] = dict(**row, review=latest, decision=decision)
        if row["status"] == "open":
            active[key] = events[key]
    return dict(events=events, active=sorted(active)), reports


def checked(feed, digest, rows, report_for):
    require(
        all(type(row) is dict and row.get("sha256") == digest for row in rows),
        "advisory file changed",
    )
    return replay(feed, rows, report_for)


def publish(feed, reports):
    for name, rows in catalog.records("advisories"):
        catalog.lookup(feed, name)["advisories"] = rows
    return {
        digest: checked(feed, digest, rows, reports.__getitem__)[0]
        for digest, rows in histories(feed).items()
    }


def evidence(api, feed, digest, rows):
    return checked(feed, digest, rows, lambda name: load(api._question(name, feed)))


def state(api, name):
    feed = load(api.datasets())
    source = catalog.dataset(feed[name]["source"])
    digest = source["sha256"]
    fingerprint(digest)
    rows = histories(feed).get(digest, [])
    advice, reports = evidence(api, feed, digest, rows)
    return dict(sha256=digest, **advice), reports


def changes(old, fresh, name, expected=None):
    after, reports = state(fresh, name)
    require(expected is None or expected == after["sha256"], "unexpected file revision")
    if old is None:
        before = dict(sha256=after["sha256"], events={}, active=[])
    else:
        before, prior = state(old, name)
        require(
            before["sha256"] == after["sha256"],
            "changed source bytes, follow the replacement separately",
        )
        require(
            list(after["events"])[: len(before["events"])] == list(before["events"]),
            "missing or rewritten advisory history",
        )
        for question, report in prior.items():
            follow.proposal_changes(report, reports[question], None)
    if before == after:
        return None
    added = list(after["events"])[len(before["events"]) :]
    reviews = [
        key
        for key, entry in before["events"].items()
        if entry["review"] != after["events"][key]["review"]
    ]
    summary = dict(
        sha256=after["sha256"],
        added=added,
        review_changes=reviews,
        active=after["active"],
    )
    return summary, dict(before=before if old else None, after=after)
