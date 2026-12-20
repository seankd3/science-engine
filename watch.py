"""Follow selected public projects locally. Read metadata only, never submit or execute."""

import argparse
import http.client
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import advisories
import follow
import influence
import network
import public_client as client
import returns
import series
from roundcheck import alias, encode, fingerprint, read, receipt
from verify import load, require, sha

DEFAULT = Path("state/watch.db")
MAX_ITEMS = 64


def selections(items):
    require(
        type(items) is list and 1 <= len(items) <= MAX_ITEMS, "choose 1 to 64 items"
    )
    checked = []
    seen = set()
    for item in items:
        require(
            type(item) is dict
            and set(item) <= {"repo", "id", "kind", "handle", "sha256"},
            "unexpected watch fields",
        )
        repo = client.repo_name(item["repo"])
        kind, name = item["kind"], network.identifier(item["id"])
        require(
            kind in ("question", "work", "series", "repeat", "dataset"),
            "invalid watch kind",
        )
        handle = item.get("handle")
        if handle is not None:
            alias(handle)
            require(
                kind not in ("series", "dataset"),
                "sources have no contributor profiles",
            )
            handle = handle.lower()
        key = (repo.lower(), kind, name)
        require(key not in seen, "duplicate watch")
        seen.add(key)
        selection = dict(repo=repo, kind=kind, id=name, handle=handle)
        if "sha256" in item:
            require(kind == "dataset", "only a dataset takes a source pin")
            fingerprint(item["sha256"])
            selection["sha256"] = item["sha256"]
        checked.append(selection)
    require(
        len({x["repo"] for x in checked}) <= network.MAX_SOURCES, "too many publishers"
    )
    return checked


class Limit(ValueError):
    pass


class Budget:
    """Limit actual read calls and bytes delivered to this reader. Reserve the overflow byte."""

    def __init__(self, max_bytes, max_reads):
        require(
            0 < max_bytes <= 64 * 1024**2 and 0 < max_reads <= 256,
            "invalid read budget",
        )
        self.left = max_bytes
        self.remaining = max_reads
        self.charged = 0
        self.reads = 0
        self.reused = 0

    def fetch(self, loader, path, limit):
        if (
            self.remaining == 0
            or self.left < 2
            or (path != "index.json" and self.left <= limit)
        ):
            raise Limit("read budget exhausted")
        cap = min(limit, self.left - 1)
        self.remaining -= 1
        self.reads += 1
        charge = cap + 1
        try:
            raw = loader(path, cap)
            require(len(raw) <= cap, "read exceeded allowance")
            charge = len(raw)
            return raw
        except ValueError as exc:
            if cap < limit and str(exc) == "oversized response":
                raise Limit("index exceeds remaining budget") from exc
            raise
        finally:
            # A failed read can have consumed an unknown prefix. Charge its full reservation.
            self.charged += charge
            self.left -= charge


def setup(db):
    version = db.execute("PRAGMA application_id").fetchone()[0]
    require(
        version == 1397053268
        or (
            version == 0
            and not db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
        ),
        "expected a Science Engine watch database",
    )
    db.executescript("""
        PRAGMA application_id=1397053268;
        CREATE TABLE IF NOT EXISTS objects (digest TEXT PRIMARY KEY, body BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS checkpoints (item TEXT PRIMARY KEY, head TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS used (item TEXT, digest TEXT, PRIMARY KEY(item,digest));
        CREATE TABLE IF NOT EXISTS notices (
            seq INTEGER PRIMARY KEY AUTOINCREMENT, summary BLOB NOT NULL, detail BLOB NOT NULL
        );
        CREATE TABLE IF NOT EXISTS rotation (id INTEGER PRIMARY KEY, offset INTEGER NOT NULL);
        INSERT OR IGNORE INTO rotation VALUES (1,0);
    """)


def cached(db, digest):
    row = db.execute("SELECT body FROM objects WHERE digest=?", (digest,)).fetchone()
    if row is None:
        return None
    require(sha(row[0]) == digest, "local checkpoint damaged")
    return row[0]


