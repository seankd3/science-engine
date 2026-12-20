import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import catalog
import exchange
import network
import public_client as client
import research

ENGINE = Path(__file__).resolve().parent


class Network(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)

    def run_cli(self, program, *args, status=0):
        p = subprocess.run(
            [sys.executable, "-ESB", ENGINE / program, *args],
            cwd=self.home,
            capture_output=True,
            text=True,
        )
        self.assertEqual(p.returncode, status, p.stderr)
        if p.stdout:
            return json.loads(p.stdout)

    def lab(self, name, *records):
        root = self.home / name
        self.run_cli("exchange.py", "init", root, name + "/sky")
        for path in records:
            shutil.copyfile(ENGINE / path, root / path)
        (root / "research.py").write_text("raise RuntimeError('do not run me')")
        self.run_cli("exchange.py", "--root", root, "build")
        self.run_cli("exchange.py", "--root", root, "check")
        return root

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_shared_question_distinct_reviews_and_retirement(self, _):
        records = [
            "datasets/xray.json",
            "questions/xray-audit.json",
        ]
        a, b = [self.lab(name, *records) for name in ("North", "South")]
        # Keep this fixture independent of changing public evidence and editorial tests.
        for root in (a, b):
            basis = client.Exchange(mirror=root).index["questions"]["xray-audit"][
                "report"
            ]["sha256"]
            test = dict(
                basis=basis,
                skill="catalog-analysis",
                title="Can we locate the record?",
                test="Look up row seven.",
                if_yes="Record its position.",
                if_no="Report a missing record.",
                stop="Check only this table.",
            )
            (root / "next/xray-audit.json").write_text(json.dumps(test))
            self.run_cli("exchange.py", "--root", root, "build")
        self.run_cli("exchange.py", "init", a, "Unrelated/group", status=1)
        guide = (a / "public/v1/questions/xray-audit.md").read_text()
        self.assertIn("North/sky/issues", guide)
        self.assertNotIn("seankd3/science-engine/issues", guide)
        (group,) = network.discover([], [a, b], skill="catalog-analysis")["items"]
        self.assertEqual(len(group["locations"]), 2)
        self.assertEqual(network.discover([], [a, b], max_bytes=1)["items"], [])
        before = client.Exchange(mirror=a)
        work = json.loads(before.next_tests("xray-audit"))
        self.assertEqual(work["next"]["basis"], group["locations"][0]["report"])
        with patch.object(catalog, "BASE", a):
            spec = research.context("xray-audit", catalog.index())
            research.prepare(
                a,
                spec,
                dict(
                    handle="Observer",
                    question_sha256=spec["question_sha256"],
                    claim="An illustrative observation",
                    method="Checked both catalog records",
                    source="https://example.org/survey",
                    locator="Row seven",
                    uncertainty="Test fixture only",
                ),
            )
            exchange.generate(write=True)
        self.assertEqual(json.loads(client.Exchange(mirror=a).next_tests()), {})
        self.assertNotIn(
            "## Next test", (a / "public/v1/questions/xray-audit.md").read_text()
        )
        with self.assertRaisesRegex(ValueError, "fingerprint differs"):
            client.Exchange(mirror=a, pin=client.digest(before.raw))
        (task,) = network.discover([], [a, b], kind="next")["items"]
        self.assertEqual([i["origin"] for i in task["locations"]], [1])
        (shared,) = network.discover([], [a, b], kind="question")["items"]
        self.assertEqual(len({i["report"] for i in shared["locations"]}), 2)
        # Same ID, different question.
        with patch.object(catalog, "BASE", b):
            p = b / records[1]
            content = json.loads(p.read_bytes())
            content["project"]["question"] = (
                "Does the new position agree with either catalog?"
            )
            p.write_text(json.dumps(content))
            exchange.generate(write=True)
        self.assertEqual(len(network.discover([], [a, b], kind="question")["items"]), 2)

    def test_data_without_tasks(self):
        root = self.lab("Data", "datasets/record-pairs.json", "data/record-pairs.csv")
        with self.assertRaisesRegex(ValueError, "no approved download"):
            client.Exchange(mirror=root).data("record-pairs")
        source = (root / "data/record-pairs.csv").read_bytes()
        (root / "public_datasets.json").write_text(
            json.dumps({"record-pairs": client.digest(source)})
        )
        with patch.object(catalog, "BASE", root):
            exchange.generate(write=True)
            self.assertEqual(client.Exchange(mirror=root).data("record-pairs"), source)
            self.assertEqual(
                len(network.discover([], [root], max_bytes=len(source))["items"]), 1
            )
            (root / "data/record-pairs.csv").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                exchange.generate(write=True)
            with self.assertRaises(ValueError):
                client.Exchange(mirror=root).data("record-pairs")

    def test_invalid_mirror_and_stale_task(self):
        b = self.home / "bad"
        b.mkdir()
        (b / "public").symlink_to(ENGINE / "public", target_is_directory=True)
        partial = self.run_cli(
            "network.py",
            "discover",
            "--mirror",
            b,
            "--mirror",
            ENGINE,
            "--kind",
            "round",
            status=2,
        )
        self.assertFalse(partial["complete"])
        self.assertNotIn(str(self.home), json.dumps(partial))
        self.assertTrue(partial["items"])
        self.assertTrue(
            all(item["locations"][0]["origin"] == 1 for item in partial["items"])
        )
        api = client.Exchange(mirror=ENGINE)
        api.index["questions"]["xray-audit"]["next"]["basis"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "stale"):
            api.next_tests("xray-audit")

    @patch("http.client.HTTPSConnection")
    def test_remote_revisions(self, connection):
        ref = "1" * 40
        for bad in ("../name", "Alice/..", "https://example.org", "Alice/dir?query"):
            with self.assertRaises(ValueError):
                network.lock(["Alice/sky@" + ref, bad + "@" + ref])
        with self.assertRaises(ValueError):
            network.lock(["Alice/sky@" + ref, "alice/sky@" + ref])
        connection.assert_not_called()
        conn = connection.return_value
        response = conn.getresponse.return_value
        response.status = 200
        raw = (ENGINE / "public/v1/index.json").read_bytes()
        response.read.return_value = raw
        config = network.lock(["Alice/sky@" + ref])
        conn.request.assert_called_once_with(
            "GET", f"/Alice/sky/{ref}/public/v1/index.json"
        )
        self.assertEqual(config["sources"][0]["pin"], client.digest(raw))
        path = self.home / "directory.json"
        path.write_text(json.dumps(config))
        response.read.return_value = raw + b" "
        self.assertFalse(network.discover(network.directory(path))["complete"])
        response.status = 302
        with self.assertRaisesRegex(ValueError, "HTTP 302"):
            client.Exchange(repo="Alice/sky")
