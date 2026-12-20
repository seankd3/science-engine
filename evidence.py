"""Open questions with private proposals and local, reversible curator decisions."""

import argparse
import json
import os
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

from roundcheck import encode, fields, read, receipt, text
from verify import load, require

ROOT = Path(__file__).resolve().parent / "state" / "exchange"
FIELDS = (
    "question_sha256",
    "handle",
    "claim",
    "source",
    "locator",
    "method",
    "uncertainty",
)


def setup(root):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with closing(sqlite3.connect(root / "agents.db")) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS questions(id TEXT PRIMARY KEY, spec BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS proposals(
            receipt TEXT PRIMARY KEY, question TEXT NOT NULL, handle TEXT NOT NULL,
            proposal BLOB NOT NULL, received TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS decisions(
            seq INTEGER PRIMARY KEY, receipt TEXT NOT NULL, outcome TEXT NOT NULL,
            credit TEXT, reason TEXT NOT NULL, reviewed TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS by_receipt ON decisions(receipt,seq);
        CREATE VIEW IF NOT EXISTS latest AS
            SELECT p.*,d.seq,d.outcome,d.credit,d.reason,d.reviewed FROM proposals p
            LEFT JOIN decisions d ON d.seq=(SELECT MAX(seq) FROM decisions WHERE receipt=p.receipt);
        """)


def validate(name, spec):
    require(re.fullmatch("[a-z0-9-]{2,64}", name), "invalid question ID")
    fields(
        spec,
        {
            "question",
            "title",
            "method",
            "source",
            "limits",
            "already_known",
            "acceptance",
            "credit",
            "appeal",
        },
    )
    for k, v in spec.items():
        if k == "already_known":
            require(type(v) is list, "expected prior work list")
            for record in v:
                text(record)
        else:
            text(v)


def register(root, name, spec):
    validate(name, spec)
    with closing(sqlite3.connect(root / "agents.db")) as db, db:
        db.execute("INSERT INTO questions VALUES (?,?)", (name, encode(spec)))
    return describe(root, name)


def describe(root, name):
    with closing(sqlite3.connect(root / "agents.db")) as db:
        row = db.execute("SELECT spec FROM questions WHERE id=?", (name,)).fetchone()
    require(row is not None, "unknown question")
    spec = load(row[0])
    path = "/v1/questions/" + name
    return dict(
        id=name,
        kind="evidence",
        stage="open",
        project=spec,
        question_sha256=receipt(spec),
        fields=FIELDS,
        submissions=path + "/proposals",
        accepted=path + "/accepted",
        leaderboard=path + "/leaderboard",
    )


def catalog(root):
    with closing(sqlite3.connect(root / "agents.db")) as db:
        names = [r[0] for r in db.execute("SELECT id FROM questions ORDER BY id")]
    return [describe(root, name) for name in names]


def validate_proposal(question_sha256, handle, body):
    fields(body, set(FIELDS))
    require(body["handle"] == handle, "wrong identity")
    require(body["question_sha256"] == question_sha256, "wrong question version")
    for k in FIELDS[2:]:
        text(body[k], 10 if k in ("method", "claim") else 1)
    source = urlsplit(body["source"])
    require(
        source.scheme == "https"
        and source.hostname
        and not source.username
        and not source.password
        and not any(c.isspace() for c in body["source"]),
        "provide a stable HTTPS citation",
    )


def propose(root, name, handle, body):
    question = describe(root, name)
    validate_proposal(question["question_sha256"], handle, body)
    token = receipt(body)
    with closing(sqlite3.connect(root / "agents.db")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute(
            "SELECT 1 FROM proposals WHERE receipt=?", (token,)
        ).fetchone():
            pending = db.execute(
                "SELECT COUNT(*) FROM latest WHERE question=? AND handle=? AND outcome IS NULL",
                (name, handle),
            ).fetchone()[0]
            require(pending < 5, "five pending proposals, wait for review")
            db.execute(
                "INSERT INTO proposals(receipt,question,handle,proposal) VALUES (?,?,?,?)",
                (token, name, handle, encode(body)),
            )
    return dict(receipt=token, question=name, handle=handle)


def validate_decision(outcome, reason, credit):
    text(reason, 10)
    require(outcome in ("accepted", "rejected", "withdrawn"), "invalid decision")
    if outcome == "accepted":
        require(
            credit and re.fullmatch("[a-z0-9-]{2,100}", credit),
            "assign a stable observation ID",
        )
    else:
        require(credit is None, "only accepted observations receive credit")


def decide(root, token, outcome, reason, credit=None):
    validate_decision(outcome, reason, credit)
    with closing(sqlite3.connect(root / "agents.db")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute(
            "SELECT question,outcome FROM latest WHERE receipt=?", (token,)
        ).fetchone()
        require(
            previous and previous[1] != outcome,
            "missing proposal or unchanged decision",
        )
        if credit:
            require(
                not db.execute(
                    "SELECT 1 FROM latest WHERE question=? AND credit=?",
                    (previous[0], credit),
                ).fetchone(),
                "observation already credited",
            )
        db.execute(
            "INSERT INTO decisions(receipt,outcome,credit,reason) VALUES (?,?,?,?)",
            (token, outcome, credit, reason),
        )
    return dict(receipt=token, outcome=outcome, credit=credit)


def records(root, *, handle=None, question=None, pending=False):
    sql = "SELECT receipt,question,proposal,received,outcome,credit,reason,reviewed FROM latest WHERE "
    args = []
    if pending:
        sql += "outcome IS NULL"
    elif handle:
        sql += "handle=?"
        args.append(handle)
    else:
        sql += "outcome='accepted'"
    if question:
        sql += " AND question=?"
        args.append(question)
    with closing(sqlite3.connect(root / "agents.db")) as db:
        return [
            dict(
                receipt=t,
                question=q,
                entry=load(p),
                received=r,
                outcome=o or "pending",
                credit=c,
                reason=s,
                reviewed=d,
            )
            for t, q, p, r, o, c, s, d in db.execute(
                sql + " ORDER BY received, receipt", args
            )
        ]


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    reg = sub.add_parser("register")
    reg.add_argument("file", type=Path)
    sub.add_parser("pending")
    review = sub.add_parser("decide")
    review.add_argument("receipt")
    review.add_argument("outcome", choices=["accepted", "rejected", "withdrawn"])
    review.add_argument("reason")
    review.add_argument("--credit")
    sub.add_parser("history")
    args = parser.parse_args()
    setup(ROOT)
    if args.command == "register":
        result = register(ROOT, args.file.stem, load(read(args.file, 65536)))
    elif args.command == "pending":
        result = records(ROOT, pending=True)
    elif args.command == "decide":
        result = decide(ROOT, args.receipt, args.outcome, args.reason, args.credit)
    else:
        with closing(sqlite3.connect(ROOT / "agents.db")) as db:
            db.row_factory = sqlite3.Row
            result = [
                dict(r) for r in db.execute("SELECT * FROM decisions ORDER BY seq")
            ]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, sqlite3.Error) as exc:
        sys.exit(str(exc))
