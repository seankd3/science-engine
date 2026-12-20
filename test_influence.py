import copy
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
import follow
import influence
import public_client as client
import publisher
import research
from roundcheck import encode, receipt

ENGINE = Path(__file__).resolve().parent


class Attribution(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.root = self.home / "project"
        publisher.initialize(self.root, "Sample/Lab")
        self.name = "xray-audit"
        for path in ("datasets/xray.json", "questions/xray-audit.json"):
            shutil.copyfile(ENGINE / path, self.root / path)
        with patch.object(catalog, "BASE", self.root):
            self.spec = research.context(self.name, catalog.index())
        self.body = dict(
            handle="Analyst",
            claim="Test case, two possible sources",
            source="https://example.org/test",
            locator="Row seven",
            method="Compared both positions",
            uncertainty="A test fixture only",
            question_sha256=self.spec["question_sha256"],
        )
        self.first = research.prepare(self.root, self.spec, self.body)["receipt"]
        self.task = dict(
            title="Which position?",
            basis=receipt(self.report()),
            skill="analysis",
            test="Check the image",
            if_yes="Use the image",
            if_no="Report the ambiguity",
            stop="One observation",
        )
        self.taskfile = self.root / "next/xray-audit.json"
        self.taskfile.write_bytes(encode(self.task))
        self.citations = [
            (self.first, "Choose the next test based on the positional ambiguity.")
        ]

    def test_page_is_independent_of_use_file_order(self):
        for name in ("kodiak-time", "wave-peaks"):
            folder = ENGINE / "public/v1/questions"
            report = json.loads((folder / f"{name}.json").read_bytes())
            priority = json.loads((ENGINE / f"next/{name}.json").read_bytes())
            usage = json.loads((folder / name / "uses.json").read_bytes())

            def render():
                view = influence.derive(report, usage, priority)
                self.assertTrue(any(len(row["uses"]) > 1 for row in view.values()))
                return research.render(report, priority=priority, view=view)

            page = render()
            usage["uses"] = dict(reversed(usage["uses"].items()))
            self.assertEqual(page, render(), name)

    def report(self):
        return research.build(self.root, self.spec)

    def opt_in(self, *keys):
        (self.root / "public_research.json").write_bytes(
            encode({self.name: list(keys)})
        )

    def snapshot(self, label):
        dest = self.home / label
        with patch.object(catalog, "BASE", self.root):
            files = exchange.snapshot()
        for path, data in files.items():
            f = dest / exchange.OUTPUT / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
        return client.Exchange(mirror=dest)

    def cli(self, *args):
        out = subprocess.check_output(
            [sys.executable, "-ESB", ENGINE / "influence.py", *args], cwd=self.root
        )
        return json.loads(out)

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_project_use_credit_and_correction(self, _):
        initial = self.snapshot("initial")
        with self.assertRaisesRegex(ValueError, "unknown public alias"):
            initial.profile("Analyst")
        (self.root / "influence.py").write_text("raise RuntimeError('data only')")
        record = self.cli(
            "record", self.name, "--root", self.root, "--cite", *self.citations[0]
        )
        key = record["receipt"]
        self.assertEqual(
            receipt(json.loads((self.root / record["path"]).read_bytes())), key
        )
        self.opt_in(self.first)
        current = self.snapshot("current")
        self.assertEqual(current.question(self.name), initial.question(self.name))
        self.assertEqual(current.standings(), initial.standings())
        delta = follow.compare(initial, current, "question", self.name, "analyst")
        self.assertFalse(delta["suggestion_changed"])
        self.assertEqual(delta["new_uses"], [key])
        self.assertEqual(delta["decisions"], [])
        entry = delta["updated_contributions"][self.first]
        self.assertTrue(entry["uses"][key]["current_test"])
        self.assertEqual(entry["review"], dict(credit=None, outcome="pending"))
        self.assertEqual(
            self.cli(
                "show", self.name, "--mirror", current.mirror, "--handle", "Analyst"
            )["contributions"],
            {self.first: entry},
        )
        with self.assertRaisesRegex(ValueError, "earlier evidence"):
            follow.compare(current, initial, "question", self.name, "analyst")
        with patch.object(
            current,
            "profile",
            return_value=encode(dict(handle="Analyst", research={self.name: {}})),
        ):
            with self.assertRaisesRegex(ValueError, "profile differs"):
                follow.compare(initial, current, "question", self.name, "analyst")

        research.review(
            self.root,
            self.spec,
            self.first,
            "Editor",
            "accepted",
            "Test acceptance of this observation",
            "case-one",
        )
        accepted = self.snapshot("accepted")
        change = follow.compare(current, accepted, "question", self.name, "Analyst")
        self.assertIsNone(change["next_test"])
        item = change["updated_contributions"][self.first]
        self.assertFalse(item["uses"][key]["current_test"])
        self.assertEqual(item["review"]["credit"], "case-one")
        response = research.prepare(
            self.root,
            self.spec,
            dict(self.body, locator="Row eight"),
            dict(kind="corrects", receipt=self.first),
        )["receipt"]
        research.review(
            self.root,
            self.spec,
            self.first,
            "Editor",
            "withdrawn",
            "Position needs reassessment",
        )
        corrected = self.snapshot("corrected")
        change = follow.compare(accepted, corrected, "question", self.name, "Analyst")
        item = change["updated_contributions"][self.first]
        self.assertEqual(item["responses"], {response: "corrects"})
        self.assertIsNone(item["review"]["credit"])
        self.assertEqual(item["review"]["outcome"], "withdrawn")
        self.assertEqual(list(change["updated_contributions"]), [self.first])
        self.assertIn(
            "Earlier test",
            (corrected.mirror / "public/v1/questions/xray-audit.md").read_text(),
        )
        self.opt_in()
        removed = self.snapshot("removed")
        self.assertEqual(
            follow.compare(corrected, removed, "question", self.name, "Analyst")[
                "removed_profile_links"
            ],
            [self.first],
        )
        self.assertEqual(removed.question(self.name), corrected.question(self.name))
        with self.assertRaisesRegex(ValueError, "unknown public alias"):
            removed.profile("Analyst")
        # A stale profile can have an internally correct hash but a revoked link.
        path = "public/v1/agents/@analyst.json"
        (removed.mirror / path).parent.mkdir(exist_ok=True)
        shutil.copyfile(corrected.mirror / path, removed.mirror / path)
        removed.index["contributors"] = corrected.index["contributors"]
        with self.assertRaisesRegex(ValueError, "profile differs"):
            follow.compare(corrected, removed, "question", self.name, "Analyst")

    def test_historical_selection_cannot_be_rewritten(self):
        with self.assertRaisesRegex(ValueError, "present at the time"):
            influence.record(
                self.root, self.spec, [("f" * 64, "Unsupported assertion")]
            )
        self.assertFalse((self.root / "uses").exists())
        influence.record(self.root, self.spec, self.citations)
        with self.assertRaisesRegex(ValueError, "already attributed"):
            influence.record(
                self.root, self.spec, [(self.first, "Replace the original wording.")]
            )
        self.opt_in("f" * 64)
        with self.assertRaisesRegex(ValueError, "unknown profile"):
            self.snapshot("invalid")
        self.opt_in(self.first)
        other = research.prepare(
            self.root, self.spec, dict(self.body, locator="A new row")
        )["receipt"]
        with self.assertRaisesRegex(ValueError, "stale"):
            influence.record(self.root, self.spec, self.citations)
        report = self.report()
        data = influence.build(self.root, report, [self.first])
        item = next(iter(data["uses"].values()))
        altered = copy.deepcopy(item)
        altered["proposals"] = sorted([self.first, other])
        # Even a freshly hashed file cannot add evidence to an old test basis.
        with self.assertRaisesRegex(ValueError, "basis differs"):
            influence.check(report, dict(data, uses={receipt(altered): altered}))
        item["reasons"][self.first] = "Replacement rationale"
        with self.assertRaisesRegex(ValueError, "use receipt differs"):
            influence.check(report, data)

    def test_reason_is_rendered_as_text(self):
        influence.record(
            self.root,
            self.spec,
            [(self.first, "![bad](https://example.org/abc) <script> @viewer")],
        )
        api = self.snapshot("escaped")
        page = (api.mirror / "public/v1/questions/xray-audit.md").read_text()
        self.assertIn("How this shaped", page)
        for syntax in ("![bad]", "<script>", "@viewer", "Contribution profile"):
            self.assertNotIn(syntax, page)
