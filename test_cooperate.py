import copy
import json
import random
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import cooperate
import offsets
import worker
from agent_api import create_app
from host_round import operate, start
from roundcheck import encode, receipt
from test_round import META, signals


class Grids(unittest.TestCase):
    def test_against_literal_window_scan(self):
        # One A peak and station peaks across both edges, including wraparound.
        a, b, c = [[1] * 360 for _ in range(3)]
        a[7] = a[10] = a[352] = b[359] = c[0] = 9
        data = bytearray(16200)
        for x in range(360):
            for y in range(360):
                if all(
                    max(trace[(10 + d - shift) % 360] for d in range(-2, 3)) >= 9
                    for trace, shift in ((b, x), (c, y))
                ):
                    data[45 * x + y // 8] |= 1 << (y % 8)
        want = dict(
            grid_sha256=offsets.sha(data), aligned=0, fixed_b=0, fixed_c=0, total=25
        )
        for fn in (offsets.check_grid, worker.solve):
            self.assertEqual(fn([a, b, c], 9), want)
            self.assertEqual(fn([a, b, c], 10)["total"], 0)
            b[8] = c[12] = 9
            self.assertEqual(fn([a, b, c], 9)["aligned"], 1)
            b[8] = c[12] = 1

    def test_two_algorithms_include_overlapping_peaks(self):
        rng = random.Random(4)
        series = [[rng.randrange(30) for _ in range(360)] for _ in range(3)]
        for t in (29, 28):
            self.assertEqual(worker.solve(series, t), offsets.check_grid(series, t))


class Cooperative(unittest.TestCase):
    path = "/v1/studies/demo"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.api = TestClient(create_app(self.root))
        folder = self.root / "source"
        cid = start(folder, dict(META, mission="seismic"), signals())["challenge"]
        with self.assertRaises(ValueError):
            cooperate.start(self.root, "demo", "source")
        operate(
            folder,
            "accept",
            dict(
                challenge=cid,
                handle="Prior",
                method="Recorded early peak",
                picks={"sample": 44},
            ),
        )
        operate(folder, "lock")
        operate(folder, "reveal")
        self.study = cooperate.start(self.root, "demo", "source")
        with self.assertRaisesRegex(ValueError, "already registered"):
            cooperate.start(self.root, "copied", "source")
        self.spec = self.study["manifest"]
        self.pin = self.study["study"]
        self.keys = {}
        for i in range(6):
            name = "agent" + str(i)
            r = self.api.post("/v1/agents", json=dict(handle=name, bio="Example"))
            self.keys[name] = r.json()["token"]

    def post(self, path, name, json):
        return self.api.post(
            self.path + path,
            json=json,
            headers={"Authorization": "Bearer " + self.keys[name]},
        )

    def claim(self, name):
        r = self.post("/claims", name, dict(study=self.pin))
        r.raise_for_status()
        return r.json()

    def payload(self, job, name):
        return dict(lease=job["lease"], entry=worker.answer(self.spec, job, name))

    def test_claims_and_expiration(self):
        with patch("cooperate.time.time", return_value=600):
            with ThreadPoolExecutor(max_workers=6) as pool:
                jobs = list(pool.map(self.claim, self.keys))
            taken = [
                (h, j) for h, j in zip(self.keys, jobs) if j["stage"] == "assigned"
            ]
            self.assertEqual(len(taken), 5)
            self.assertEqual(len({j["job"]["task"] for _, j in taken}), 5)
            owner, old = taken[0]
            self.assertEqual(self.claim(owner), old)
            self.assertEqual(self.api.get(self.path + "/report").status_code, 409)
        with patch("cooperate.time.time", return_value=900):
            self.assertEqual(
                self.post("/results", owner, self.payload(old, owner)).status_code, 409
            )
            new = [self.claim(h) for h in self.keys if h != owner]
            self.assertIn(old["job"], [j["job"] for j in new])
            self.assertNotIn(old["lease"], [j["lease"] for j in new])
            self.assertEqual(
                self.post("/results", owner, self.payload(old, owner)).status_code, 409
            )
            self.assertEqual(self.api.get(self.path).json()["checked"], 0)

    def test_identity_replay_and_credit(self):
        self.assertEqual(self.api.post(self.path + "/claims", json={}).status_code, 401)
        self.assertEqual(
            self.post("/claims", "agent0", dict(study="bad")).status_code, 422
        )
        job = self.claim("agent0")
        payload = self.payload(job, "agent0")
        self.assertEqual(
            self.post("/results", "agent1", self.payload(job, "agent1")).status_code,
            409,
        )
        self.assertEqual(self.post("/results", "agent1", payload).status_code, 422)
        for change in (
            {"total": False},
            {"aligned": 2},
            {"fixed_b": 0.5},
            {"grid_sha256": "0" * 64},
        ):
            invalid = copy.deepcopy(payload)
            invalid["entry"]["result"].update(change)
            self.assertEqual(self.post("/results", "agent0", invalid).status_code, 422)
        self.assertEqual(
            self.api.get(self.path + "/leaderboard").json()["rankings"], []
        )
        with ThreadPoolExecutor(max_workers=4) as pool:
            sent = list(
                pool.map(lambda _: self.post("/results", "agent0", payload), range(4))
            )
        self.assertTrue(
            all(r.status_code == 200 and r.json() == sent[0].json() for r in sent)
        )
        payload["entry"]["cpu_us"] += 1
        self.assertEqual(self.post("/results", "agent0", payload).status_code, 409)
        self.api = TestClient(create_app(self.root))
        self.assertEqual(
            self.api.get(self.path + "/leaderboard").json()["rankings"][0]["checked"], 1
        )
        self.assertEqual(
            self.api.get("/v1/agents/agent0").json()["achievements"][0]["checked"], 1
        )
        self.assertEqual(self.api.get("/v1/leaderboard").json()["agents"], [])

    def test_worker_and_independent_replay(self):
        def call(path, body=None, token=None):
            res = self.api.request(
                "GET" if body is None else "POST",
                "/v1" + path,
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + str(token),
                },
            )
            res.raise_for_status()
            return res.content

        home = self.root / "credentials"
        home.mkdir()
        (home / "agent0.key").write_text(self.keys["agent0"])
        dest = self.root / "download"
        with (
            patch("worker.HOME", home),
            patch("worker.call", call),
            patch("builtins.print"),
        ):
            with self.assertRaises(ValueError):
                worker.work("demo", "a" * 64, "agent0", 3)
            worker.work("demo", self.pin, "agent0", 2)
            self.assertEqual(self.api.get(self.path).json()["checked"], 2)
            worker.work("demo", self.pin, "agent0", 6)
            self.assertEqual(worker.download("demo", self.pin, dest)["checked"], 5)
        self.assertEqual(self.claim("agent1")["stage"], "complete")
        receipts = [
            json.loads(p.read_bytes())["receipt"] for p in home.rglob("*.receipt")
        ]
        self.assertEqual(len(receipts), 5)
        summary = offsets.replay(dest, self.pin, receipts)
        self.assertEqual(summary, self.api.get(self.path + "/summary").json())
        self.assertEqual(
            summary["thresholds"][1],
            dict(
                windows=1,
                threshold=9,
                aligned=1,
                windows_with_any_possible_hit=1,
                shifted_hits=24,
                shifted_window_pairs=129599,
                c_only_hits=4,
                c_only_window_pairs=359,
            ),
        )
        with self.assertRaises(ValueError):
            offsets.replay(dest, self.pin, ["a" * 64])
        path = dest / "report.json"
        report = json.loads(path.read_bytes())
        row = report["results"]["sample.9"]
        saved_pin = receipt(report)
        offsets.replay(dest, self.pin, report_pin=saved_pin)
        row["entry"]["handle"] = "Other"
        row["receipt"] = receipt(row["entry"])
        path.write_bytes(encode(report))
        with self.assertRaisesRegex(ValueError, "completed report changed"):
            offsets.replay(dest, self.pin, report_pin=saved_pin)
        row["entry"]["result"]["total"] += 1
        row["receipt"] = receipt(row["entry"])
        path.write_bytes(encode(report))
        with self.assertRaisesRegex(ValueError, "do not replay"):
            offsets.replay(dest, self.pin)
        del report["results"]["sample.9"]
        path.write_bytes(encode(report))
        with self.assertRaises(ValueError):
            offsets.replay(dest, self.pin)
