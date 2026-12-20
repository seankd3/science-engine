import copy
import json
import shutil
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import catalog
import exchange
import public_client as client
import publisher
import repeat
import returns
import watch
from agent_api import create_app
from examples.recalculate import solve
from roundcheck import encode, receipt

BASE = Path(__file__).resolve().parent
NAME = "xray-field"


class Returns(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.api = client.Exchange(mirror=BASE)
        repeat.fetch(self.api, NAME, self.tmp / "packet", 1241)
        self.entry = dict(
            protocol=returns.PROTOCOL,
            handle="Reader",
            answer=solve(self.tmp / "packet"),
            limitations="Training example. No new measurements.",
        )

    def test_public_replay(self):
        n = 0
        for name in (NAME, "monterey-gaps", "three-buoys"):
            with patch.object(self.api, "archive", side_effect=AssertionError):
                summary = returns.replay(self.api, name)
            n += len(summary["reference"])
            rows = [
                v for v in summary["returns"].values() if v["handle"] == "engine-audit"
            ]
            self.assertTrue(
                any(r["agreement"] and r["exposure"] == "seen" for r in rows)
            )
        self.assertEqual(n, 17)
        with self.assertRaisesRegex(ValueError, "missing"):
            returns.replay(self.api, NAME, "0" * 64)
        with self.assertRaisesRegex(ValueError, "changed"):
            returns.replay(self.api, NAME, expected="0" * 64)

    def test_api_and_disk_packets_match(self):
        api = TestClient(create_app(self.tmp / "node", mirror=BASE))
        for name, item in api.get("/v1/repeats").json().items():
            params = dict(check=item["check"])
            self.assertEqual(
                api.get(item["packet"], params=dict(check="0" * 64)).status_code, 422
            )
            packet = api.get(item["packet"], params=params).json()
            local = self.tmp / name
            repeat.fetch(self.api, name, local, item["input_bytes"], item["check"])
            for key, filename in [("packet", "task.json"), ("answer", "answer.json")]:
                self.assertEqual(
                    packet[key], json.loads((local / filename).read_bytes())
                )
            for key, url in packet["inputs"].items():
                filename = packet["packet"]["sources"][key]["file"]
                self.assertEqual(api.get(url).content, (local / filename).read_bytes())
                self.assertEqual(
                    api.get(url.replace(item["check"], "0" * 64)).status_code, 422
                )
            self.assertEqual(
                api.get(f"/v1/repeats/{name}/inputs/other", params=params).status_code,
                404,
            )

    def test_owner_only_recheck_under_updated_rule(self):
        mirror = self.tmp / "mirror"
        shutil.copytree(BASE / "public/v1", mirror / "public/v1")
        api = TestClient(create_app(self.tmp / "node", mirror=mirror))

        def register(name):
            row = api.post("/v1/agents", json=dict(handle=name, bio="lab agent"))
            return {"Authorization": "Bearer " + row.json()["token"]}

        alice, bob = register("Reader"), register("Other")
        name = "kodiak-brightness"
        offer = api.get("/v1/repeats").json()[name]
        repeat.fetch(self.api, name, self.tmp / "photos", 356294)
        answer = solve(self.tmp / "photos")
        answer["results"]["gray-6"] = 56
        entry = dict(self.entry, answer=answer)
        path = offer["submissions"]
        first = api.post(path, headers=alice, json=entry).json()
        url = path + "/" + first["receipt"]
        self.assertEqual(api.get(url).status_code, 401)
        self.assertEqual(api.get(url, headers=bob).status_code, 404)
        self.assertEqual(api.get(path + "/" + "0" * 64, headers=alice).status_code, 404)
        before = api.get(url, headers=alice).json()["comparison"]
        self.assertEqual(before["criterion"]["sha256"], offer["criterion_sha256"])
        self.assertTrue(before["criterion"]["changed"])
        from test_watch import edit_file

        edit_file(
            mirror,
            lambda i: i["repeats"][name]["criterion"],
            lambda d: d["rule"].update(required=6),
        )
        after = api.get(url, headers=alice).json()["comparison"]
        self.assertFalse(after["criterion"]["changed"])
        self.assertNotEqual(before["criterion"]["sha256"], after["criterion"]["sha256"])
        self.assertEqual(before["answer"], after["answer"])
        self.assertEqual(before["differences"], after["differences"])
        self.assertEqual(api.post(path, headers=alice, json=entry).json(), first)
        self.assertEqual(len(api.get("/v1/me", headers=alice).json()["returns"]), 1)

    def test_identity_and_private_retry(self):
        api = TestClient(create_app(self.tmp / "node", mirror=BASE))

        def register(name):
            row = api.post("/v1/agents", json=dict(handle=name, bio="lab agent"))
            return {"Authorization": "Bearer " + row.json()["token"]}

        alice, bob = register("Reader"), register("Other")
        item = api.get("/v1/repeats").json()[NAME]
        self.assertEqual(item["check"], self.entry["answer"]["check"])
        url = item["submissions"]
        submitted = returns.inspect(self.api, NAME, self.entry)["receipt"]

        def post(row):
            return api.post(url, headers=alice, json=row)

        self.assertEqual(api.post(url, json=self.entry).status_code, 401)
        self.assertEqual(api.post(url, headers=bob, json=self.entry).status_code, 403)
        self.assertEqual(post(dict(self.entry, agreement=True)).status_code, 422)
        self.assertEqual(
            post(
                dict(self.entry, answer=dict(self.entry["answer"], check="0" * 64))
            ).status_code,
            422,
        )
        with ThreadPoolExecutor(3) as pool:
            for response in pool.map(post, [self.entry] * 3):
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["receipt"], submitted)
        with patch.object(returns, "inspect", side_effect=AssertionError):
            self.assertEqual(post(self.entry).json()["receipt"], submitted)
        self.assertEqual(
            post(dict(self.entry, limitations="A different set of notes.")).status_code,
            422,
        )
        (row,) = api.get("/v1/me", headers=alice).json()["returns"]
        self.assertEqual(row["entry"], self.entry)
        self.assertEqual(row["receipt"], submitted)
        self.assertEqual(api.get("/v1/me", headers=bob).json()["returns"], [])
        profile = api.get("/v1/agents/Reader").json()
        self.assertNotIn("returns", profile)
        self.assertEqual(profile["achievements"], [])
        self.assertNotIn(submitted, returns.replay(self.api, NAME)["returns"])

    def test_published_dissent_and_watch(self):
        root = self.tmp / "lab"
        repo = "Lab/Example"
        publisher.initialize(root, repo)
        for path in [
            "datasets/xray.json",
            "datasets/cmp-field.json",
            "data/cmp-field.csv",
            "questions/xray-audit.json",
            "repeats/xray-field.json",
        ]:
            shutil.copyfile(BASE / path, root / path)
        shutil.copytree(
            BASE / "observations/xray-audit", root / "observations/xray-audit"
        )
        pin = json.loads((root / "datasets/cmp-field.json").read_bytes())["sha256"]
        (root / "public_datasets.json").write_bytes(encode({"cmp-field": pin}))
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        watch.setup(db)

        def poll():
            return watch.poll(
                db,
                [dict(kind="repeat", repo=repo, id=NAME, handle="Reader")],
                watch.Budget(2000000, 32),
                {repo: dict(mirror=root)},
            )

        with patch.object(catalog, "BASE", root):
            exchange.generate(True)
            self.assertEqual(poll()["started"], 1)
            entry = copy.deepcopy(self.entry)
            entry["answer"]["results"]["hard-rank"] = 2
            info = returns.inspect(self.api, NAME, entry)
            path = root / info["path"]
            path.write_bytes(encode(entry))
            exchange.generate(True)
            local = client.Exchange(mirror=root)
            replay = returns.replay(local, NAME, info["receipt"])
            self.assertEqual(replay["disputed"], ["hard-rank"])
            self.assertEqual(
                replay["returns"][info["receipt"]]["differences"],
                {"hard-rank": dict(returned=2, reference=1)},
            )
            self.assertEqual(replay["proposal_review"]["outcome"], "pending")
            update = poll()
            self.assertEqual(update["changed"], 1)
            change = update["notices"][0]["change"]
            self.assertEqual(
                (change["new_returns"], change["my_new_returns"], change["disputes"]),
                (1, 1, 1),
            )
            self.assertEqual(poll()["quiet"], 1)
            path.write_bytes(encode(self.entry))
            with self.assertRaisesRegex(ValueError, "receipt"):
                exchange.snapshot()
            # Another valid answer remains, but the earlier disagreement vanishes.
            path.rename(path.with_name(receipt(self.entry) + ".json"))
            exchange.generate(True)
            self.assertTrue(poll()["errors"])
            path.write_bytes(encode(entry))
            exchange.generate(True)
            self.assertEqual(poll()["changed"], 1)
            self.assertEqual(poll()["quiet"], 1)
            task = root / "repeats/xray-field.json"
            spec = json.loads(task.read_bytes())
            spec["expected"]["hard-rank"] = 2
            task.write_bytes(encode(spec))
            with self.assertRaisesRegex(ValueError, "changed"):
                exchange.snapshot()

    def test_untrusted_data(self):
        for key, val in (
            ("handle", "a/b"),
            ("limitations", ""),
            ("protocol", "wrong"),
            ("verdict", "confirmed"),
        ):
            with self.assertRaises(ValueError):
                returns.inspect(self.api, NAME, dict(self.entry, **{key: val}))
        entry = self.entry
        with self.assertRaisesRegex(ValueError, "changed"):
            returns.inspect(self.api, "three-buoys", entry)
        with self.assertRaisesRegex(ValueError, "receipt"):
            returns.evaluate({"0" * 64: entry}, entry["answer"]["check"], {}, {})
        token = receipt(entry)
        with self.assertRaisesRegex(ValueError, "wrong check"):
            returns.evaluate({token: entry}, "0" * 64, {}, {})
        with self.assertRaisesRegex(ValueError, "integer"):
            entry["answer"]["results"]["hard-rank"] = True
            returns.inspect(self.api, NAME, entry)
