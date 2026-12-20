"""Requests solicit responses from contributors. A curated ruling stays separate."""

import json
import math
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import allocate
import catalog
import desk
import exchange
import handoff
import impact
import influence
import outcomes
import public_client
import publisher
import research
import watch
from examples import review_checks
from roundcheck import encode, receipt
from test_session_plan import BUDGET, offer

ROOT = Path(__file__).resolve().parent
REPO = public_client.DEFAULT_REPO
NAME = "xray-audit"
PIN = review_checks.SKY


class Requests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name)
        self.api = public_client.Exchange(mirror=ROOT)

    def session(self, base=ROOT, repo=REPO):
        d = desk.Desk(
            [dict(repo=repo, mirror=base)],
            self.root / "agent",
            "Reader",
            watch.Budget(2000000, 40),
            2,
        )
        self.addCleanup(d.db.close)
        return d

    def brief(self, d):
        (row,) = d.find("review", "sky-geometry")["items"]
        return d.describe(row["choice"])

    def answer(self, brief):
        return dict(
            claim="This simulated answer is a test fixture.",
            method="Use the supplied positions. Simulated example only.",
            source="https://example.org/source",
            locator="Table 1",
            uncertainty="A synthetic workflow test using existing observations.",
            relation=dict(kind="challenges", receipt=brief["request"]["proposal"]),
        )

    def test_one_file_client_and_local_api(self):
        from fastapi.testclient import TestClient

        import agent_api

        client = self.root / "client.py"
        shutil.copyfile(ROOT / "public_client.py", client)

        def run(*args):
            return json.loads(
                subprocess.check_output(
                    [sys.executable, "-IS", client, "--mirror", ROOT, "review", *args],
                    cwd=self.root,
                )
            )

        self.assertEqual(run(), self.api.reviews())
        http = TestClient(agent_api.create_app(self.root / "http", mirror=ROOT))
        listing = http.get("/v1/reviews").json()
        self.assertEqual(set(listing), set(run()))
        link = listing[NAME]["packet"]
        task = http.get(link).json()
        self.assertEqual(task["task"], run(NAME, "--expect", PIN))
        self.assertEqual(http.get(link.replace(PIN, "0" * 64)).status_code, 422)
        url = task["inputs"]["cmp-field"]
        self.assertEqual(
            http.get(url).content, (ROOT / "data/cmp-field.csv").read_bytes()
        )
        self.assertEqual(http.get(url.replace("cmp-field", "cphd-a")).status_code, 404)
        stage = self.root / "log"
        info = run("canary-squid", "--out", stage)
        self.assertEqual(info["staged_bytes"], 0)
        self.assertEqual(list(stage.iterdir()), [stage / "task.json"])
        self.assertEqual(
            receipt(info["related"]), info["target"]["relation"]["receipt"]
        )

    def test_cost_no_download_before_selection_and_review_scope(self):
        d = self.session()
        with patch.object(
            public_client.Exchange, "archive", side_effect=AssertionError
        ):
            brief = self.brief(d)
            self.assertEqual(brief["selection"], PIN)
            self.assertEqual(brief["archive_bytes"], 1241)
            token = brief["request"]["proposal"]
            self.assertEqual(receipt(brief["target"]), token)
            affected = impact.trace(self.api, "cmp-field")["review_requests"]
            self.assertEqual(affected[NAME]["proposal"], token)
            self.assertEqual(affected[NAME]["selection"], PIN)
            options = dict(
                sky=offer("rank", dict(kind="review", repo=REPO, id=NAME, sha256=PIN))
            )
            policy = dict(
                protocol="science-engine/priorities-1",
                budget=BUDGET,
                skills=["sky-geometry"],
                options=options,
            )
            result = allocate.plan(
                policy, watch.Budget(1000000, 16), {REPO: dict(mirror=ROOT)}
            )
            self.assertEqual(result["plan"]["selected"]["sky"]["cost"]["bytes"], 1241)
            for bad in (dict(maximum=1240), dict(maximum=1241, expected="0" * 64)):
                with self.assertRaises(ValueError):
                    self.api.review(NAME, self.root / "bad", **bad)
            self.assertFalse((self.root / "bad").exists())
        repeat = d.describe(d.find("repeat", "catalog-analysis")["items"][0]["choice"])
        d.start(repeat["ticket"])
        recheck = self.brief(d)
        self.assertEqual(recheck["uncached_archive_bytes"], 0)
        with patch.object(watch.Reader, "read", side_effect=AssertionError):
            start = d.start(brief["ticket"])
            path = Path(start["worker"]) / "input-1.csv"
            self.assertEqual(
                path.read_bytes(), (ROOT / "data/cmp-field.csv").read_bytes()
            )
            path.write_bytes(b"broken")
            with self.assertRaisesRegex(ValueError, "changed test input"):
                d.finish(brief["ticket"], self.answer(brief))

    def test_no_self_response_misdirection_or_ruling(self):
        d = self.session()
        brief = self.brief(d)
        ticket = brief["ticket"]
        d.start(ticket)
        answer = self.answer(brief)
        for bad in (
            dict(relation=None),
            dict(relation=dict(kind="supports", receipt="0" * 64)),
            dict(outcome="accepted"),
        ):
            with self.assertRaises(ValueError):
                d.finish(ticket, dict(answer, **bad))
        result = d.finish(ticket, answer)
        entry = json.loads(Path(result["file"]).read_bytes())
        path = self.root / "answer.json"
        path.write_bytes(encode(answer))
        local = subprocess.check_output(
            [
                sys.executable,
                "-ESB",
                ROOT / "handoff.py",
                "respond",
                NAME,
                path,
                "--handle",
                "Reader",
                "--selection",
                PIN,
            ],
            cwd=self.root,
        )
        returned = d.prepare_contribution(ticket, result["receipt"])
        self.assertEqual(local, Path(returned["file"]).read_bytes())
        entry["proposal"]["handle"] = brief["target"]["proposal"]["handle"].upper()
        with self.assertRaisesRegex(ValueError, "own review"):
            handoff.prepare(self.api, "review", NAME, entry, PIN)
        with self.assertRaisesRegex(ValueError, "request changed"):
            handoff.prepare(self.api, "review", NAME, entry, "0" * 64)

    def test_verified_response_survives_retirement_and_follow_up(self):
        base = self.root / "lab"
        repo = "Test/Local"
        publisher.initialize(base, repo)
        for f in (
            "datasets/cmp-field.json",
            "data/cmp-field.csv",
            "datasets/" + self.api.index["questions"][NAME]["dataset"] + ".json",
            "questions/xray-audit.json",
            "invitations/xray-audit.json",
        ):
            shutil.copyfile(ROOT / f, base / f)
        shutil.copytree(ROOT / "observations" / NAME, base / "observations" / NAME)
        listed = base / "public_datasets.json"
        listed.write_bytes(
            encode(
                {
                    "cmp-field": json.loads(
                        (ROOT / "datasets/cmp-field.json").read_bytes()
                    )["sha256"]
                }
            )
        )
        with patch.object(catalog, "BASE", base):
            exchange.generate(True)
            sources = {repo: dict(mirror=base)}
            db = sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            watch.setup(db)

            def notices():
                return watch.poll(
                    db,
                    [dict(repo=repo, id=NAME, kind="question")],
                    watch.Budget(2000000, 20),
                    sources,
                )

            self.assertEqual(notices()["started"], 1)
            d = self.session(base, repo)
            brief = self.brief(d)
            ticket = brief["ticket"]
            forecast = d.plan(
                BUDGET, ["sky-geometry"], dict(sky=offer("ranking", ticket))
            )
            d.start(ticket)
            saved = d.finish(ticket, self.answer(brief))
            log = json.loads(Path(d.report(forecast["receipt"])["file"]).read_bytes())
            preview = d.prepare_contribution(ticket, saved["receipt"])
            packet = json.loads(Path(preview["file"]).read_bytes())
            self.assertNotIn("sources", packet)

            def current():
                return public_client.Exchange(mirror=base)

            info = handoff.check(current(), packet)
            self.assertEqual(info["review"], dict(outcome="pending", credit=None))
            before = listed.read_bytes()
            listed.write_bytes(b"{}")
            exchange.generate(True)
            self.assertFalse(current().reviews())
            with self.assertRaisesRegex(ValueError, "no active review"):
                handoff.check(current(), packet)
            listed.write_bytes(before)
            exchange.generate(True)
            stage = self.root / "incoming"
            handoff.stage(current(), packet, stage, info["review_id"])
            shutil.copyfile(stage / info["path"], base / info["path"])
            exchange.generate(True)
            self.assertFalse(current().reviews())
            self.assertEqual(
                handoff.check(current(), packet)["status"], "already_published"
            )
            notice = notices()["notices"][0]["change"]
            self.assertTrue(notice["review_request_changed"])
            self.assertEqual((notice["proposals"], notice["decisions"]), (1, 0))
            report = json.loads(current().question(NAME))
            _, view = influence.read_view(current(), NAME, report)
            self.assertEqual(
                view[brief["request"]["proposal"]]["responses"][saved["receipt"]],
                "challenges",
            )
            outcome = outcomes.trace(log, sources, watch.Budget(200000, 16))
            self.assertEqual(outcome["proposal_reviews"], {"pending": 1})
            (item,) = outcome["decisions"]["sky"]["items"]
            self.assertEqual(
                item["responds_to"],
                dict(
                    kind="challenges",
                    receipt=brief["request"]["proposal"],
                    review=brief["status"],
                ),
            )
            research.review(
                base,
                report["context"],
                saved["receipt"],
                "LocalCurator",
                "rejected",
                "Synthetic receipt for a private test.",
            )
            exchange.generate(True)
            self.assertEqual(
                outcomes.trace(log, sources, watch.Budget(200000, 16))[
                    "proposal_reviews"
                ],
                {"rejected": 1},
            )
            last = notices()
            self.assertEqual(last["pending"], 2)
            self.assertEqual(last["notices"][-1]["change"]["decisions"], 1)

    def test_geometry_against_symmetric_positions(self):
        points = {"left": (math.radians(-1), 0), "right": (math.radians(3), 0)}
        result = review_checks.margin((0, 0), points)
        self.assertEqual(result["shift_arcsec"], 3600)
        self.assertEqual(result["sides"], ["left", "right"])
        with self.assertRaises(ValueError):
            review_checks.margin((0, 0), dict(points, left=points["right"]))
