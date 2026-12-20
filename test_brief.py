"""A new project, two ways to answer, and a review deadline in a cached session."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import allocate
import catalog
import desk
import exchange
import handoff
import network
import outcomes
import public_client
import research
import watch
from roundcheck import encode
from test_session_plan import BUDGET, offer

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "examples/first-question.json"
CSV = ROOT / "examples/thermometer.csv"
NAME = "daily-coverage"
REPO = "Test/Weather"
WINDOW = dict(
    team="Sample observers",
    decision="Decide which dates qualify for the mean.",
    capacity=3,
    submit_by="2025-01-31",
    respond_by="2025-02-14",
)


class FirstProject(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.base = self.root / "project"
        self.path = self.root / "question.json"
        self.config = json.loads(SAMPLE.read_bytes())

    def launch(self, share=CSV):
        self.path.write_bytes(encode(self.config))
        return exchange.launch(self.base, REPO, self.path, share)

    def api(self):
        return public_client.Exchange(mirror=self.base)

    def discover(self):
        result = network.discover([], [self.base], kind="next", with_review=True)
        self.assertTrue(result["complete"])
        return result["items"]

    def session(self):
        d = desk.Desk(
            [dict(repo=REPO, mirror=self.base)],
            self.root / "work",
            "Reader",
            watch.Budget(2000000, 48),
            1,
        )
        self.addCleanup(d.db.close)
        return d

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_link_only_never_copies_or_fetches(self, _):
        info = self.launch(None)
        self.assertFalse(info["uploaded"])
        self.assertIsNone(info["archive_bytes"])
        self.assertFalse(list((self.base / "data").iterdir()))
        self.assertFalse(self.discover())
        api = self.api()
        self.assertNotIn("inputs", api.index["questions"][NAME])
        self.assertIsNone(json.loads(api.datasets())["air"]["download"])
        self.assertEqual(len(json.loads(api.next_tests())), 1)
        with self.assertRaises(ValueError):
            self.launch()
        self.assertEqual(api.raw, self.api().raw)

    def test_invalid_brief_does_not_leave_a_partial_project(self):
        self.path.write_bytes(b'{"id":"one","id":"two"}')
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            exchange.launch(self.base, REPO, self.path)
        for change in [
            dict(id="../draft"),
            dict(
                source=dict(self.config["source"], url="https://example.org/?private")
            ),
            dict(
                source=dict(
                    self.config["source"], sha256="0" * 64, bytes=CSV.stat().st_size
                )
            ),
            dict(next=dict(self.config["next"], basis="0" * 64)),
            dict(file="secret.csv"),
        ]:
            with (
                self.subTest(change=change),
                patch.dict(self.config, change),
                self.assertRaises(ValueError),
            ):
                self.launch()
            self.assertFalse(self.base.exists())
        for change in [
            dict(capacity=True),
            dict(capacity=0),
            dict(respond_by="2025-01-10"),
            dict(submit_by="2025-02-30"),
            dict(team=""),
            dict(extra=0),
        ]:
            self.config["next"]["review_window"] = dict(WINDOW, **change)
            with self.assertRaises(ValueError):
                self.launch()
            self.assertEqual(catalog.BASE, ROOT)
            self.assertFalse(self.base.exists())

    def test_shared_file_checks(self):
        bad = self.root / "input"
        for raw in (
            b"name,value\na,1,2\n",
            b"\0\na\n",
            b"header\n",
            b'header\n"missing end',
        ):
            bad.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.launch(bad)
        link = self.root / "link"
        link.symlink_to(CSV)
        with self.assertRaises(ValueError):
            self.launch(link)
        self.assertFalse(self.base.exists())

    def test_deadline_rechecked_in_loaded_session_and_both_planners(self):
        self.config["next"]["review_window"] = WINDOW
        info = self.launch()
        d = self.session()
        target = dict(repo=REPO, kind="next", id=NAME, sha256=info["selection"])

        def full():
            return allocate.plan(
                dict(
                    protocol="science-engine/priorities-1",
                    budget=BUDGET,
                    skills=["time-gaps"],
                    options=dict(air=offer("coverage", target)),
                ),
                watch.Budget(2000000, 20),
                {REPO: dict(mirror=self.base)},
            )["plan"]

        with patch.object(public_client, "today", return_value=date(2025, 1, 31)):
            self.assertEqual(
                self.discover()[0]["locations"][0]["review_window"], WINDOW
            )
            (item,) = d.find(with_review=True)["items"]
            desc = d.describe(item["choice"])
            self.assertEqual(desc["test"]["review_window"], WINDOW)
            ticket = desc["ticket"]

            def session():
                return d.plan(
                    BUDGET, ["time-gaps"], dict(air=offer("coverage", ticket))
                )["plan"]

            for plan in (full(), session()):
                self.assertIn("air", plan["selected"])
        with patch.object(public_client, "today", return_value=date(2025, 2, 1)):
            self.assertFalse(self.discover())
            self.assertFalse(d.find(with_review=True)["items"])
            for plan in (full(), session()):
                self.assertEqual(
                    plan["skipped"]["air"]["reason"], "review_window_closed"
                )
            before = d.status()
            with self.assertRaisesRegex(ValueError, "window closed"):
                d.start(ticket)
            self.assertEqual(d.status(), before)
            self.assertFalse(list(d.folder.iterdir()))
            self.assertEqual(
                self.api().inputs(NAME)["archive_bytes"], CSV.stat().st_size
            )

    def test_submission_is_checked_against_the_original_test(self):
        self.config["next"]["review_window"] = WINDOW
        self.path.write_bytes(encode(self.config))

        def run(tool, *args):
            return json.loads(
                subprocess.check_output(
                    [sys.executable, "-ESB", ROOT / tool, *args], cwd=self.root
                )
            )

        info = run(
            "exchange.py",
            "init",
            self.base,
            REPO,
            "--brief",
            self.path,
            "--share-csv",
            CSV,
        )
        self.assertEqual(info["archive_bytes"], CSV.stat().st_size)
        d = self.session()
        with patch.object(public_client, "today", return_value=date(2025, 1, 31)):
            (item,) = d.find(with_review=True)["items"]
            ticket = d.describe(item["choice"])["ticket"]
            plan = d.plan(BUDGET, ["time-gaps"], dict(air=offer("coverage", ticket)))
            d.start(ticket)
        answer = dict(
            claim="Two dates have complete coverage, 1 and 3 January.",
            method="Check four UTC slots per day. Missing Jan 2 12, flagged Jan 4 06, absent Jan 5 18.",
            source=self.config["source"]["url"],
            locator="All rows",
            uncertainty="Synthetic fixture only.",
            relation=None,
        )
        path = self.root / "answer.json"
        path.write_bytes(encode(answer))
        packet = run(
            "handoff.py",
            "--mirror",
            self.base,
            "respond",
            NAME,
            path,
            "--kind",
            "next",
            "--handle",
            "Reader",
            "--selection",
            info["selection"],
        )
        with patch.object(public_client, "today", return_value=date(2025, 2, 1)):
            saved = d.finish(ticket, answer)
            preview = d.prepare_contribution(ticket, saved["receipt"])
            self.assertEqual(packet, json.loads(Path(preview["file"]).read_bytes()))
        log = json.loads(Path(d.report(plan["receipt"])["file"]).read_bytes())

        def follow():
            result = outcomes.trace(
                log, {REPO: dict(mirror=self.base)}, watch.Budget(200000, 16)
            )
            (item,) = result["decisions"]["air"]["items"]
            self.assertEqual(item["planned_review"], WINDOW)
            return item

        self.assertEqual(follow()["status"], "not_in_snapshot")
        api = self.api()
        info = handoff.check(api, packet)
        with self.assertRaisesRegex(ValueError, "test changed"):
            handoff.check(api, dict(packet, selection="0" * 64))
        stage = self.root / "incoming"
        handoff.stage(api, packet, stage, info["review_id"])
        dest = self.base / info["path"]
        dest.parent.mkdir(parents=True)
        shutil.copyfile(stage / info["path"], dest)
        with patch.object(catalog, "BASE", self.base):
            exchange.generate(True)
            self.assertFalse(json.loads(self.api().next_tests()))
            self.assertEqual(
                handoff.check(self.api(), packet)["review"]["outcome"], "pending"
            )
            self.assertEqual(follow()["review"]["outcome"], "pending")
            spec = json.loads(self.api().question(NAME))["context"]
            research.review(
                self.base,
                spec,
                saved["receipt"],
                "Curator",
                "rejected",
                "Synthetic fixture for a local test.",
            )
            exchange.generate(True)
            self.assertEqual(
                handoff.check(self.api(), packet)["review"]["outcome"], "rejected"
            )
            self.assertEqual(follow()["review"]["outcome"], "rejected")
