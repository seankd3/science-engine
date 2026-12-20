import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import desk
import public_client
import research
import returns
import volunteer
import watch
from examples.recalculate import solve
from roundcheck import receipt

BASE = Path(__file__).resolve().parent
LOCAL = dict(repo=public_client.DEFAULT_REPO, mirror=BASE)


class DeskTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def session(self, jobs=1, sources=None, reads=64, maximum=4 * 1024**2):
        d = desk.Desk(
            sources or [LOCAL],
            self.tmp / "desk",
            "TestAgent",
            watch.Budget(maximum, reads),
            jobs,
        )
        self.addCleanup(d.db.close)
        return d

    def ticket(self, d, kind, name):
        selected = next(r for r in d.find(kind)["items"] if r["id"] == name)
        return d.describe(selected["choice"])["ticket"]

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_shared_across_local_projects(self, _):
        other = self.tmp / "other"
        shutil.copytree(BASE / "public/v1", other / "public/v1")
        path = other / "public/v1/index.json"
        doc = json.loads(path.read_bytes())
        doc["repository"] = "Example/Other"
        path.write_text(json.dumps(doc))
        d = self.session(
            sources=[
                LOCAL,
                dict(repo="Example/Other", mirror=other),
                dict(repo="Missing/Other", mirror=self.tmp),
            ]
        )
        page = d.find()
        self.assertEqual(page["unavailable"], ["Missing/Other"])
        found = list(page["items"])
        while page["next_offset"] is not None:
            page = d.find(offset=page["next_offset"])
            found.extend(page["items"])
        self.assertEqual(len({row["choice"] for row in found}), page["total"])
        xray = d.find("repeat", "catalog-analysis")["items"]
        self.assertEqual(len(xray), 2)
        xray.sort(key=lambda r: r["project"] != LOCAL["repo"])
        a, b = [d.describe(r["choice"]) for r in xray]
        self.assertNotEqual(a["ticket"], b["ticket"])
        self.assertEqual(a["selection"], b["selection"])
        self.assertNotIn("reference", a)
        with self.assertRaises(ValueError):
            d.start(a["choice"])
        result = d.start(a["ticket"])
        self.assertEqual(
            result["csv"]["cmp-field"], (BASE / "data/cmp-field.csv").read_text()
        )
        again = d.start(b["ticket"])
        self.assertTrue(again["reused"])
        self.assertEqual(result["worker"], again["worker"])
        self.assertEqual(again["jobs_left"], 0)
        answer = solve(Path(result["worker"]))
        del answer["check"]
        answer["limitations"] = "Using the project demonstration."
        response = d.finish(b["ticket"], answer)
        self.assertTrue(response["comparison"]["agreement"])
        self.assertEqual(d.finish(a["ticket"], answer)["receipt"], response["receipt"])
        actual = json.loads(Path(response["file"]).read_bytes())
        self.assertEqual(
            returns.inspect(public_client.Exchange(mirror=BASE), "xray-field", actual)[
                "receipt"
            ],
            response["receipt"],
        )
        answer["results"]["hard-rank"] = 5
        with self.assertRaisesRegex(ValueError, "different return"):
            d.finish(a["ticket"], answer)
        self.assertEqual(
            d.find("repeat", "catalog-analysis")["items"][0]["local"], "returned"
        )
        with self.assertRaisesRegex(ValueError, "job limit"):
            d.start(self.ticket(d, "next", "xray-audit"))

    def test_evidence_draft_has_no_public_side_effect(self):
        d = self.session()
        ticket = self.ticket(d, "next", "canary-squid")
        with self.assertRaisesRegex(ValueError, "start this"):
            d.finish(ticket, {})
        folder = Path(d.start(ticket)["worker"])
        report = json.loads((folder / "question.json").read_bytes())["record"]
        spec = report["context"]
        body = dict(
            claim="Example to test the evidence handoff.",
            method="Only a test of the data format.",
            source="https://example.org/log",
            locator="Page 2",
            uncertainty="Simulated test only.",
            relation=dict(kind="challenges", receipt="0" * 64),
        )
        with self.assertRaisesRegex(ValueError, "missing related"):
            d.finish(ticket, body)
        body["relation"]["receipt"] = next(iter(report["proposals"]))
        result = d.finish(ticket, body)
        draft = json.loads(Path(result["file"]).read_bytes())
        preview = d.prepare_contribution(ticket, result["receipt"])
        self.assertEqual(
            json.loads(Path(preview["file"]).read_bytes())["record"], draft
        )
        info = research.inspect(BASE, spec, draft)
        self.assertEqual(info["receipt"], result["receipt"])
        self.assertFalse((BASE / info["path"]).exists())

    def test_shared_archive_distinct_questions(self):
        d = self.session(jobs=4, maximum=800000)

        def describe(kind, name):
            row = next(r for r in d.find(kind)["items"] if r["id"] == name)
            return d.describe(row["choice"])

        first = describe("series", "monterey-2022")
        second = describe("repeat", "monterey-matched")
        third = describe("repeat", "monterey-gaps")
        d.start(first["ticket"])
        remaining = d.budget.left
        self.assertLess(remaining, first["archive_bytes"])
        # A ticket can predate a cache fill by a different job.
        work = d.start(second["ticket"])
        other = d.start(third["ticket"])
        self.assertNotEqual(work["worker"], other["worker"])
        self.assertEqual(d.budget.left, remaining)
        self.assertEqual(len(solve(Path(work["worker"]))["results"]), 7)
        self.assertEqual(len(solve(Path(other["worker"]))["results"]), 6)
        self.assertEqual(
            describe("repeat", "monterey-matched")["uncached_archive_bytes"], 0
        )
        larger = describe("repeat", "three-buoys")
        self.assertEqual(
            larger["uncached_archive_bytes"], larger["archive_bytes"] - 613602
        )
        with self.assertRaisesRegex(ValueError, "budget"):
            d.start(larger["ticket"])
        self.assertEqual(d.jobs, 1)

    def test_budget_and_interrupted_fetch(self):
        d = self.session(reads=1)
        self.assertEqual(d.find()["unavailable"], [LOCAL["repo"]])
        d = self.session(maximum=150000)
        t = self.ticket(d, "repeat", "three-buoys")
        with patch.object(
            public_client.Exchange, "archive", side_effect=AssertionError
        ):
            with self.assertRaisesRegex(ValueError, "budget"):
                d.start(t)
        self.assertEqual(d.jobs, 1)
        t = self.ticket(d, "repeat", "xray-field")
        with patch.object(public_client.Exchange, "archive", side_effect=OSError):
            with self.assertRaises(OSError):
                d.start(t)
        self.assertEqual(d.jobs, 0)
        self.assertEqual(list(d.folder.iterdir()), [])
        d = self.session()
        started = d.start(self.ticket(d, "repeat", "xray-field"))
        self.assertFalse(started["reused"])

    def test_damaged_packet_cannot_be_reused_or_returned(self):
        d = self.session()
        ticket = self.ticket(d, "repeat", "xray-field")
        packet = Path(d.start(ticket)["worker"])
        raw = packet / "input-1.csv"
        raw.write_bytes(b"x" * len(raw.read_bytes()))
        with self.assertRaisesRegex(ValueError, "changed worker"):
            d.start(ticket)
        with self.assertRaisesRegex(ValueError, "changed worker"):
            d.finish(ticket, {})

    def test_real_station_replay_and_reuse(self):
        d = self.session()
        item = d.find("work")["items"][0]
        meta = d.describe(item["choice"])
        result = d.start(meta["ticket"])
        batch = json.loads(Path(result["file"]).read_bytes())
        self.assertEqual([r["task"] for r in batch], [meta["task"]])
        detail = result["origin"]["batch"]
        _, verified = volunteer.run(
            public_client.Exchange(mirror=BASE),
            meta["id"],
            detail["study"],
            batch=batch,
        )
        self.assertEqual(detail, verified)
        preview = d.prepare_contribution(
            meta["ticket"], detail["receipts"][meta["task"]]
        )
        self.assertEqual(
            json.loads(Path(preview["file"]).read_bytes())["record"], batch
        )
        second = self.session()
        t = self.ticket(second, "work", meta["id"])
        with patch.object(volunteer, "run", side_effect=AssertionError):
            self.assertTrue(second.start(t)["reused"])
        with self.assertRaises(ValueError):
            second.finish(t, {})


