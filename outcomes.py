"""Follow a private agent plan to its exact published outputs and current decisions."""

import argparse
import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

import allocate
import influence
import network
import public_client
import research
import returns
import watch
from roundcheck import MAX_PACKET, encode, fields, fingerprint, read, receipt
from verify import load, require

PROTOCOL = "science-engine/outcomes-1"
COUNTERS = {"jobs": "jobs_left", "reads": "reads_left", "response_bytes": "bytes_left"}


def targets(plan):
    return {t["ticket"]: t for row in plan["selected"].values() for t in row["targets"]}


class Attempt:
    """Keep only an aggregate and output receipts for the most recent session plan."""

    def __init__(self, forecast, priorities):
        # Avoid sharing mutable plan objects with the caller.
        self.forecast = load(encode(forecast))
        self.priorities = load(encode(priorities))
        self.rows = {
            t: dict(calls=0, failures=0, output=None)
            for t in targets(self.forecast["plan"])
        }
        self.other = 0

    def record(self, ticket, action, *args):
        row = self.rows.get(ticket) if type(ticket) is str else None
        if row is None:
            self.other += 1
            return action(ticket, *args)
        row["calls"] += 1
        try:
            result = action(ticket, *args)
        except Exception:
            row["failures"] += 1
            raise
        # A staged packet still requires a return. Only a successful save or
        # checked built-in result can supply the receipt.
        origin = result.get("origin", {})
        token = result.get("receipt") or origin.get("audit")
        if "batch" in origin:
            (token,) = origin["batch"]["receipts"].values()
        if token:
            row["output"] = token
        return result

    def snapshot(self, status):
        return load(
            encode(
                dict(
                    protocol=PROTOCOL,
                    plan=self.forecast["plan"],
                    plan_receipt=self.forecast["receipt"],
                    priorities=self.priorities,
                    observed={
                        k: self.forecast[v] - status[v] for k, v in COUNTERS.items()
                    },
                    attempts=self.rows,
                    other_calls=self.other,
                )
            )
        )


def check(data):
    fields(
        data,
        {
            "protocol",
            "plan",
            "plan_receipt",
            "priorities",
            "observed",
            "attempts",
            "other_calls",
        },
    )
    plan = data["plan"]
    require(
        data["protocol"] == PROTOCOL
        and plan["protocol"] == "science-engine/session-plan-1"
        and data["plan_receipt"] == receipt(plan),
        "changed plan",
    )
    policy = data["priorities"]
    fields(policy, {"budget", "skills", "options"})
    allocate.validate_options(**policy)
    require(plan["priorities"] == receipt(policy), "changed priorities")
    fields(data["observed"], set(COUNTERS))
    require(
        all(
            type(n) is int and n >= 0
            for n in [data["other_calls"], *data["observed"].values()]
        ),
        "invalid session counters",
    )
    selected = targets(plan)
    tickets = set()
    decisions = set()
    jobs = set()
    for name, row in plan["selected"].items():
        option = policy["options"][name]
        require(
            row["decision"] == option["decision"] and row["decision"] not in decisions,
            "changed or repeated decision",
        )
        decisions.add(row["decision"])
        require(
            row["forecast"]
            == {k: option["value"] * v for k, v in option["chance_percent"].items()},
            "changed forecast",
        )
        require(
            option["targets"] == [t["ticket"] for t in row["targets"]],
            "changed plan targets",
        )
        for task in row["targets"]:
            require(
                task["ticket"] not in tickets and task["sha256"] not in jobs,
                "repeated plan job",
            )
            tickets.add(task["ticket"])
            jobs.add(task["sha256"])
    fields(data["attempts"], set(selected))
    for key, row in data["attempts"].items():
        fingerprint(key)
        fields(row, {"calls", "failures", "output"})
        require(
            type(row["calls"]) is int
            and type(row["failures"]) is int
            and 0 <= row["failures"] <= row["calls"],
            "invalid attempt counts",
        )
        if row["output"] is not None:
            fingerprint(row["output"])
            require(
                row["calls"] > row["failures"], "no successful call for this receipt"
            )
    complete = sum(r["output"] is not None for r in data["attempts"].values())
    return dict(
        selected_jobs=len(selected),
        local_outputs=complete,
        failed_calls=sum(r["failures"] for r in data["attempts"].values()),
        other_calls=data["other_calls"],
        predicted={k: plan["planned"][k] for k in COUNTERS},
        observed=data["observed"],
    )


