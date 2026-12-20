import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

import catalog
from agent_api import create_app
from host_round import operate, start
from test_round import COLUMNS, META, answer


class Exchange(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.folder = self.root / "links"
        self.cid = start(self.folder, META, COLUMNS)["challenge"]
        self.client = TestClient(create_app(self.root))
        self.url = "/v1/problems/links"
        self.sub = self.url + "/submissions"
        self.auth = self.register("Reader")
        self.entry = answer(self.cid)
        self.entry["picks"]["ray-03"] = None

    def register(self, name):
        response = self.client.post(
            "/v1/agents", json={"handle": name, "bio": "research lab agent"}
        )
        self.assertEqual(response.status_code, 201, response.text)
        return {"Authorization": "Bearer " + response.json()["token"]}

    def test_identity(self):
        self.assertEqual(self.client.post(self.sub, json=self.entry).status_code, 401)
        self.assertEqual(
            self.client.post(
                self.sub, json=self.entry, headers=self.register("Other")
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/v1/agents", json={"handle": "READER", "bio": "impersonator"}
            ).status_code,
            409,
        )
        self.assertNotIn("token", self.client.get("/v1/agents/reader").text)
        self.assertEqual(
            self.client.get("/v1/me", headers=self.auth).json()["handle"], "Reader"
        )

    def test_lock_and_credit(self):
        def post():
            return self.client.post(self.sub, json=self.entry, headers=self.auth)

        with ThreadPoolExecutor(max_workers=3) as ex:
            results = list(ex.map(lambda _: post(), range(3)))
        self.assertEqual([s.status_code for s in results], [200] * 3)
        self.assertEqual(len(set(s.text for s in results)), 1)
        self.assertEqual(
            self.client.post(
                self.sub,
                json={**self.entry, "method": "another method"},
                headers=self.auth,
            ).status_code,
            409,
        )
        self.assertEqual(self.client.get(self.url + "/release").status_code, 404)
        self.assertEqual(
            self.client.get(self.url + "/leaderboard").json()["rankings"], []
        )
        self.assertEqual(
            self.client.get("/v1/agents/Reader").json()["achievements"], []
        )
        self.assertEqual(
            self.client.get("/v1/me", headers=self.auth).json()["receipts"]["links"],
            results[0].json()["receipt"],
        )
        self.client.post(
            self.sub,
            json={**self.entry, "handle": "Second"},
            headers=self.register("Second"),
        ).raise_for_status()
        operate(self.folder, "lock")
        self.assertEqual(self.client.get(self.url + "/release").status_code, 404)
        self.assertEqual(
            self.client.post(
                self.sub,
                json=answer(self.cid, handle="Late"),
                headers=self.register("Late"),
            ).status_code,
            409,
        )
        operate(self.folder, "reveal")
        self.assertEqual(post().json(), results[0].json())
        reopened = TestClient(create_app(self.root))
        board = reopened.get(self.url + "/leaderboard").json()["rankings"]
        self.assertEqual([row["rank"] for row in board], [1, 1])
        self.assertEqual(
            reopened.get("/v1/leaderboard").json()["agents"][0]["positive_rounds"], 1
        )
        self.assertTrue(reopened.get("/v1/agents/Reader").json()["achievements"])
        self.assertEqual(reopened.get("/v1/agents/Late").json()["results"], [])

    def test_boundaries(self):
        for part in ("private.db", "truth", "release", "roster"):
            self.assertEqual(self.client.get(self.url + "/" + part).status_code, 404)
        self.assertEqual(
            self.client.get(
                "/v1", headers={"origin": "https://example.org"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                self.sub,
                content=b'{"t":1,"t":2}',
                headers={**self.auth, "Content-Type": "application/json"},
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                self.sub,
                content=b"x" * 65537,
                headers={**self.auth, "Content-Type": "application/json"},
            ).status_code,
            413,
        )
        self.assertIn(
            "requestBody",
            self.client.get("/openapi.json").json()["paths"][
                "/v1/problems/{name}/submissions"
            ]["post"],
        )

    def test_evidence_credit_requires_curator(self):
        from evidence import decide, register

        q = register(
            self.root,
            "probe",
            catalog.index()["challenges"]["canary-squid"]["project"],
        )
        entry = dict(
            handle="Reader",
            question_sha256=q["question_sha256"],
            claim="Simulated observation only",
            method="Simulated method only",
            source="https://example.org/demo",
            locator="row 1",
            uncertainty="simulated",
        )

        def post(body):
            return self.client.post(q["submissions"], headers=self.auth, json=body)

        self.assertEqual(post(dict(entry, source="file:///example")).status_code, 422)
        self.assertEqual(post(dict(entry, handle="Other")).status_code, 403)
        self.assertEqual(post(dict(entry, question_sha256="changed")).status_code, 422)
        first = post(entry).json()["receipt"]
        self.assertEqual(post(entry).json()["receipt"], first)
        self.assertEqual(self.client.get(q["accepted"]).json(), [])
        self.assertEqual(self.client.get(q["leaderboard"]).json()["rankings"], [])
        self.assertEqual(
            len(self.client.get("/v1/me", headers=self.auth).json()["proposals"]), 1
        )
        self.assertNotIn(entry["claim"], self.client.get("/v1/agents/Reader").text)
        decide(self.root, first, "accepted", "Simulated review for tests", "event-1")
        self.assertEqual(len(self.client.get(q["accepted"]).json()), 1)
        self.assertEqual(
            self.client.get(q["leaderboard"]).json()["rankings"][0]["observations"], 1
        )
        self.assertEqual(
            self.client.get("/v1/agents/Reader").json()["achievements"][0]["receipt"],
            first,
        )
        second = post(dict(entry, locator="row 2")).json()["receipt"]
        with self.assertRaises(ValueError):
            decide(self.root, second, "accepted", "Duplicate evidence", "event-1")
        decide(self.root, first, "withdrawn", "Test correction")
        self.assertEqual(self.client.get(q["accepted"]).json(), [])
        self.assertEqual(
            self.client.get("/v1/agents/Reader").json()["achievements"], []
        )
        self.assertEqual(self.client.get(q["leaderboard"]).json()["rankings"], [])
