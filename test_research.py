import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import catalog
import evidence
import exchange
import follow
import public_client
import research
from roundcheck import encode, receipt
from verify import sha


class Research(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.base = Path(home.name)
        self.name = "canary-squid"
        self.spec = research.context(self.name, catalog.index())
        self.body = dict(
            handle="Observer",
            question_sha256=self.spec["question_sha256"],
            claim="An illustrative observation",
            method="Checked the original ledger",
            source="https://example.org/ledger",
            locator="Leaf 7",
            uncertainty="Test fixture only",
        )

    def prepare(self, relation=None, **changes):
        return research.prepare(
            self.base, self.spec, dict(self.body, **changes), relation
        )["receipt"]

    def review(self, token, outcome="accepted", credit="case-one", reviewer="Editor"):
        return research.review(
            self.base,
            self.spec,
            token,
            reviewer,
            outcome,
            "Test review with a documented reason",
            credit,
        )["head"]

    def report(self):
        return research.build(self.base, self.spec)

    def test_follow_keeps_pending_evidence_and_reports_reversals(self):
        start = self.report()
        token = self.prepare()
        pending = self.report()
        change = follow.proposal_changes(start, pending, "Observer")
        self.assertEqual(change["new_proposals"], [token])
        self.assertEqual(change["review_counts"], {"pending": 1})
        self.assertIsNone(change["contributions"][token]["credit"])
        with self.assertRaisesRegex(ValueError, "earlier evidence"):
            follow.proposal_changes(pending, start, None)
        self.review(token)
        accepted = self.report()
        self.review(token, "withdrawn", None)
        change = follow.proposal_changes(accepted, self.report(), "observer")
        self.assertEqual(change["decisions"][0]["outcome"], "withdrawn")
        self.assertIsNone(change["contributions"][token]["credit"])
        with self.assertRaisesRegex(ValueError, "history"):
            follow.proposal_changes(self.report(), accepted, None)

    def test_corrections_with_independent_history(self):
        first = self.prepare()
        self.assertEqual(research.replay(self.report(), mine=first)["rankings"], [])
        with self.assertRaisesRegex(ValueError, "own proposal"):
            self.review(first, reviewer="observer")
        accepted = self.review(first)
        revision = self.prepare(
            dict(kind="corrects", receipt=first), handle="Reader", locator="Leaf 8"
        )
        with self.assertRaisesRegex(ValueError, "already credited"):
            self.review(revision)
        with self.assertRaisesRegex(ValueError, "withdraw"):
            self.review(first, "rejected", None)
        self.review(first, "withdrawn", None)
        self.assertEqual(self.report()["summary"]["rankings"], [])
        self.review(revision)
        dispute = self.prepare(
            dict(kind="challenges", receipt=revision), locator="Leaf 9"
        )
        self.review(dispute, "rejected", None)
        result = research.replay(self.report(), mine=first, previous=accepted)
        self.assertEqual(
            result["rankings"],
            [
                dict(
                    handle="Reader",
                    rank=1,
                    observations=1,
                    receipts={"case-one": revision},
                )
            ],
        )
        self.assertEqual(result["latest"][first]["outcome"], "withdrawn")
        self.assertEqual(result["latest"][dispute]["outcome"], "rejected")
        self.assertEqual(len(self.report()["decisions"]), 4)

    def test_credit_and_rank(self):
        self.review(self.prepare())
        self.review(self.prepare(handle="Second"), credit="case-two")
        self.assertEqual(
            [row["rank"] for row in self.report()["summary"]["rankings"]], [1, 1]
        )
        self.review(
            self.prepare(handle="Second", locator="Leaf 9"), credit="case-three"
        )
        self.assertEqual(
            [row["observations"] for row in self.report()["summary"]["rankings"]],
            [2, 1],
        )

    def test_readable_report_preserves_history_and_escapes_participant_text(self):
        token = self.prepare(
            claim="![untrusted](https://example.org/tracker) <b>test</b> @user"
        )
        self.review(token)
        before = research.render(self.report()).decode()
        self.assertIn("Rank 1", before)
        for syntax in ("![untrusted]", "<b>", "@user"):
            self.assertNotIn(syntax, before)
        self.review(token, "withdrawn", None)
        after = research.render(self.report()).decode()
        self.assertIn("**Withdrawn**", after)
        self.assertNotIn("Rank 1", after)
        self.assertIn("**Decision 1**", after)
        self.assertIn("**Decision 2**", after)
        self.assertIn("case-one", after)
        self.assertIn(token, after)

    def test_rewritten_history(self):
        token = self.prepare()
        head = self.review(token)
        self.review(token, "withdrawn", None)
        report = self.report()
        report["decisions"][0]["reason"] = "Different rationale"
        with self.assertRaisesRegex(ValueError, "broken decision"):
            research.replay(report)
        report["decisions"][1]["previous"] = receipt(report["decisions"][0])
        report["summary"] = research.summarize(
            self.spec, report["proposals"], report["decisions"]
        )
        with self.assertRaisesRegex(ValueError, "saved decision"):
            research.replay(report, previous=head)
        report = self.report()
        report["summary"]["rankings"] = [dict(handle="Observer", observations=99)]
        with self.assertRaisesRegex(ValueError, "credit differs"):
            research.replay(report)
        with self.assertRaisesRegex(ValueError, "proposal is missing"):
            research.replay(self.report(), mine="a" * 64)
        report = self.report()
        report["proposals"][token]["proposal"]["claim"] = "A different story"
        with self.assertRaisesRegex(ValueError, "receipt"):
            research.replay(report)
        (self.base / "reviews" / self.name / "00000001.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing or unordered"):
            self.report()

    def test_untrusted_proposals(self):
        for changes in [
            dict(source="https://example.org/path?key=secret"),
            dict(handle="../foo"),
            dict(source="https://user:pass@example.org"),
            dict(source="file:///tmp"),
            dict(uncertainty=""),
            dict(question_sha256="1" * 64),
            dict(credit="case-one"),
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.prepare(**changes)
        with self.assertRaisesRegex(ValueError, "missing related"):
            self.prepare(dict(kind="supports", receipt="0" * 64))
        self.assertEqual(self.report()["proposals"], {})
        token = self.prepare()
        with self.assertRaises(FileExistsError):
            self.prepare()
        with self.assertRaisesRegex(ValueError, "source changed"):
            research.build(self.base, dict(self.spec, dataset_record_sha256="a" * 64))
        with self.assertRaisesRegex(ValueError, "inconsistent alias"):
            self.prepare(handle="OBSERVER")
        record = self.report()["proposals"][token]
        with self.assertRaisesRegex(ValueError, "already present"):
            research.inspect(self.base, self.spec, record)
        clean = self.base / "trusted"
        checked = research.inspect(clean, self.spec, record)
        self.assertEqual(checked["receipt"], token)
        self.assertFalse(clean.exists())
        (self.base / "reviews").symlink_to(
            self.base / "observations", target_is_directory=True
        )
        with self.assertRaisesRegex(ValueError, "directory"):
            self.review(token)

    def test_public_and_private_are_separate(self):
        node = self.base / "state/exchange"
        evidence.setup(node)
        evidence.register(node, self.name, self.spec["project"])
        body = dict(self.body, claim="Private test observation")
        private = evidence.propose(node, self.name, "Observer", body)
        evidence.decide(
            node, private["receipt"], "accepted", "Local credit only", "private-case"
        )
        for directory in ("data", "challenges", "datasets", "questions"):
            shutil.copytree(catalog.BASE / directory, self.base / directory)
        shutil.copyfile(
            catalog.BASE / "public_rounds.json", self.base / "public_rounds.json"
        )
        token = self.prepare()
        head = self.review(token)
        with patch("catalog.BASE", self.base):
            files = exchange.snapshot()
        self.assertFalse(
            any(b"Private test observation" in raw for raw in files.values())
        )
        with patch(
            "public_client.get", side_effect=lambda ref, path, limit: files[path]
        ):
            client = public_client.Exchange()
            raw = client.question(self.name)
            summary = research.replay(json.loads(raw), mine=token, previous=head)
            self.assertEqual(summary["rankings"][0]["observations"], 1)
            self.assertNotIn("Observer", client.standings().decode())
            changed = json.loads(files["datasets.json"])
            changed["squid-records"]["source"]["notes"] = "Altered terms"
            files["datasets.json"] = encode(changed)
            client.index["datasets"].update(
                bytes=len(files["datasets.json"]), sha256=sha(files["datasets.json"])
            )
            with self.assertRaisesRegex(ValueError, "source changed"):
                client.question(self.name)

    def test_standalone_public_replay(self):
        for filename in (
            "research.py",
            "evidence.py",
            "roundcheck.py",
            "verify.py",
            "ranking.py",
        ):
            shutil.copyfile(catalog.BASE / filename, self.base / filename)
        for name, task in catalog.index()["challenges"].items():
            if task["kind"] != "evidence":
                continue
            path = catalog.BASE / exchange.OUTPUT / "questions" / (name + ".json")
            report = json.loads(path.read_bytes())
            out = subprocess.check_output(
                [sys.executable, "-ESB", "research.py", "replay", str(path)],
                cwd=self.base,
            )
            self.assertEqual(json.loads(out), report["summary"])
            self.assertEqual(
                report,
                research.build(catalog.BASE, research.context(name, catalog.index())),
            )
