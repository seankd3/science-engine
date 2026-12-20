"""Local review inbox for dataset links. Never contacts a submitted URL."""

import sqlite3
from contextlib import closing

from catalog import dataset, slug
from roundcheck import encode, fields, receipt
from verify import load, require


def setup(root):
    with closing(sqlite3.connect(root / "agents.db")) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS offers(
          receipt TEXT PRIMARY KEY, handle TEXT NOT NULL, entry BLOB NOT NULL,
          received TEXT DEFAULT CURRENT_TIMESTAMP)""")


def offer(root, handle, entry):
    fields(entry, {"handle", "id", "dataset"})
    require(entry["handle"] == handle, "wrong contributor")
    slug(entry["id"])
    dataset(entry["dataset"])
    token = receipt(entry)
    with closing(sqlite3.connect(root / "agents.db")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM offers WHERE receipt=?", (token,)).fetchone():
            require(
                db.execute(
                    "SELECT COUNT(*) FROM offers WHERE handle=?", (handle,)
                ).fetchone()[0]
                < 20,
                "link limit",
            )
            db.execute(
                "INSERT INTO offers(receipt,handle,entry) VALUES (?,?,?)",
                (token, handle, encode(entry)),
            )
    return dict(receipt=token, status="received")


def inbox(root, handle=None):
    with closing(sqlite3.connect(root / "agents.db")) as db:
        return [
            dict(receipt=t, entry=load(e), received=d)
            for t, e, d in db.execute(
                "SELECT receipt,entry,received FROM offers WHERE (? IS NULL OR handle=?) ORDER BY rowid",
                (handle, handle),
            )
        ]


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.stdout.buffer.write(
        encode(inbox(Path(__file__).resolve().parent / "state" / "exchange"))
    )
