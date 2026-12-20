"""An agent can plan open research without seeing a reference or false zero cost."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import allocate
import catalog
import desk
import exchange
import handoff
import impact
import network
import public_client as client
import publisher
import watch
from audits.kodiak import paired
from examples import locate
from roundcheck import encode
from test_session_plan import BUDGET, offer

ROOT = Path(__file__).resolve().parent
CAMERA = "kodiak-time"
SKILL = "video-alignment"


class Inputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.api = client.Exchange(mirror=ROOT)

    def session(self):
        d = desk.Desk(
            [dict(repo=client.DEFAULT_REPO, mirror=ROOT)],
            self.folder,
            "ExampleAgent",
            watch.Budget(1400000, 32),
            1,
        )
        self.addCleanup(d.db.close)
        return d

    def test_one_file_single_script_and_two_workers(self):
        # Only the standalone client travels to an otherwise empty directory.
        script = self.folder / "fetch.py"
        shutil.copyfile(ROOT / "public_client.py", script)

        def cli(*args):
            return json.loads(
                subprocess.check_output(
                    [
                        sys.executable,
                        "-IS",
                        script,
                        "--mirror",
                        ROOT,
                        "inputs",
                        CAMERA,
                        *args,
                    ],
                    cwd=self.folder,
                )
            )

        plan = cli()
        self.assertEqual(plan, self.api.inputs(CAMERA))
        self.assertEqual(set(plan["sources"]), {"cphd-a", "cphd-b"})
        for key, spec in plan["sources"].items():
            one = cli(
                "--out",
                key,
                "--expect",
                plan["packet_sha256"],
                "--only",
                key,
                "--max-bytes",
                str(spec["source"]["bytes"]),
            )
            dest = self.folder / key
            self.assertEqual(one["staged"], [key])
            self.assertEqual(one["staged_bytes"], spec["source"]["bytes"])
            self.assertEqual(
                {p.name for p in dest.iterdir()}, {"task.json", spec["file"]}
            )
            self.assertEqual((dest / "task.json").read_bytes(), encode(plan))
            self.assertEqual(
                (dest / spec["file"]).read_bytes(),
                (ROOT / f"data/{key}.csv").read_bytes(),
            )

    def test_api_and_discovery_match_cli(self):
        from fastapi.testclient import TestClient

        from agent_api import create_app

        api = TestClient(create_app(self.folder, mirror=ROOT))
        info = api.get("/v1/inputs").json()[CAMERA]
        pin = info["packet_sha256"]
        response = api.get(info["packet"], params=dict(packet=pin)).json()
        self.assertEqual(response["task"], self.api.inputs(CAMERA))
        (entry,) = network.discover([], [ROOT], kind="next", skill=SKILL)["items"]
        location = entry["locations"][0]
        self.assertEqual(entry["sha256"], info["test"])
        self.assertEqual(location["packet_sha256"], pin)
        self.assertEqual(location["archive_bytes"], info["archive_bytes"])
        self.assertFalse(
            network.discover(
                [],
                [ROOT],
                kind="next",
                skill=SKILL,
                max_bytes=info["archive_bytes"] - 1,
            )["items"]
        )
        for key, url in response["inputs"].items():
            self.assertEqual(
                api.get(url).content, (ROOT / f"data/{key}.csv").read_bytes()
            )
            self.assertEqual(api.get(url.replace(pin, "0" * 64)).status_code, 422)
            self.assertEqual(api.get(url.replace(key, "kodiak-gray")).status_code, 404)

    def test_no_reads_outside_scope(self):
        api = self.api
        dest = self.folder / "input"
        with (
            patch.object(api, "read", wraps=api.read) as calls,
            patch.object(api, "archive", side_effect=AssertionError),
        ):
            plan = api.inputs(CAMERA)
            with self.assertRaisesRegex(ValueError, "budget"):
                api.inputs(CAMERA, dest, plan["archive_bytes"] - 1)
            with self.assertRaisesRegex(ValueError, "selection"):
                api.inputs(CAMERA, dest, 900000, "0" * 64)
            with self.assertRaisesRegex(ValueError, "listed"):
                api.inputs(CAMERA, dest, 900000, only="other")
            offer = api.index["questions"][CAMERA]["inputs"]
            offer["test"] = "1" * 64
            with self.assertRaisesRegex(ValueError, "test changed"):
                api.inputs(CAMERA, dest, 900000)
            self.assertEqual(
                {c.args[0] for c in calls.call_args_list}, {"datasets.json"}
            )
        self.assertFalse(dest.exists())

    def test_broken_second_source_never_leaves_a_partial_set(self):
        api = self.api
        path = self.folder / "inputs"
        real = api.read

        def changed(name, limit):
            return b"unexpected" if name.endswith("cphd-b.csv") else real(name, limit)

        with (
            patch.object(api, "read", side_effect=changed),
            self.assertRaisesRegex(ValueError, "snapshot"),
        ):
            api.inputs(CAMERA, path, 900000)
        self.assertFalse(path.exists())

    def test_publication_expires_on_test_and_permission_changes(self):
        # Apply the same offer in a separate project, with no copied project code.
        root = self.folder / "publisher"
        publisher.initialize(root, "Example/NewLab")
        for file in [
            "next/kodiak-time.json",
            "inputs/kodiak-time.json",
            "questions/kodiak-time.json",
            "datasets/kodiak-images.json",
            "datasets/cphd-a.json",
            "datasets/cphd-b.json",
            "data/cphd-a.csv",
            "data/cphd-b.csv",
        ]:
            shutil.copyfile(ROOT / file, root / file)
        shutil.copytree(ROOT / "observations" / CAMERA, root / "observations" / CAMERA)
        pins = json.loads((ROOT / "public_datasets.json").read_bytes())
        path = root / "public_datasets.json"
        path.write_bytes(encode({k: pins[k] for k in ["cphd-a", "cphd-b"]}))

        def question():
            with patch.object(catalog, "BASE", root):
                return json.loads(exchange.snapshot()["index.json"])["questions"][
                    CAMERA
                ]

        self.assertIn("inputs", question())
        file = root / "next/kodiak-time.json"
        task = json.loads(file.read_bytes())
        file.write_bytes(encode(dict(task, title="Another test")))
        self.assertNotIn("inputs", question())
        file.write_bytes(encode(task))
        source = root / "datasets/cphd-b.json"
        original = source.read_bytes()
        source.write_bytes(
            encode(dict(json.loads(original), rights="Different attribution terms."))
        )
        self.assertNotIn("inputs", question())
        source.write_bytes(original)
        path.write_bytes(encode({"cphd-a": pins["cphd-a"]}))
        self.assertNotIn("inputs", question())
        self.assertTrue(question()["next"])

    def test_trace_cost_and_sources(self):
        desk = self.session()
        reader = watch.Reader(desk.db, client.DEFAULT_REPO, desk.budget, mirror=ROOT)
        with patch.object(reader, "archive", side_effect=AssertionError):
            task = impact.trace(reader, "cphd-a")["open_tests"][CAMERA]
            self.assertEqual(task["inputs"], ["cphd-a"])
            self.assertEqual(task["packet_sha256"], locate.PACKET)
            kind, pin, item = next(
                (k, p, i)
                for k, p, i in network.inventory(reader)
                if k == "next" and i["id"] == CAMERA
            )
            target, size = allocate.resolve(reader, (kind, CAMERA, pin), item)
            self.assertEqual(size, 698656)
            self.assertEqual(target["packet_sha256"], task["packet_sha256"])

    def test_replay_before_labels(self):
        audit = ROOT / "audits/kodiak/paired"
        answers = []
        for key in locate.WINDOWS:
            folder = self.folder / key
            self.api.inputs(CAMERA, folder, 349328, only=key)
            answer = locate.predict(folder, key, "seen")
            self.assertEqual(
                answer, json.loads((audit / (key[-1] + ".json")).read_bytes())
            )
            answers.append(answer)
            with self.assertRaisesRegex(ValueError, "incomplete"):
                locate.predict(
                    folder, next(w for w in locate.WINDOWS if w != key), "seen"
                )
        self.assertEqual(
            paired.score(answers[::-1]), json.loads((audit / "score.json").read_bytes())
        )
        with patch.object(paired, "selected", side_effect=AssertionError):
            for bad in (
                answers[:1],
                answers[:1] * 2,
                [answers[0], dict(answers[1], sorted={})],
            ):
                with self.assertRaises(ValueError):
                    paired.score(bad)

    def test_one_job_budget_handoff_and_tampering(self):
        d = self.session()
        (choice,) = d.find("next", SKILL)["items"]
        brief = d.describe(choice["choice"])
        ticket = brief["ticket"]
        packet = self.api.inputs(CAMERA)
        self.assertEqual(brief["packet_sha256"], packet["packet_sha256"])
        self.assertEqual(brief["archive_bytes"], packet["archive_bytes"])
        self.assertEqual(set(brief["sources"]), set(packet["sources"]))
        offer_pair = dict(case=offer("locate", ticket))
        with patch.object(watch.Reader, "read", side_effect=AssertionError):
            plan = d.plan(BUDGET, [SKILL], offer_pair)["plan"]
            amount = plan["planned"]["response_bytes"]
            self.assertEqual(amount, packet["archive_bytes"])
            self.assertEqual(plan["planned"]["reads"], 2)
            d.budget.left = amount
            self.assertFalse(d.plan(BUDGET, [SKILL], offer_pair)["plan"]["selected"])
            with self.assertRaisesRegex(ValueError, "budget"):
                d.start(ticket)
        d.budget.left = amount + 1
        d.budget.remaining = 2
        start = d.start(ticket)
        self.assertEqual((d.jobs, d.budget.left, d.budget.remaining), (0, 1, 0))
        inputs = Path(start["inputs"])
        self.assertEqual(
            {f.name for f in inputs.iterdir()},
            {"task.json", "input-1.csv", "input-2.csv"},
        )
        self.assertEqual((inputs / "task.json").read_bytes(), encode(packet))
        self.assertTrue((Path(start["worker"]) / "question.json").is_file())
        self.assertTrue(d.start(ticket)["reused"])
        surprise = inputs / "labels.json"
        surprise.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "changed input packet"):
            d.start(ticket)
        surprise.unlink()
        answer = paired.draft(
            paired.score([locate.predict(inputs, k, "seen") for k in locate.WINDOWS])
        )
        raw = (inputs / "input-2.csv").read_bytes()
        (inputs / "input-2.csv").write_bytes(raw[:-1])
        with self.assertRaisesRegex(ValueError, "changed test input"):
            d.finish(ticket, answer)
        (inputs / "input-2.csv").write_bytes(raw)
        result = d.finish(ticket, answer)
        preview = d.prepare_contribution(ticket, result["receipt"])
        submission = json.loads(Path(preview["file"]).read_bytes())
        self.assertEqual(
            handoff.check(self.api, submission)["receipt"], result["receipt"]
        )
        self.assertNotIn("gray_hex", json.dumps(submission))
        self.assertEqual(d.find("next", SKILL)["items"][0]["local"], "returned")