class Reader(client.Exchange):
    """The prior snapshot can only read the cache. The new one has a shared budget."""

    def __init__(self, db, repo, budget=None, previous=None, **config):
        self.db, self.budget, self.previous = db, budget, previous
        self.used = set()
        super().__init__(repo=None if "mirror" in config else repo, **config)
        require(self.index["repository"] == repo, "unexpected publisher")
        self.repo = repo
        self.head = sha(self.raw)
        self.used.add(self.head)
        if previous is None:
            self.save(self.head, self.raw)

    def save(self, key, body):
        require(sha(body) == key, "snapshot changed or incomplete")
        self.db.execute("INSERT OR IGNORE INTO objects VALUES (?,?)", (key, body))

    def read(self, path, limit):
        if self.previous is not None:
            require(path == "index.json", "old snapshot cannot access a source")
            raw = cached(self.db, self.previous)
            require(raw is not None, "missing local index")
            return raw
        return self.budget.fetch(super().read, path, limit)

    def read_blob(self, path, limit, sha256):
        fingerprint(sha256)
        self.used.add(sha256)
        raw = cached(self.db, sha256)
        if raw is None:
            require(self.previous is None, "missing local checkpoint file")
            raw = self.read(path, limit)
            self.save(sha256, raw)
        elif self.budget is not None:
            self.budget.reused += 1
        return raw


def sensor(api, name):
    item = load(api.datasets())[name]
    data = item["series"]
    definition = data["definition"]
    _, _, count = series.grid(definition, item["source"])
    coverage = data["coverage"]
    fingerprint(data["samples_sha256"])
    require(
        type(coverage["slots"]) is int
        and coverage["slots"] == count
        and all(
            type(coverage[k]) is int and coverage[k] >= 0
            for k in ("slots", "off_grid", "usable", *series.MISSING)
        )
        and sum(coverage[k] for k in ("usable", *series.MISSING)) == count,
        "invalid series coverage",
    )
    return dict(
        series=receipt(data),
        definition=definition,
        coverage=coverage,
        samples=data["samples_sha256"],
    )


