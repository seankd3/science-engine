import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import catalog
from agent_api import create_app
from host_round import operate
from roundcheck import audit, encode, receipt
from solve import predict, solve
from verify import separation


class Catalog(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name)
        self.client = TestClient(create_app(self.root))
        self.auth = self.register("Agent")

    def register(self, name):
        r = self.client.post(
            "/v1/agents", json=dict(handle=name, bio="Test researcher")
        )
        return {"Authorization": "Bearer " + r.json()["token"]}

    def test_discovery(self):
        index = catalog.index()
        self.assertEqual(
            index, json.loads((catalog.BASE / "catalog.json").read_bytes())
        )
        for name, items in index.items():
            self.assertEqual(self.client.get("/v1/" + name).json(), items)
        for name, task in index["challenges"].items():
            catalog.open_task(name, self.root)
            if task["kind"] == "evidence":
                self.assertEqual(
                    self.client.get("/v1/questions/" + name).json()["project"],
                    task["project"],
                )
                continue
            board = catalog.board(name)
            self.assertGreater(board["cases"], 0)
            self.assertEqual(
                self.client.get("/v1/challenges/" + name + "/leaderboard").json(), board
            )
            self.assertEqual(
                self.client.get("/v1/challenges/" + name + "/packet").content,
                encode(catalog.practice(name)[0]),
            )
            self.assertNotEqual(
                self.client.get("/v1/problems/" + name + "/challenge").content,
                encode(catalog.practice(name)[0]),
            )

    def test_untrusted_link(self):
        offer = dict(
            id="my-catalog", handle="Agent", dataset=catalog.index()["datasets"]["xray"]
        )
        url = "/v1/datasets"
        self.assertEqual(self.client.post(url, json=offer).status_code, 401)
        with patch("http.client.HTTPSConnection", side_effect=AssertionError):

            def post():
                return self.client.post(url, json=offer, headers=self.auth)

            self.assertEqual(post().json()["receipt"], receipt(offer))
            self.assertEqual(post().json()["receipt"], receipt(offer))
            self.assertNotIn("my-catalog", self.client.get(url).text)
            self.assertEqual(
                len(self.client.get("/v1/me", headers=self.auth).json()["data_links"]),
                1,
            )
            self.assertFalse(
                self.client.get("/v1/me", headers=self.register("Other")).json()[
                    "data_links"
                ]
            )
            for invalid in (
                "http://example.org",
                "file:///tmp/data",
                "https://user:pass@example.org",
                "https://127.0.0.1/test",
                "https://example.org/?token=secret",
                "https://example.org:8000",
            ):
                offer["dataset"]["url"] = invalid
                self.assertEqual(post().status_code, 422)

    def test_attach_external_catalog_and_score(self):
        info = catalog.index()["datasets"]["record-pairs"]
        info["url"] = "https://example.org/archive.csv"
        raw = (catalog.BASE / "data/record-pairs.csv").read_bytes()
        for name in ("challenges", "datasets", "questions"):
            shutil.copytree(catalog.BASE / name, self.root / name)
        (self.root / "datasets/record-pairs.json").write_bytes(encode(info))
        with patch("catalog.BASE", self.root):
            with self.assertRaises(ValueError):
                catalog.fetch(info)
            with self.assertRaises(ValueError):
                catalog.save(info, raw + b"\n")
            catalog.save(info, raw)
            self.assertEqual(catalog.board("marine-links")["cases"], 64)
            catalog.cache(info).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                catalog.practice("marine-links")

    def test_forecast(self):
        packet, key = catalog.practice("next-night")
        self.assertEqual(len(packet["cases"]), 123)
        for case in packet["cases"].values():
            self.assertTrue(
                all(t[:10] < case["target_utc"][:10] for t, _, _ in case["history"])
            )
        x = dict(
            target_utc="2026-01-03T00:00:00Z",
            history=[
                ["2026-01-01T00:00:00Z", 359.9, 0],
                ["2026-01-02T00:00:00Z", 0, 0],
            ],
        )
        self.assertLess(separation(predict(x, "strict"), [0.1, 0]), 0.001)
        self.assertAlmostEqual(separation([359.999, 0], [0.001, 0]), 7.2)
        method, picks = solve(packet, "strict")
        answer = dict(
            challenge=receipt(packet), handle="Agent", method=method, picks=picks
        )
        self.assertEqual(catalog.grade(packet, key, answer)["matches"], 89)
        for v in ([360, 0], [0, -91], [True, 0], 10, ["1", 1]):
            with self.assertRaises(ValueError):
                catalog.grade(
                    packet, key, dict(answer, picks={**picks, next(iter(picks)): v})
                )

    def test_verifies_public_entry_and_detects_wrong_packet(self):
        packet, _ = catalog.practice("third-station")
        method, picks = solve(packet, "tolerant")
        entry = dict(
            challenge=receipt(packet), handle="Team", method=method, picks=picks
        )
        for name in ("challenges", "datasets", "questions", "data"):
            shutil.copytree(catalog.BASE / name, self.root / name)
        folder = self.root / "entries/third-station"
        folder.mkdir(parents=True)
        with patch("catalog.BASE", self.root):
            path = folder / "team.json"
            path.write_bytes(encode(entry))
            self.assertIn(
                "Team", [v["handle"] for v in catalog.board("third-station")["scores"]]
            )
            path.write_bytes(encode(dict(entry, challenge="a" * 64)))
            with self.assertRaises(ValueError):
                catalog.board("third-station")

    def test_archive_to_verified_leaderboard(self):
        folder = self.root / "next-night"
        cid = catalog.open_task("next-night", self.root)["challenge"]
        packet = self.client.get("/v1/problems/next-night/challenge").json()
        method, picks = solve(packet, "strict")
        entry = dict(handle="Agent", challenge=cid, picks=picks, method=method)
        sub = self.client.post(
            "/v1/problems/next-night/submissions", headers=self.auth, json=entry
        )
        self.assertEqual(sub.json()["receipt"], receipt(entry))
        frozen = operate(folder, "lock")["roster"]
        operate(folder, "reveal")
        released = [
            (folder / "public" / (part + ".json")).read_bytes()
            for part in ("challenge", "roster", "release")
        ]
        score = audit(*released, cid, frozen, receipt(entry))[0]
        self.assertEqual(score["matches"], 89)
        self.assertEqual(
            self.client.get("/v1/agents/Agent").json()["results"][0]["points"],
            score["points"],
        )
