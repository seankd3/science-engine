"""Black-box organizer, player and verifier checks using separate directories."""

import csv
import io
import json
import shutil
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from host_round import ingest, operate, start
from roundcheck import audit, encode, receipt
from verify import load

BASE = Path(__file__).resolve().parent
EXAMPLE = BASE / "examples"
META = load((EXAMPLE / "links.json").read_bytes())
COLUMNS = (EXAMPLE / "links.csv").read_bytes()


def answer(cid, **edits):
    item = dict(
        handle="Reader",
        challenge=cid,
        method="Pass uncertain pairs",
        picks={
            "ray-01": "dock-11",
            "ray-02": None,
            "ray-03": "dock-14",
            "ray-04": None,
        },
    )
    return {**item, **edits}


def signals():
    f = io.StringIO()
    writer = csv.writer(f)
    writer.writerow(["case", "bin", "A", "B", "C"])
    for t in range(360):
        writer.writerow(
            [
                "sample",
                t,
                11 if t == 44 else 1,
                12 if t == 46 else 1,
                123.456 if t == 42 else 1,
            ]
        )
    return f.getvalue().encode()


class Rounds(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "round"
        self.public = self.folder / "public"
        self.cid = start(self.folder, META, COLUMNS)["challenge"]
        self.entry = answer(self.cid)

    def test_lock_is_final_and_no_early_scores(self):
        with self.assertRaises(ValueError):
            operate(self.folder, "lock")
        with self.assertRaises(ValueError):
            operate(self.folder, "reveal")
        self.assertEqual(
            operate(self.folder, "accept", self.entry), {"receipt": receipt(self.entry)}
        )
        self.assertEqual([f.name for f in self.public.iterdir()], ["challenge.json"])
        with self.assertRaises(sqlite3.IntegrityError):
            operate(self.folder, "accept", answer(self.cid, handle="READER"))
        operate(self.folder, "lock")
        self.assertFalse((self.public / "release.json").exists())
        with self.assertRaises(ValueError):
            operate(self.folder, "accept", answer(self.cid, handle="New"))
        self.assertNotIn(b"Reader", (self.public / "roster.json").read_bytes())
        operate(self.folder, "reveal")
        original = (self.public / "release.json").read_bytes()
        (self.public / "release.json").unlink()
        operate(self.folder, "export")
        self.assertEqual(original, (self.public / "release.json").read_bytes())
        with self.assertRaises(ValueError):
            operate(self.folder, "accept", self.entry)

    def test_validate_entries_before_receipt(self):
        for bad in (
            dict(method="x"),
            dict(challenge="0" * 64),
            dict(picks={}),
            dict(external_link="private"),
            dict(handle="../x"),
            dict(picks={**self.entry["picks"], "ray-02": "dock-11"}),
        ):
            with self.assertRaises(ValueError):
                operate(self.folder, "accept", answer(self.cid, **bad))

    def test_roster_pinned_in_host_database(self):
        operate(self.folder, "accept", self.entry)
        operate(self.folder, "accept", answer(self.cid, handle="Second"))
        operate(self.folder, "lock")
        with sqlite3.connect(self.folder / "private.db") as db:
            db.execute("delete from entries where handle='second'")
        (self.public / "roster.json").unlink()
        with self.assertRaisesRegex(ValueError, "roster changed"):
            operate(self.folder, "reveal")
        self.assertFalse((self.public / "release.json").exists())

    def test_public_checks(self):
        operate(self.folder, "accept", self.entry)
        other = answer(self.cid, handle="Second")
        operate(self.folder, "accept", other)
        rid = operate(self.folder, "lock")["roster"]
        operate(self.folder, "reveal")
        ch, ro, rel = [
            (self.public / (name + ".json")).read_bytes()
            for name in ("challenge", "roster", "release")
        ]
        scores = audit(ch, ro, rel, self.cid, rid, receipt(self.entry))
        self.assertEqual([x["points"] for x in scores], [0, 0])
        with self.assertRaises(ValueError):
            audit(ch, ro, rel, self.cid, rid, "0" * 64)
        for a, b in [(ch + b" ", ro), (ch, ro + b" ")]:
            with self.assertRaises(ValueError):
                audit(a, b, rel, self.cid, rid)
        for kind in ["key", "drop", "method", "fake_score"]:
            proof = load(rel)
            if kind == "key":
                proof["reveal"]["truth"]["ray-01"] = "dock-12"
            if kind == "drop":
                proof["entries"].pop(receipt(self.entry))
            if kind == "method":
                proof["entries"][receipt(other)]["method"] = "unrelated guess"
            if kind == "fake_score":
                proof["points"] = 100
            with self.assertRaises(ValueError):
                audit(ch, ro, encode(proof), self.cid, rid)

    def test_bad_observations(self):
        for invalid in (
            COLUMNS + b"ray-02,dock-15,1,2,1\n",
            COLUMNS.replace(b"22,1,0", b"NaN,1,0"),
            COLUMNS + b"ray-05,dock-11,0,0,1\n",
        ):
            with self.assertRaises(ValueError):
                ingest(META, invalid)
        for invalid in (
            signals().replace(b"sample,359", b"sample,357"),
            signals().replace(b"123.456", b"1"),
        ):
            with self.assertRaises(ValueError):
                ingest(dict(META, mission="seismic"), invalid)

    def test_no_third_station_or_salt_in_packet(self):
        p, k = ingest(dict(META, mission="seismic"), signals())
        self.assertNotIn(b"123.456", encode(p))
        self.assertNotIn(k["salt"].encode(), encode(p))
        self.assertNotEqual(
            p["commitment"],
            ingest(dict(META, mission="seismic"), signals())[0]["commitment"],
        )

    def test_cross_host_without_project(self):
        team = self.folder.parent / "organizer"
        player = self.folder.parent / "player"
        judge = self.folder.parent / "auditor"
        for dest, files in [
            (team, ["host_round.py", "roundcheck.py", "verify.py"]),
            (player, ["solve.py"]),
            (judge, ["roundcheck.py", "verify.py"]),
        ]:
            dest.mkdir()
            for file in files:
                shutil.copyfile(BASE / file, dest / file)

        def run(folder, *args):
            return json.loads(
                subprocess.check_output([sys.executable, "-ESB", *args], cwd=folder)
            )

        for mission in ("seismic", "marine"):
            (team / "project.json").write_bytes(encode(dict(META, mission=mission)))
            (team / "input.csv").write_bytes(
                signals() if mission == "seismic" else COLUMNS
            )
            opening = run(
                team, "host_round.py", "start", mission, "project.json", "input.csv"
            )
            export = team / mission / "public"
            shutil.copyfile(export / "challenge.json", player / "challenge.json")
            submission = run(
                player,
                "solve.py",
                "challenge.json",
                "reference",
                "tolerant" if mission == "seismic" else "strict",
            )
            (team / "submission.json").write_bytes(encode(submission))
            accepted = run(team, "host_round.py", "accept", mission, "submission.json")
            closed = run(team, "host_round.py", "lock", mission)
            run(team, "host_round.py", "reveal", mission)
            shutil.copytree(export, judge / mission)
            (judge / "original.json").write_bytes(encode(submission))
            result = run(
                judge,
                "roundcheck.py",
                mission,
                opening["challenge"],
                closed["roster"],
                "--receipt",
                accepted["receipt"],
                "--answer",
                "original.json",
            )
            self.assertEqual(result[0]["points"], 1)
