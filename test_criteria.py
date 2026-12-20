"""Check the decision path against real returns and adverse submissions."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import criteria
import desk
import handoff
import network
import outcomes
import public_client
import repeat
import returns
import watch
from examples.recalculate import solve
from roundcheck import receipt
from test_session_plan import BUDGET, offer

ROOT = Path(__file__).resolve().parent
GRAY = "kodiak-brightness"
PIXEL = "kodiak-frame"
WAVES = "three-buoys"


class Rules(unittest.TestCase):
    def setUp(self):
        self.api = public_client.Exchange(mirror=ROOT)

    def calculate(self, name, **changes):
        task, _, pin = repeat.open_task(self.api, name)
        numbers = repeat.reference(self.api, name, task)
        answer = dict(
            check=pin,
            method="Synthetic disagreement for tests.",
            exposure="seen",
            results=dict(numbers, **changes),
        )
        return repeat.compare(self.api, name, answer)[0]

    def test_boundary_and_wrong_values(self):
        same = self.calculate(GRAY, **{"gray-1": 182})
        self.assertFalse(same["agreement"])
        verdict = same["criterion"]
        self.assertFalse(verdict["changed"])
        self.assertEqual(verdict["reference"]["passed"], 7)
        self.assertTrue(verdict["returned"]["checks"]["gray-6"])  # exactly two
        changed = self.calculate(GRAY, **{"gray-6": 56})["criterion"]
        self.assertEqual(changed["returned"]["passed"], 6)
        self.assertTrue(changed["changed"])
        bad = self.calculate(GRAY, **{"gray-6": 300})["criterion"]
        self.assertIsNone(bad["changed"])
        self.assertIsNone(bad["returned"])
        self.assertEqual(bad["status"], "invalid_measurements")
        self.assertNotIn("criterion", self.calculate("xray-field"))

    def test_station_denominators_and_published_returns(self):
        report = returns.replay(self.api, WAVES)
        token = next(iter(report["returns"]))
        self.assertFalse(report["effects"][token]["changed"])
        old = report["criterion"]
        target = dict(kind="repeat", id=WAVES, sha256=report["check"])
        self.assertEqual(
            outcomes.lookup(self.api, target, token)["criterion"],
            {**old, **report["effects"][token]},
        )
        self.assertEqual(
            old["reference"]["checks"],
            dict(bodega=True, canaveral=True, monterey=False),
        )
        self.assertEqual(
            old["sha256"], self.api.index["repeats"][WAVES]["criterion"]["sha256"]
        )
        for h, changed in [(89, False), (90, True), (101, None)]:
            result = self.calculate(WAVES, **{"monterey-days": 100, "monterey-hits": h})
            self.assertIs(result["criterion"]["changed"], changed)
        self.assertIsNone(
            self.calculate(WAVES, **{"monterey-days": 0})["criterion"]["changed"]
        )

    def test_pins_invalid_rules_and_replacement(self):
        doc = json.loads(
            (ROOT / f"public/v1/repeats/{GRAY}/criterion.json").read_bytes()
        )
        values = doc["rule"]["labels"]
        for overrides in [
            dict(required=0),
            dict(required=True),
            dict(tolerance=-1),
            dict(kind="run"),
            dict(labels=values | {"extra": 1}),
        ]:
            with self.assertRaises(ValueError):
                criteria.validate(
                    dict(doc, rule=dict(doc["rule"], **overrides)), doc["check"], values
                )
        wave = json.loads(
            (ROOT / f"public/v1/repeats/{WAVES}/criterion.json").read_bytes()
        )
        wave["rule"]["groups"]["monterey"]["total"] = "bodega-days"
        with self.assertRaisesRegex(ValueError, "use every measure once"):
            criteria.evaluate(
                wave["rule"],
                json.loads((ROOT / f"repeats/{WAVES}.json").read_bytes())["expected"],
            )
        with self.assertRaisesRegex(ValueError, "wrong criterion"):
            criteria.validate(doc, "0" * 64, values)
        item = self.api.index["repeats"][GRAY]
        original = network.repeat_pin(GRAY, item)
        item["criterion"]["sha256"] = "1" * 64
        self.assertEqual(network.repeat_pin(GRAY, item), original)
        with self.assertRaisesRegex(ValueError, "snapshot"):
            self.calculate(GRAY)
        item["criterion"]["bytes"] = 8193
        with self.assertRaisesRegex(ValueError, "descriptor"):
            network.repeat_pin(GRAY, item)

    def test_two_methods_one_archive_full_cost_and_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = desk.Desk(
                [dict(mirror=ROOT, repo=public_client.DEFAULT_REPO)],
                Path(tmp),
                "ExampleLab",
                watch.Budget(1800000, 64),
                2,
            )
            self.addCleanup(d.db.close)
            selected = {
                r["id"]: d.describe(r["choice"])
                for r in d.find("repeat", "video-alignment")["items"]
            }
            pair = [selected[k]["ticket"] for k in (GRAY, PIXEL)]
            with patch.object(watch.Reader, "read", side_effect=AssertionError):
                plan = d.plan(
                    BUDGET, ["video-alignment"], dict(audit=offer("pair", *pair))
                )["plan"]
            charge = plan["planned"]
            # One archive, two references, two rules, one shared proposal report.
            self.assertEqual(charge["reads"], 6)
            d.budget.remaining = 6
            d.budget.left = charge["response_bytes"] + 1
            for ticket in pair:
                work = d.start(ticket)
                folder = Path(work["worker"])
                self.assertEqual(
                    {f.name for f in folder.iterdir()},
                    {"answer.json", "task.json", "input-1.csv"},
                )
                answer = solve(folder)
                answer.pop("check")
                if ticket == pair[0]:
                    answer["results"]["gray-6"] = 56
                result = d.finish(
                    ticket,
                    dict(
                        answer, limitations="Synthetic tests only, no new observations."
                    ),
                )
                self.assertEqual(
                    result["comparison"]["criterion"]["changed"], ticket == pair[0]
                )
                if ticket == pair[0]:
                    first = result
            self.assertEqual((d.jobs, d.budget.remaining, d.budget.left), (0, 0, 1))
            entry = json.loads(Path(first["file"]).read_bytes())
            packet = handoff.prepare(self.api, "repeat", GRAY, entry)
            checked = handoff.check(self.api, packet)
            self.assertEqual(
                checked["comparison"]["criterion"], first["comparison"]["criterion"]
            )
            self.assertEqual(receipt(entry), first["receipt"])