def lookup(api, target, token):
    name = network.identifier(target["id"])
    kind = target["kind"]
    pin = target["sha256"]
    fingerprint(pin)
    if kind in ("next", "review"):
        report = load(api.question(name))
        review = research.replay(report)
        _, view = influence.read_view(api, name, report)
        if token not in view:
            return dict(status="not_in_snapshot")
        entry = view[token]
        response = {}
        if kind == "review":
            relation = report["proposals"][token]["relation"]
            require(
                relation and relation["receipt"] == target["proposal"],
                "response target changed",
            )
            response["responds_to"] = dict(
                **relation, review=view[relation["receipt"]]["review"]
            )
        latest = entry["review"]
        event = (
            report["decisions"][latest["decision"] - 1]
            if "decision" in latest
            else None
        )
        return dict(
            status="proposal",
            review=latest,
            decision=event,
            head=review["head"],
            uses=entry["uses"],
            responses=entry["responses"],
            **response,
        )
    if kind == "repeat":
        report = returns.replay(api, name, expected=pin)
        result = report["returns"].get(token)
        if result is None:
            return dict(status="not_in_snapshot")
        return dict(
            status="calculation",
            agreement=result["agreement"],
            exposure=result["exposure"],
            differences=result["differences"],
            **(
                dict(criterion={**report["criterion"], **report["effects"][token]})
                if "criterion" in report
                else {}
            ),
        )
    if kind == "work":
        report = load(api.work(name))
        hour = target["hour"]
        station = hour.split(".")[0]
        selection = receipt([receipt(report["manifest"]), station])
        require(receipt([selection, hour]) == pin, "study changed")
        row = report["results"].get(hour)
        if row is None:
            return dict(status="not_in_snapshot")
        return dict(
            status="published_batch_entry"
            if token == row["receipt"]
            else "different_entry"
        )
    require(kind == "series", "unknown target")
    return dict(
        status="local_audit", same_series=watch.sensor(api, name)["series"] == pin
    )


def trace(data, sources, budget):
    """Only caller-selected releases. Never send a private ticket or output to a publisher."""
    summary = check(data)
    plan = data["plan"]
    results = {}
    indexes = {}
    with closing(sqlite3.connect(":memory:")) as db:
        watch.setup(db)
        readers = {}
        for ticket, target in targets(plan).items():
            token = data["attempts"][ticket]["output"]
            if token is None:
                results[ticket] = dict(status="no_local_output")
                continue
            repo = target["project"]
            require(repo in sources, "choose a source for each completed job")
            if repo not in readers:
                readers[repo] = watch.Reader(db, repo, budget, **sources[repo])
                indexes[repo] = readers[repo].head
            results[ticket] = lookup(readers[repo], target, token)
    decisions = {}
    for key, row in plan["selected"].items():
        items = [
            dict(
                id=t["id"],
                project=t["project"],
                ticket=t["ticket"],
                output=data["attempts"][t["ticket"]]["output"],
                **(
                    {"planned_review": public_client.check_window(t["review_window"])}
                    if "review_window" in t
                    else {}
                ),
                **results[t["ticket"]],
            )
            for t in row["targets"]
        ]
        decisions[key] = dict(
            decision=row["decision"], forecast=row["forecast"], items=items
        )
    # Count the decision once even if the project cites a result in several tests.
    cited = [
        name
        for name, row in decisions.items()
        if any(item.get("uses") for item in row["items"])
    ]
    reviews = Counter(
        row["review"]["outcome"]
        for row in results.values()
        if row["status"] == "proposal"
    )
    return dict(
        receipt=receipt(data),
        decisions_with_citations=cited,
        proposal_reviews=dict(reviews),
        plan_receipt=data["plan_receipt"],
        session=summary,
        indexes=indexes,
        decisions=decisions,
        follow_up=dict(reads=budget.reads, bytes_charged=budget.charged),
        scope="Local counters since planning include other activity. Missing outputs and pending review are unresolved. A citation records how a test was chosen. No independence, scientific value or priority is inferred.",
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("record", type=Path)
    watch.source_options(cli)
    args = cli.parse_args()
    data = load(read(args.record, MAX_PACKET))
    require(args.record.name == receipt(data) + ".json", "outcome receipt differs")
    sources = watch.target_options(args)
    require(sources, "provide --mirror or --locked")
    return trace(data, sources, watch.Budget(args.max_bytes, args.max_reads))


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2, sort_keys=True, allow_nan=False))
    except (*network.ERRORS, sqlite3.Error, IndexError) as exc:
        sys.exit(str(exc))