def changes(old, fresh, item):
    name, kind = item["id"], item["kind"]
    if kind == "dataset":
        return advisories.changes(old, fresh, name, item.get("sha256"))
    if kind == "repeat":
        after = returns.replay(fresh, name)
        if old is None:
            return None
        before = returns.replay(old, name, expected=after["check"])
        question = after["question"]
        follow.proposal_changes(
            load(old.question(question)), load(fresh.question(question)), None
        )
        added = follow.additions(before["returns"], after["returns"])
        changed = before["proposal_review"] != after["proposal_review"]
        old_rule, new_rule = before.get("criterion"), after.get("criterion")
        rule_changed = old_rule != new_rule
        if not added and not changed and not rule_changed:
            return None
        rows = {k: after["returns"][k] for k in added}
        effects = after.get("effects", {})
        new_effects = {key: effects[key] for key in added if key in effects}
        summary = dict(
            new_returns=len(rows),
            disputes=sum(not row["agreement"] for row in rows.values()),
            my_new_returns=sum(
                row["handle"].lower() == item["handle"] for row in rows.values()
            ),
            proposal_review_changed=changed,
            criterion_changed=rule_changed,
            new_threshold_reversals=sum(
                v["changed"] is True for v in new_effects.values()
            ),
            new_invalid_measurements=sum(
                v["changed"] is None for v in new_effects.values()
            ),
        )
        return summary, dict(
            check=after["check"],
            proposal=after["proposal"],
            question=question,
            new_returns=rows,
            previous_criterion=old_rule,
            criterion=new_rule,
            effects=effects if rule_changed else new_effects,
            previous_review=before["proposal_review"],
            proposal_review=after["proposal_review"],
            scope=after["scope"],
        )
    if kind == "series":
        after = sensor(fresh, name)
        before = sensor(old, name) if old else after
        if before == after:
            return None
        changed = sorted(
            k for k, v in before["definition"].items() if after["definition"][k] != v
        )
        summary = dict(
            changed_fields=changed,
            samples_changed=before["samples"] != after["samples"],
        )
        detail = dict(
            before=before,
            after=after,
            scope="Publisher metadata changed. Replay the archive before using it.",
        )
        return summary, detail
    delta = follow.compare(old or fresh, fresh, kind, name, item["handle"])
    if kind == "question":
        # A future attribution comparison checks both profiles, even when only
        # the later release opted into the extension. Cache the old proof now.
        if item["handle"] and "uses" not in fresh.index["questions"][name]:
            influence.read_view(fresh, name, load(fresh.question(name)), item["handle"])

        def packet(reader):
            question = reader.index["questions"][name]
            if "inputs" in question:
                return reader.inputs(name)["packet_sha256"]

        current = packet(fresh)
        previous = packet(old) if old else current
        if previous != current:
            delta.update(previous_packet=previous, packet_sha256=current)

        def invitation(reader):
            if "review" in reader.index["questions"][name]:
                return reader.review(name)["selection"]

        active = invitation(fresh)
        prior = invitation(old) if old else active
        if active != prior:
            delta.update(previous_request=prior, review_request=active)
            if active:
                delta["invitation"] = fresh.index["questions"][name]["review"]
        if not (
            previous != current
            or active != prior
            or delta["new_proposals"]
            or delta["decisions"]
            or delta["suggestion_changed"]
            or delta.get("new_uses")
            or delta.get("updated_contributions")
            or delta.get("removed_profile_links")
        ):
            return None
        summary = dict(
            proposals=len(delta["new_proposals"]),
            decisions=len(delta["decisions"]),
            uses=len(delta.get("new_uses", [])),
            test_changed=delta["suggestion_changed"],
            inputs_changed=previous != current,
            review_request_changed=active != prior,
            review_skill=fresh.index["questions"][name]["review"]["skill"]
            if active
            else None,
            next_skill=(delta["next_test"] or {}).get("skill"),
            profile_links_removed=len(delta.get("removed_profile_links", [])),
        )
    else:
        n = delta["published_tasks"] - delta["previous_tasks"]
        if not n:
            return None
        summary = dict(
            new_tasks=n,
            open_tasks=sum(delta["remaining_by_station"].values()),
            my_new_tasks=len(delta.get("new_profile_receipts", {})),
        )
    return summary, delta


def checkpoint(db, item, fresh):
    key = receipt(item)
    row = db.execute("SELECT head FROM checkpoints WHERE item=?", (key,)).fetchone()
    old = Reader(db, item["repo"], previous=row[0]) if row else None
    fresh.used = {fresh.head}
    change = changes(old, fresh, item)
    status = "started" if not row else ("quiet" if change is None else "changed")
    # A new subscriber must see pre-existing warnings on the very first poll.
    if change is not None and (old or item["kind"] == "dataset"):
        summary, detail = change
        summary = dict(
            item=item,
            before=old.head if old else None,
            after=fresh.head,
            change=summary,
        )
        db.execute(
            "INSERT INTO notices(summary,detail) VALUES (?,?)",
            (encode(summary), encode(detail)),
        )
    db.execute("INSERT OR REPLACE INTO checkpoints VALUES (?,?)", (key, fresh.head))
    db.execute("DELETE FROM used WHERE item=?", (key,))
    db.executemany("INSERT INTO used VALUES (?,?)", ((key, x) for x in fresh.used))
    return status


def inbox(db):
    rows = db.execute("SELECT seq,summary FROM notices ORDER BY seq LIMIT 20")
    return dict(
        notices=[dict(seq=n, **load(raw)) for n, raw in rows],
        pending=db.execute("SELECT count(*) FROM notices").fetchone()[0],
    )