@unittest.skipUnless(
    sys.version_info >= (3, 11) and importlib.util.find_spec("mcp"),
    "optional agents group",
)
class AgentClient(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        from mcp import Client, StdioServerParameters

        with tempfile.TemporaryDirectory() as tmp:
            params = StdioServerParameters(
                command=sys.executable,
                args=[
                    "-EB",
                    str(BASE / "science_mcp.py"),
                    "--handle",
                    "DeskTest",
                    "--max-jobs",
                    "2",
                    "--out",
                    tmp,
                ],
                cwd=tmp,
            )
            async with Client(params, read_timeout_seconds=40) as agent:
                tools = await agent.list_tools()
                self.assertEqual(
                    {t.name for t in tools.tools},
                    {
                        "find_work",
                        "describe_work",
                        "plan_work",
                        "report_plan",
                        "prepare_contribution",
                        "match_readings",
                        "start_work",
                        "save_result",
                    },
                )

                async def call(name, **args):
                    result = await agent.call_tool(name, args)
                    self.assertFalse(result.is_error, result.content)
                    return result.structured_content

                listing = await call("find_work", skill="catalog-analysis")
                choice = next(
                    i["choice"] for i in listing["items"] if i["id"] == "xray-field"
                )
                task = await call("describe_work", choice=choice)
                ticket = task["ticket"]
                staged = await call("start_work", ticket=ticket)
                self.assertEqual(staged["jobs_left"], 1)
                answer = solve(Path(staged["worker"]))
                del answer["check"]
                answer.update(
                    limitations="Testing the public worker and a deliberate discrepancy."
                )
                answer["results"]["hard-rank"] += 1
                result = await call("save_result", ticket=ticket, answer=answer)
                preview = await call(
                    "prepare_contribution", ticket=ticket, receipt=result["receipt"]
                )
                packet = json.loads(Path(preview["file"]).read_bytes())
                self.assertEqual(
                    packet["record"], json.loads(Path(result["file"]).read_bytes())
                )
                self.assertEqual(packet["receipt"], result["receipt"])
                self.assertEqual(preview["reads_left"], result["reads_left"])
                self.assertEqual(
                    preview["issue_form"],
                    "https://github.com/seankd3/science-engine/issues/new?template=contribution.yml",
                )
                self.assertEqual(
                    set(result["comparison"]["differences"]), {"hard-rank"}
                )
                self.assertEqual(
                    receipt(json.loads(Path(result["file"]).read_bytes())),
                    result["receipt"],
                )

                # The existing calculation already paid for this review's field.
                listing = await call("find_work", kind="review", skill="sky-geometry")
                (row,) = listing["items"]
                detail = await call("describe_work", choice=row["choice"])
                self.assertEqual(detail["uncached_archive_bytes"], 0)
                ticket = detail["ticket"]
                start = await call("start_work", ticket=ticket)
                self.assertEqual(start["jobs_left"], 0)
                request = detail["request"]
                reply = dict(
                    claim="A simulated objection from the test client.",
                    method="Compare the catalog and hard coordinates.",
                    locator="Example only",
                    source="https://example.org/field",
                    uncertainty="Same field data. No independent evidence.",
                    relation=dict(kind="challenges", receipt=request["proposal"]),
                )
                result = await call("save_result", ticket=ticket, answer=reply)
                share = await call(
                    "prepare_contribution", ticket=ticket, receipt=result["receipt"]
                )
                obj = json.loads(Path(share["file"]).read_bytes())
                self.assertEqual(obj["kind"], "review")
                self.assertEqual(obj["selection"], receipt(request))
                self.assertEqual(obj["record"]["relation"], reply["relation"])
