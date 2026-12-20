import copy
import gzip
import json
import shutil
import tempfile
import unittest
from collections import Counter
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import desk
import nearby
import outcomes
import public_client
import research
import watch
from examples.recalculate import solve
from roundcheck import encode, receipt
from test_session_plan import BUDGET, offer

ROOT = Path(__file__).resolve().parent
REPO = public_client.DEFAULT_REPO
AUDIT = ROOT / "audits/wave-peaks"
TRACE = AUDIT / "9acdd1a3b669cb8c74cd2b140142d93f6aab4f8011a2ada022a6626a2e9e1746.json"


def follow(data, root=ROOT):
    return outcomes.trace(data, {REPO: dict(mirror=root)}, watch.Budget(2000000, 32))


class History(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.d = desk.Desk(
            [dict(mirror=ROOT, repo=REPO)],
            self.path,
            "Someone",
            watch.Budget(3500000, 64),
            5,
        )
        self.addCleanup(self.d.db.close)

    def ticket(self, kind):
        return self.d.describe(self.d.find(kind)["items"][0]["choice"])["ticket"]

    def test_staged_failed_and_unrelated(self):
        d = self.d
        t = self.ticket("repeat")
        other = self.ticket("work")
        opts = dict(check=offer("comparison", t))
        row = d.plan(BUDGET, ["catalog-analysis"], opts)
        key = row["receipt"]
        before = d.report(key)
        self.assertEqual(before, d.report(key))
        self.assertEqual(before["local_outputs"], 0)
        # A repeated identical plan must preserve the failed attempt.
        with self.assertRaises(ValueError):
            d.finish(t, {})
        d.plan(BUDGET, ["catalog-analysis"], opts)
        self.assertEqual(d.report(key)["failed_calls"], 1)
        folder = Path(d.start(t)["worker"])
        d.start(other)
        mid = d.report(key)
        self.assertEqual(mid["other_calls"], 1)
        self.assertEqual(mid["observed"]["jobs"], 2)
        self.assertEqual(mid["local_outputs"], 0)
        unfinished = json.loads(open_record(mid))
        self.assertEqual(
            follow(unfinished)["decisions"]["check"]["items"][0]["status"],
            "no_local_output",
        )
        output = solve(folder)
        output.pop("check")
        result = d.finish(
            t, dict(output, limitations="Local exercise using the example code.")
        )
        end = d.report(key)
        self.assertEqual(end["local_outputs"], 1)
        self.assertNotEqual(before["receipt"], end["receipt"])
        self.assertEqual(open_record(mid), encode(unfinished))
        report = follow(json.loads(open_record(end)))
        item = report["decisions"]["check"]["items"][0]
        self.assertEqual(item["status"], "not_in_snapshot")
        self.assertEqual(item["output"], result["receipt"])
        d.plan(BUDGET, ["catalog-analysis"], opts)
        with self.assertRaisesRegex(ValueError, "latest plan"):
            d.report(key)

    def test_public_return_and_work(self):
        d = self.d
        # Generate a private mirror which publishes these exact local outputs.
        t = self.ticket("repeat")
        work = self.ticket("work")
        forecast = d.plan(
            BUDGET,
            ["catalog-analysis", "wave-clock"],
            dict(batch=offer("batch", t, work)),
        )
        path = Path(d.start(t)["worker"])
        answer = solve(path)
        answer.pop("check")
        submission = d.finish(
            t, dict(answer, limitations="Prior exposure to results. Example only.")
        )
        batch = d.start(work)
        data = json.loads(open_record(d.report(forecast["receipt"])))
        self.assertEqual(outcomes.check(data)["local_outputs"], 2)
        mirror = self.path / "mirror"
        index = json.loads((ROOT / "public/v1/index.json").read_bytes())

        def store(obj, doc):
            raw = encode(obj)
            file = mirror / "public/v1" / doc["path"]
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(raw)
            doc.update(sha256=receipt(obj), bytes=len(raw))

        shutil.copytree(ROOT / "public/v1", mirror / "public/v1")
        info = index["repeats"]["xray-field"]["returns"]
        records = json.loads((mirror / "public/v1" / info["path"]).read_bytes())
        records[submission["receipt"]] = json.loads(
            Path(submission["file"]).read_bytes()
        )
        store(records, info)
        (job,) = json.loads(Path(batch["file"]).read_bytes())
        item = index["work"]["wave-2024"]
        report = json.loads(
            (mirror / "public/v1" / item["report"]["path"]).read_bytes()
        )
        report["results"][job["task"]] = dict(entry=job, receipt=receipt(job))
        item["open"].remove(job["task"])
        store(report, item["report"])
        (mirror / "public/v1/index.json").write_bytes(encode(index))
        a, b = follow(data, mirror)["decisions"]["batch"]["items"]
        self.assertTrue(a["agreement"])
        self.assertEqual(b["status"], "published_batch_entry")

    def test_pending_acceptance_and_withdrawal(self):
        data = json.loads(TRACE.read_bytes())
        self.assertEqual(receipt(data), TRACE.stem)
        summary = outcomes.check(data)
        self.assertEqual(summary["observed"], summary["predicted"])
        outcome = follow(data)
        self.assertEqual(outcome["decisions_with_citations"], ["missing-days"])
        rows = outcome["decisions"]["missing-days"]["items"]
        item = rows[0]
        self.assertEqual(outcome["proposal_reviews"], {item["review"]["outcome"]: 1})
        self.assertTrue(item["uses"])
        self.assertEqual(rows[1]["status"], "local_audit")
        self.assertTrue(rows[1]["same_series"])
        # Exercise changes on a synthetic view of this question. No real reviews.
        old = json.loads((ROOT / "public/v1/questions/wave-peaks.json").read_bytes())

        old["decisions"] = []
        old["summary"] = research.summarize(old["context"], old["proposals"], [])

        # Test a separate reader without a use history.
        class Reader:
            index = {"questions": {"wave-peaks": {}}}

            def question(self, name):
                return encode(old)

        target = data["plan"]["selected"]["missing-days"]["targets"][0]
        self.assertEqual(
            outcomes.lookup(Reader(), target, item["output"])["review"]["outcome"],
            "pending",
        )
        for label, credit in [("accepted", "fixture"), ("withdrawn", None)]:
            old["decisions"].append(
                dict(
                    previous=old["summary"]["head"],
                    reviewer="FixtureReviewer",
                    reason="Simulated review for this test.",
                    receipt=item["output"],
                    credit=credit,
                    outcome=label,
                )
            )
            old["summary"] = research.summarize(
                old["context"], old["proposals"], old["decisions"]
            )
            view = outcomes.lookup(Reader(), target, item["output"])
            self.assertEqual(view["review"]["credit"], credit)
            self.assertEqual(view["decision"]["outcome"], label)
        old["summary"]["latest"][item["output"]]["credit"] = "fixture"
        with self.assertRaisesRegex(ValueError, "credit differs"):
            outcomes.lookup(Reader(), target, item["output"])
        altered = copy.deepcopy(data)
        altered["plan"]["selected"]["missing-days"]["forecast"]["estimate"] += 1
        altered["plan_receipt"] = receipt(altered["plan"])
        with self.assertRaisesRegex(ValueError, "forecast"):
            follow(altered)
        bad = copy.deepcopy(data)
        bad["priorities"]["budget"]["tokens"] += 1
        with self.assertRaisesRegex(ValueError, "priorities"):
            follow(bad)
        with self.assertRaises(watch.Limit):
            outcomes.trace(data, {REPO: dict(mirror=ROOT)}, watch.Budget(100, 1))

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_nearby_comparison_from_original_rows(self, _):
        # Reconstruct each day by hour from the NOAA text. Use sorted dates
        # and nearest predecessor/successor, independent of the grid algorithm.
        source = {}
        with gzip.open(ROOT / "data/monterey-2022.txt.gz", "rt", encoding="ascii") as f:
            header = next(f).split()
            next(f)
            for line in f:
                row = dict(zip(header, line.split()))
                if row["mm"] != "40" or row["WVHT"] == "99.00":
                    continue
                key = date(int(row["#YY"]), int(row["MM"]), int(row["DD"]))
                source.setdefault(key, {})[row["hh"]] = int(Decimal(row["WVHT"]) * 100)
        complete = sorted(k for k, v in source.items() if len(v) == 24)
        report = json.loads((AUDIT / "nearby.json").read_bytes())
        self.assertEqual(report["test"], nearby.TEST)
        used = Counter()
        monthly = []
        local = []
        for day, row in source.items():
            if len(row) != 23:
                continue
            record = report["dates"][str(day)]
            left = max((k for k in complete if k < day), default=None)
            right = min((k for k in complete if k > day), default=None)
            pair = [
                k if k and abs((day - k).days) <= 7 else None for k in (left, right)
            ]
            self.assertEqual(
                [str(k) if k else None for k in pair],
                [record["before"], record["after"]],
            )
            if None in pair:
                continue
            used.update(pair)

            def diff(controls):
                peaks = [max(source[k][h] for h in row) for k in controls]
                return max(row.values()) - Fraction(sum(peaks), len(peaks))

            local.append(diff(pair))
            monthly.append(diff([k for k in complete if k.month == day.month]))
            self.assertEqual(Fraction(record["nearby_cm"]), local[-1])
            self.assertEqual(Fraction(record["monthly_cm"]), monthly[-1])
        self.assertEqual(len(local), report["eligible"])
        self.assertEqual({str(k): n for k, n in used.items()}, report["uses"])
        self.assertEqual(sum(local) / len(local), Fraction(report["nearby_cm"]))
        self.assertEqual(
            sum(monthly) / len(monthly), Fraction(report["monthly_subset_cm"])
        )


def open_record(row):
    raw = Path(row["file"]).read_bytes()
    assert receipt(json.loads(raw)) == row["receipt"]
    return raw
