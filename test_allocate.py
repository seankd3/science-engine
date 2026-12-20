import copy
import itertools
import json
import random
import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import allocate
import public_client as client
import watch
from roundcheck import encode, receipt

ROOT = Path(__file__).resolve().parent
REPO = client.DEFAULT_REPO


def current(policy, root=ROOT, reads=32):
    return allocate.plan(policy, watch.Budget(2**21, reads), {REPO: dict(mirror=root)})


def brute(options, limits):
    feasible = []
    for n in range(len(options) + 1):
        for group in itertools.combinations(sorted(options), n):
            rows = [options[k] for k in group]
            decisions = [row["decision"] for row in rows]
            targets = [t["sha256"] for row in rows for t in row["targets"]]
            if len(set(decisions)) != len(decisions) or len(set(targets)) != len(
                targets
            ):
                continue
            cost = {k: sum(row["cost"][k] for row in rows) for k in limits}
            if any(cost[k] > limits[k] for k in limits):
                continue
            feasible.append(
                (
                    -sum(row["gain_hundredths"] for row in rows),
                    tuple(cost[k] for k in allocate.RESOURCES),
                    group,
                )
            )
    return sorted(feasible)


class Allocation(unittest.TestCase):
    def setUp(self):
        self.policy = json.loads((ROOT / "examples/priorities.json").read_bytes())
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.tmp = Path(home.name)

    def test_exact_and_counterfactuals(self):
        rng = random.Random(804)
        for _ in range(50):
            options = {}
            for i in range(8):
                options[str(i)] = dict(
                    decision=str(rng.randrange(6)),
                    cost={k: rng.randrange(4) for k in allocate.RESOURCES},
                    targets=[dict(sha256=str(rng.randrange(6)))],
                    gain_hundredths=rng.randrange(1, 8),
                )
            limits = {k: rng.randrange(4, 12) for k in allocate.RESOURCES}
            reference = brute(options, limits)
            plan = allocate.optimize(options, limits)
            self.assertEqual(tuple(plan["selected"]), reference[0][2])
            self.assertEqual(plan["expected_gain_hundredths"], -reference[0][0])
            for key in options.keys() - plan["selected"].keys():
                forced = next(row for row in reference if key in row[2])
                actual = plan["skipped"][key]
                self.assertEqual(tuple(actual["best_if_included"]), forced[2])
                self.assertEqual(actual["loss_hundredths"], forced[0] - reference[0][0])

    def test_regret_against_all_corners(self):
        rng = random.Random(733)
        for _ in range(12):
            options = {}
            for i in range(5):
                points = sorted(rng.randrange(8) for _ in range(3))
                options[str(i)] = dict(
                    decision=str(rng.randrange(4)),
                    cost={k: rng.randrange(3) for k in allocate.RESOURCES},
                    targets=[dict(sha256=str(rng.randrange(4)))],
                    forecast=dict(zip(("low", "estimate", "high"), points)),
                )
            limits = dict.fromkeys(allocate.RESOURCES, 4)
            report = allocate.assess(options, limits)
            maximum = 0
            for corner in itertools.product(("low", "high"), repeat=len(options)):
                rows = {
                    k: dict(o, gain_hundredths=o["forecast"][bound])
                    for (k, o), bound in zip(options.items(), corner)
                }
                best = -brute(rows, limits)[0][0]
                retained = sum(rows[k]["gain_hundredths"] for k in report["selected"])
                maximum = max(maximum, best - retained)
            self.assertEqual(report["sensitivity"]["max_regret_hundredths"], maximum)

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_real_questions_and_bundle(self, _):
        report = current(self.policy)
        plan = report["plan"]
        self.assertEqual(receipt(plan), report["receipt"])
        self.assertEqual(sorted(plan["selected"]), ["missing-days", "voyage-log"])
        self.assertEqual(plan["expected_gain_hundredths"], 1400)
        self.assertEqual(plan["planned"]["bytes"], 2613602)
        self.assertEqual(plan["sensitivity"]["max_regret_hundredths"], 330)
        self.assertEqual(plan["sensitivity"]["alternative"], ["wave-comparison"])
        self.assertEqual(plan["skipped"]["wave-comparison"]["loss_hundredths"], 200)
        self.assertEqual(plan["skipped"]["source-fit"]["reason"], "missing_skills")
        self.policy["budget"]["review_minutes"] = 8
        plan = current(self.policy)["plan"]
        self.assertEqual(list(plan["selected"]), ["wave-comparison"])
        self.assertEqual(plan["planned"]["bytes"], 1502906)
        self.assertEqual(plan["sensitivity"]["max_regret_hundredths"], 0)
        self.assertEqual(
            [len(t["tasks"]) for t in plan["selected"]["wave-comparison"]["targets"]],
            [24, 24],
        )
        self.policy["budget"]["bytes"] = 1502905
        plan = current(self.policy)["plan"]
        self.assertEqual(plan["skipped"]["wave-comparison"]["shortfall"], dict(bytes=1))
        self.assertEqual(list(plan["selected"]), ["missing-days"])

    def test_reject_stale_and_underfunded(self):
        p = self.policy
        first = current(p)
        root = self.tmp / "changed"
        shutil.copytree(ROOT / "public/v1", root / "public/v1")
        index = root / "public/v1/index.json"
        data = json.loads(index.read_bytes())
        data["questions"]["wave-peaks"]["next"]["stop"] = "Different instructions"
        index.write_bytes(encode(data))
        updated = current(p, root)
        self.assertEqual(
            updated["plan"]["skipped"]["missing-days"]["reason"], "retired_or_changed"
        )
        folder = self.tmp / "reservations"
        with self.assertRaisesRegex(ValueError, "plan changed"):
            allocate.reserve(updated, first["receipt"], folder, "first-pass")
        self.assertFalse(folder.exists())
        with self.assertRaises(watch.Limit):
            current(p, reads=1)
        p["options"]["wave-comparison"]["targets"][0]["report"] = "0" * 64
        self.assertEqual(
            current(p)["plan"]["skipped"]["wave-comparison"]["reason"],
            "retired_or_changed",
        )
        p["skills"] = []
        nothing = current(p)
        self.assertEqual(nothing["plan"]["selected"], {})
        with self.assertRaisesRegex(ValueError, "nothing"):
            allocate.reserve(nothing, nothing["receipt"], folder, "first-pass")

    def test_duplicate_reservation_and_policy_tamper(self):
        report = current(self.policy)

        def book(_):
            try:
                return allocate.reserve(report, report["receipt"], self.tmp, "batch-01")
            except ValueError as err:
                return str(err)

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(book, range(8)))
        self.assertEqual(results.count("allocation cycle already reserved"), 7)
        path = self.tmp / "batch-01.json"
        self.assertEqual(
            json.loads(path.read_bytes()), dict(cycle="batch-01", **report)
        )
        self.assertEqual(list(self.tmp.iterdir()), [path])
        report["plan"]["planned"]["tokens"] = 0
        with self.assertRaisesRegex(ValueError, "plan changed"):
            allocate.reserve(report, report["receipt"], self.tmp, "batch-02")
        with self.assertRaises(ValueError):
            allocate.reserve(report, report["receipt"], self.tmp, "../cycle")

    def test_incomplete_source_and_bad_inputs(self):
        with self.assertRaises(ValueError):
            allocate.plan(self.policy, watch.Budget(100, 10), {})
        for field, value in [
            ("chance_percent", dict(low=3, estimate=2, high=5)),
            ("chance_percent", dict(low=1, estimate=2, high=101)),
            ("chance_percent", dict(low=False, estimate=1, high=100)),
            ("chance_percent", False),
            ("value", 0),
            ("targets", []),
            ("script", "run"),
        ]:
            bad = copy.deepcopy(self.policy)
            bad["options"]["missing-days"][field] = value
            with self.assertRaises(ValueError):
                allocate.validate(bad)
        for price in (-1, 0.3, False, None):
            self.policy["options"]["source-fit"]["cost"]["review_minutes"] = price
            with self.assertRaises(ValueError):
                allocate.validate(self.policy)
