"""Compare session plans with the actual reads needed to save answers."""

import importlib.util
import itertools
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import allocate
import desk
import public_client
import watch
from examples.recalculate import solve
from roundcheck import receipt

ROOT = Path(__file__).resolve().parent
EMPTY = dict.fromkeys(allocate.RESOURCES, 0)
SKILLS = ["time-series"]
BUDGET = dict(EMPTY, bytes=2000000, review_minutes=10)


def offer(label, *tickets, value=10, minutes=1, extra=0):
    return dict(
        decision=label,
        why="Test one local forecast.",
        targets=list(tickets),
        value=value,
        chance_percent=dict(low=10, estimate=50, high=90),
        cost=dict(EMPTY, review_minutes=minutes, bytes=extra),
    )


class Planning(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = desk.Desk(
            [dict(mirror=ROOT, repo=public_client.DEFAULT_REPO)],
            Path(tmp.name),
            "Planner",
            watch.Budget(3000000, 64),
            2,
        )
        self.addCleanup(self.d.db.close)
        self.ticket = {
            r["id"]: self.d.describe(r["choice"])["ticket"]
            for r in self.d.find("repeat", "time-series")["items"]
        }
        self.a = self.ticket["monterey-gaps"]
        self.b = self.ticket["monterey-matched"]
        self.options = dict(
            bounds=offer("bounds", self.a, extra=3),
            match=offer("match", self.b, extra=4),
        )

    def plan(self, budget=BUDGET):
        return self.d.plan(budget, SKILLS, self.options)["plan"]

    def finish(self, t):
        staged = self.d.start(t)
        answer = solve(Path(staged["worker"]))
        answer.pop("check")
        ret = self.d.finish(
            t, dict(answer, limitations="Demonstration with known answers.")
        )
        self.assertTrue(ret["comparison"]["agreement"])

    def test_forecast_and_completed_cost(self):
        d = self.d
        before = d.status()
        # A plan cannot read an answer, the observations or the claim.
        with patch.object(watch.Reader, "read", side_effect=AssertionError):
            result = d.plan(BUDGET, SKILLS, self.options)
            self.assertEqual(result["receipt"], receipt(result["plan"]))
            self.assertEqual(result, d.plan(BUDGET, SKILLS, self.options))
        self.assertEqual(before, d.status())
        self.assertFalse(list(d.folder.iterdir()))
        p = result["plan"]
        self.assertEqual(set(p["selected"]), set(self.options))
        self.assertEqual(list(p["shared_inputs"].values()), [[self.a, self.b]])
        self.assertEqual(p["planned"]["reads"], 4)
        self.assertEqual(p["planned"]["bytes"], p["planned"]["response_bytes"] + 7)
        self.assertEqual(p["planned"]["jobs"], 2)
        d.budget.left = p["planned"]["response_bytes"] + 1
        d.budget.remaining = 4
        self.finish(self.b)
        mid = self.plan()
        self.assertEqual(set(mid["selected"]), {"bounds"})
        self.assertEqual(mid["planned"]["reads"], 1)
        self.assertEqual(mid["skipped"]["match"]["reason"], "inspect_local_work")
        self.finish(self.a)
        self.assertEqual((d.jobs, d.budget.left, d.budget.remaining), (0, 1, 0))
        self.assertFalse(self.plan()["selected"])

    def test_limits_allow_checks_and_resumption(self):
        d = self.d
        cost = self.plan()["planned"]
        d.budget.left = cost["response_bytes"]
        self.assertEqual(len(self.plan()["selected"]), 1)
        d.budget.left += 1
        small = dict(BUDGET, bytes=cost["bytes"] - 1)
        self.assertEqual(len(self.plan(small)["selected"]), 1)
        d.budget.remaining = 3
        self.assertEqual(len(self.plan()["selected"]), 1)
        d.budget.remaining = 4
        d.jobs = 1
        self.assertEqual(len(self.plan()["selected"]), 1)
        d.start(self.a)
        remaining = self.plan()
        self.assertEqual(list(remaining["selected"]), ["bounds"])
        self.assertEqual(remaining["planned"]["reads"], 2)
        self.assertEqual(remaining["planned"]["jobs"], 0)
        d.budget.remaining = 1
        self.assertFalse(self.plan()["selected"])
        self.assertEqual(self.plan()["skipped"]["bounds"]["shortfall"], {"reads": 1})

    def test_bundle_and_alternatives(self):
        self.options["both"] = offer("both", self.a, self.b, value=21)
        result = self.plan()
        self.assertEqual(list(result["selected"]), ["both"])
        self.assertEqual(result["skipped"]["match"]["loss_hundredths"], 50)
        self.assertEqual(result["sensitivity"]["max_regret_hundredths"], 1590)
        self.assertEqual(result["planned"]["reads"], 4)
        self.assertEqual(result["planned"]["jobs"], 2)
        self.assertFalse(self.d.plan(BUDGET, [], self.options)["plan"]["selected"])
        self.options["both"]["targets"] = [self.a, self.a]
        with self.assertRaisesRegex(ValueError, "duplicate job"):
            self.plan()
        self.options["both"]["targets"] = ["0" * 64]
        with self.assertRaisesRegex(ValueError, "describe"):
            self.plan()

    def test_one_hour_and_evidence_request(self):
        d = self.d
        work = d.describe(d.find("work")["items"][0]["choice"])
        row = d.find("next")["items"][0]
        question = d.describe(row["choice"])
        options = dict(pair=offer("mixed", work["ticket"], question["ticket"]))
        skills = ["wave-clock", row["skill"]]
        before = d.status()
        plan = d.plan(BUDGET, skills, options)["plan"]
        self.assertEqual(plan["planned"]["reads"], 1)
        self.assertEqual(plan["planned"]["bytes"], work["archive_bytes"])
        self.assertEqual(plan["selected"]["pair"]["targets"][0]["hour"], work["task"])
        d.start(question["ticket"])
        batch = d.start(work["ticket"])
        self.assertEqual(before["bytes_left"] - d.budget.left, plan["planned"]["bytes"])
        Path(batch["file"]).unlink()
        result = d.plan(BUDGET, skills, options)["plan"]
        self.assertEqual(result["skipped"]["pair"]["targets"][0]["local"], "incomplete")

    def test_only_cached_work_can_start_with_exhausted_budget(self):
        d = self.d
        row = d.find("next")["items"][0]
        ticket = d.describe(row["choice"])["ticket"]
        d.budget.left = 0
        d.budget.remaining = 0
        opts = dict(study=offer("study", ticket), repeat=offer("repeat", self.a))
        plan = d.plan(BUDGET, [row["skill"], *SKILLS], opts)["plan"]
        self.assertEqual(list(plan["selected"]), ["study"])
        self.assertEqual(plan["planned"]["response_bytes"], 0)
        self.assertEqual(d.start(ticket)["bytes_left"], 0)
        with self.assertRaisesRegex(ValueError, "budget"):
            d.start(self.a)

    def test_cross_kind_and_corrupt_cache(self):
        row = next(
            r for r in self.d.find("series")["items"] if r["id"] == "monterey-2022"
        )
        audit = self.d.describe(row["choice"])["ticket"]
        self.options["audit"] = offer("audit", audit, value=20)
        self.assertEqual(len(self.plan()["shared_inputs"]), 1)
        self.d.start(audit)
        self.assertEqual(self.plan()["planned"]["reads"], 2)
        self.d.db.execute("UPDATE objects SET body=x'01' WHERE length(body)=613602")
        with self.assertRaisesRegex(ValueError, "damaged"):
            self.plan()

    def test_exact_union_cost_on_small_portfolios(self):
        rng = random.Random(210)
        sizes = {k: rng.randrange(1, 50) for k in range(6)}
        for _ in range(50):
            options = {}
            limits = dict(
                BUDGET,
                bytes=rng.randrange(40, 180),
                jobs=4,
                reads=rng.randrange(2, 6),
                response_bytes=130,
            )
            for key in "abcdefg":
                docs = {k: n for k, n in sizes.items() if rng.randrange(3) == 0}
                total = sum(docs.values())
                cost = dict(
                    EMPTY,
                    bytes=total + rng.randrange(20),
                    jobs=1,
                    reads=len(docs),
                    response_bytes=total,
                )
                options[key] = dict(
                    targets=[dict(sha256=key)],
                    decision=key,
                    cost=cost,
                    downloads=docs,
                    gain_hundredths=rng.randrange(1, 10),
                )
            rows = []
            for size in range(5):
                for group in itertools.combinations(options, size):
                    docs = set().union(*(options[k]["downloads"] for k in group))
                    transfer = sum(sizes[d] for d in docs)
                    spent = transfer + sum(
                        options[k]["cost"]["bytes"]
                        - options[k]["cost"]["response_bytes"]
                        for k in group
                    )
                    if (
                        spent <= limits["bytes"]
                        and transfer <= 130
                        and len(docs) <= limits["reads"]
                    ):
                        rows.append(
                            (
                                -sum(options[k]["gain_hundredths"] for k in group),
                                spent,
                                size,
                                len(docs),
                                transfer,
                                group,
                            )
                        )
            best = min(rows)
            p = allocate.optimize(options, limits)
            self.assertEqual(
                (tuple(p["selected"]), p["planned"]["bytes"]), (best[-1], best[1])
            )


@unittest.skipUnless(
    sys.version_info >= (3, 11) and importlib.util.find_spec("mcp"),
    "optional agents group",
)
class Example(unittest.TestCase):
    def test_review_budget_carries_over(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = subprocess.check_output(
                [
                    sys.executable,
                    "-EB",
                    str(ROOT / "examples/plan_agent.py"),
                    "--minutes",
                    "5",
                    "--out",
                    tmp,
                ],
                cwd=tmp,
                timeout=90,
            )
            data = json.loads(run)
            self.assertEqual(data["selected"], ["monterey-gaps"])
            self.assertEqual(data["remaining_budget"]["review_minutes"], 0)
            self.assertFalse(data["remaining_choices"])
            self.assertEqual(data["predicted"], data["actual"])
            self.assertFalse(data["returns"]["monterey-gaps"]["differences"])