def poll(db, items, budget, targets=None):
    items = selections(items)
    repos = {x["repo"] for x in items}
    if targets is None:
        targets = {repo: {} for repo in repos}
    require(repos == targets.keys(), "supply exactly one source per watched repository")
    # Serialize pollers for this private file. Leave the last committed inbox readable.
    with db:
        db.execute("BEGIN IMMEDIATE")
        offset = db.execute("SELECT offset FROM rotation WHERE id=1").fetchone()[
            0
        ] % len(items)
        db.execute(
            "UPDATE rotation SET offset=? WHERE id=1", ((offset + 1) % len(items),)
        )
        counts = dict(started=0, quiet=0, changed=0)
        readers = {}
        errors = []
        for item in items[offset:] + items[:offset]:
            repo = item["repo"]
            try:
                if repo not in readers:
                    try:
                        readers[repo] = Reader(db, repo, budget, **targets[repo])
                    except network.ERRORS as error:
                        readers[repo] = error
                reader = readers[repo]
                if isinstance(reader, Exception):
                    raise reader
                counts[checkpoint(db, item, reader)] += 1
            except network.ERRORS as error:
                errors.append(
                    dict(
                        item=item,
                        error="budget"
                        if isinstance(error, Limit)
                        else "unavailable"
                        if isinstance(error, (OSError, http.client.HTTPException))
                        else "check_failed",
                    )
                )
        db.execute("DELETE FROM objects WHERE digest NOT IN (SELECT digest FROM used)")
        return dict(
            complete=not errors,
            **counts,
            errors=errors,
            reads=budget.reads,
            bytes_charged=budget.charged,
            cache_hits=budget.reused,
            **inbox(db),
        )


def source_options(p):
    source = p.add_mutually_exclusive_group()
    source.add_argument("--mirror", action="append", metavar="OWNER/REPO=PATH")
    source.add_argument("--locked", type=Path, help="directory from network.py lock")
    p.add_argument("--max-bytes", type=int, default=2 * 1024**2)
    p.add_argument("--max-reads", type=int, default=32)


def target_options(args):
    targets = None
    if args.mirror:
        targets = {}
        for entry in args.mirror:
            repo, sep, folder = entry.partition("=")
            require(
                sep and folder and repo not in targets,
                "expected unique OWNER/REPO=PATH",
            )
            targets[repo] = dict(mirror=Path(folder))
    elif args.locked:
        sources = network.directory(args.locked)
        targets = {s["repo"]: dict(ref=s["ref"], pin=s["pin"]) for s in sources}
        require(len(targets) == len(sources), "choose one revision per repository")
    return targets


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--state", type=Path, default=DEFAULT)
    cmds = cli.add_subparsers(dest="action", required=True)
    p = cmds.add_parser("poll")
    p.add_argument("file", type=Path)
    source_options(p)
    cmds.add_parser("inbox")
    for command in ("read", "ack"):
        cmds.add_parser(command).add_argument("seq", type=int)
    args = cli.parse_args()
    os.umask(0o077)
    path = args.state
    require(
        not path.is_symlink() and (not path.exists() or path.is_file()),
        "invalid watch database",
    )
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=1)) as db:
        setup(db)
        if args.action == "poll":
            targets = target_options(args)
            return poll(
                db,
                load(read(args.file, 65536)),
                Budget(args.max_bytes, args.max_reads),
                targets,
            )
        if args.action == "inbox":
            return inbox(db)
        if args.action == "read":
            row = db.execute(
                "SELECT summary,detail FROM notices WHERE seq=?", (args.seq,)
            ).fetchone()
            require(row is not None, "unknown notice")
            return dict(seq=args.seq, summary=load(row[0]), detail=load(row[1]))
        with db:
            row = db.execute("DELETE FROM notices WHERE seq=?", (args.seq,))
            return dict(seq=args.seq, acknowledged=row.rowcount == 1)


if __name__ == "__main__":
    try:
        result = main()
        sys.stdout.buffer.write(encode(result))
        if result.get("complete") is False:
            sys.exit(2)
    except (*network.ERRORS, sqlite3.Error) as exc:
        sys.exit(str(exc))
