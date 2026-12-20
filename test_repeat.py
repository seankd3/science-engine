import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import allocate
import catalog
import exchange
import network
import public_client as client
import publisher
import repeat
import research
import watch
from examples.recalculate import solve
from roundcheck import MAX_PACKET, encode, receipt

BASE = Path(__file__).resolve().parent
XRAY = "xray-field"


class Repeat(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.api = client.Exchange(mirror=BASE)
        self.folder = self.home / "task"

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_real_packets_no_reference_or_claim_reads(self, _):
        sizes = {
            "kodiak-frame": 356294,
            "kodiak-brightness": 356294,
            "monterey-matched": 613602,
            "monterey-gaps": 613602,
            "three-buoys": 1747166,
            XRAY: 1241,
        }
        for name, total in sizes.items():
            folder = self.home / name
            with patch.object(self.api, "read", wraps=self.api.read) as calls:
                fetched = repeat.fetch(self.api, name, folder, total)
                paths = [call.args[0] for call in calls.call_args_list]
                self.assertEqual(
                    paths[:2], [f"repeats/{name}/task.json", "datasets.json"]
                )
                self.assertTrue(all(p.startswith("../../data/") for p in paths[2:]))
                self.assertEqual(len(paths), 2 + fetched["inputs"])
            self.assertEqual(total, fetched["input_bytes"])
            task = json.loads((folder / "task.json").read_bytes())
            self.assertEqual(set(task), {"task", "sources", "check"})
            self.assertNotIn("expected", task["task"])
            self.assertEqual(len(list(folder.iterdir())), 2 + fetched["inputs"])
            answer = solve(folder)
            result, report = repeat.compare(self.api, name, answer)
            self.assertTrue(result["agreement"], result)
            self.assertEqual(result["answer"], receipt(answer))
            self.assertEqual(result["proposal"], task["task"]["proposal"])
            self.assertIn(result["proposal"], report["proposals"])

    def test_mismatch_and_response_for_curator(self):
        repeat.fetch(self.api, XRAY, self.folder, 1241)
        answer = solve(self.folder)
        answer["results"]["catalog-rank"] += 1
        result, report = repeat.compare(self.api, XRAY, answer)
        self.assertFalse(result["agreement"])
        self.assertEqual(
            result["differences"], {"catalog-rank": dict(returned=4, reference=3)}
        )
        proposal = repeat.draft(result, report, answer, "other-lab")
        self.assertIn("differs", proposal["claim"])
        self.assertIn(result["answer"], proposal["locator"])
        seed = self.home / "review"
        shutil.copytree(
            BASE / "observations/xray-audit", seed / "observations/xray-audit"
        )
        body = research.prepare(
            seed,
            report["context"],
            proposal,
            dict(kind="challenges", receipt=result["proposal"]),
        )
        updated = research.build(seed, report["context"])
        self.assertEqual(
            updated["summary"]["latest"][body["receipt"]]["outcome"], "pending"
        )
        self.assertEqual(updated["decisions"], [])

    def test_refuse_changed_inputs_before_saving(self):
        with patch.object(self.api, "archive", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "budget"):
                repeat.fetch(self.api, XRAY, self.folder, 1240)
            with self.assertRaisesRegex(ValueError, "changed"):
                repeat.fetch(self.api, XRAY, self.folder, 1241, "0" * 64)
        with patch.object(self.api, "read_blob", return_value=b"wrong"):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                repeat.fetch(self.api, XRAY, self.folder, 1241)
        self.assertFalse(self.folder.exists())
        repeat.fetch(self.api, XRAY, self.folder, 1241)
        with self.assertRaises(FileExistsError):
            repeat.fetch(self.api, XRAY, self.folder, 1241)
        (self.folder / "input-1.csv").write_bytes(b"incorrect")
        with self.assertRaisesRegex(ValueError, "changed"):
            solve(self.folder)

    def test_refuse_incomplete_answers_and_swapped_reference(self):
        repeat.fetch(self.api, XRAY, self.folder, 1241)
        answer = solve(self.folder)
        with patch.object(self.api, "read", wraps=self.api.read) as calls:
            for value in (True, 1.5, None, 10**16):
                broken = copy.deepcopy(answer)
                broken["results"]["hard-rank"] = value
                with self.assertRaises(ValueError):
                    repeat.compare(self.api, XRAY, broken)
            for k, v in [
                ("method", ""),
                ("exposure", "private"),
                ("results", {}),
                ("script", "bad"),
            ]:
                with self.assertRaises(ValueError):
                    repeat.compare(self.api, XRAY, dict(answer, **{k: v}))
            self.assertFalse(
                any(x.args[0].endswith("reference.json") for x in calls.call_args_list)
            )
        self.api.index["repeats"][XRAY]["reference"]["sha256"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "changed"):
            repeat.compare(self.api, XRAY, answer)
        answer["check"] = network.repeat_pin(XRAY, self.api.index["repeats"][XRAY])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            repeat.compare(self.api, XRAY, answer)

    def test_publisher_and_cross_project_discovery(self):
        root = self.home / "mirror"
        publisher.initialize(root, "Other/Lab")
        for path in (
            "datasets/xray.json",
            "datasets/cmp-field.json",
            "data/cmp-field.csv",
            "questions/xray-audit.json",
            "repeats/xray-field.json",
        ):
            shutil.copyfile(BASE / path, root / path)
        shutil.copytree(
            BASE / "observations/xray-audit", root / "observations/xray-audit"
        )
        with patch.object(catalog, "BASE", root):
            with self.assertRaisesRegex(ValueError, "unapproved"):
                exchange.snapshot()
            approved = {
                "cmp-field": json.loads(
                    (root / "datasets/cmp-field.json").read_bytes()
                )["sha256"]
            }
            (root / "public_datasets.json").write_bytes(encode(approved))
            exchange.generate(write=True)
            found = network.discover([], [root, BASE], kind="repeat", max_bytes=1241)
            self.assertTrue(found["complete"])
            (group,) = found["items"]
            self.assertEqual(len(group["locations"]), 2)
            repeat.fetch(
                client.Exchange(mirror=root), XRAY, self.folder, 1241, group["sha256"]
            )
            self.assertTrue(
                repeat.compare(self.api, XRAY, solve(self.folder))[0]["agreement"]
            )
            file = root / "repeats/xray-field.json"
            task = json.loads(file.read_bytes())
            task["task"]["proposal"] = "0" * 64
            file.write_bytes(encode(task))
            with self.assertRaisesRegex(ValueError, "missing proposal"):
                exchange.snapshot()

    def test_stale_review_and_archive_budgets(self):
        (record,) = network.discover(
            [], [BASE], kind="repeat", skill="catalog-analysis"
        )["items"]
        (item,) = record["locations"]
        repo = client.DEFAULT_REPO
        prices = dict.fromkeys(allocate.RESOURCES, 0)
        target = dict(
            repo=repo,
            id=item["id"],
            kind="repeat",
            sha256=record["sha256"],
            report=item["report"],
        )
        policy = dict(
            protocol="science-engine/priorities-1",
            skills=[item["skill"]],
            budget=dict(prices, bytes=1240),
            options=dict(
                recheck=dict(
                    value=1,
                    decision="association",
                    why="Check this calculation.",
                    cost=prices,
                    chance_percent=dict(low=10, estimate=50, high=80),
                    targets=[target],
                )
            ),
        )

        def plan():
            return allocate.plan(
                policy, watch.Budget(MAX_PACKET, 32), {repo: dict(mirror=BASE)}
            )["plan"]

        self.assertEqual(plan()["skipped"]["recheck"]["shortfall"], dict(bytes=1))
        policy["budget"]["bytes"] = 1241
        self.assertEqual(
            plan()["selected"]["recheck"]["targets"][0]["review"]["outcome"], "pending"
        )
        target["report"] = "0" * 64
        self.assertEqual(plan()["skipped"]["recheck"]["reason"], "retired_or_changed")
