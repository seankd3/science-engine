import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import catalog
import desk
import exchange
import handoff
import public_client
import publisher
import returns
import watch
from examples.recalculate import solve
from roundcheck import encode, receipt

ROOT = Path(__file__).resolve().parent
NAME = "xray-field"


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.api = public_client.Exchange(mirror=ROOT)
        self.d = desk.Desk(
            [dict(repo=public_client.DEFAULT_REPO, mirror=ROOT)],
            self.home / "mine",
            "Outside",
            watch.Budget(2000000, 30),
            2,
        )
        self.addCleanup(self.d.db.close)
        self.ticket = self.d.describe(
            self.d.find("repeat", "catalog-analysis")["items"][0]["choice"]
        )["ticket"]
        worker = Path(self.d.start(self.ticket)["worker"])
        answer = solve(worker)
        del answer["check"]
        answer["results"]["hard-rank"] += 1
        answer["limitations"] = "Intentional disagreement in a local test."
        self.saved = self.d.finish(self.ticket, answer)
        self.draft = json.loads(Path(self.saved["file"]).read_bytes())
        self.packet = handoff.prepare(self.api, "repeat", NAME, self.draft)

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_private_result_isolated_and_review_bound(self, _):
        original = self.saved["receipt"]
        with self.assertRaisesRegex(ValueError, "receipt"):
            self.d.prepare_contribution(self.ticket, "a" * 64)
        preview = self.d.prepare_contribution(self.ticket, original)
        self.assertEqual(preview, self.d.prepare_contribution(self.ticket, original))
        data = Path(preview["file"]).read_bytes()
        self.assertEqual(data, encode(self.packet))
        self.assertNotIn(str(self.home).encode(), data)
        self.assertNotIn(self.ticket.encode(), data)
        review = handoff.check(self.api, self.packet)
        self.assertEqual(review["receipt"], original)
        self.assertEqual(set(review["comparison"]["differences"]), {"hard-rank"})
        dest = self.home / "stage"
        changed = copy.deepcopy(self.packet)
        changed["record"]["limitations"] = "Changed after the review."
        changed["receipt"] = receipt(changed["record"])
        with self.assertRaisesRegex(ValueError, "inspect again"):
            handoff.stage(self.api, changed, dest, review["review_id"])
        self.assertFalse(dest.exists())
        handoff.stage(self.api, self.packet, dest, review["review_id"])
        self.assertEqual((dest / review["path"]).read_bytes(), encode(self.draft))
        self.assertEqual(len(list(dest.rglob("*.json"))), 1)
        with self.assertRaises(FileExistsError):
            handoff.stage(self.api, self.packet, dest, review["review_id"])
        self.api.raw += b" "
        with self.assertRaisesRegex(ValueError, "inspect again"):
            handoff.stage(
                self.api, self.packet, self.home / "other", review["review_id"]
            )

    def test_wrong_recipient_modified_or_extra_data(self):
        for change in [
            dict(project="other/project"),
            dict(id="../example"),
            dict(receipt="0" * 64),
            dict(selection="0" * 64),
            dict(path="entry.json"),
            dict(kind="series"),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                handoff.check(self.api, dict(self.packet, **change))
        modified = dict(self.draft, private="do not export")
        with self.assertRaises(ValueError):
            handoff.check(
                self.api, dict(self.packet, record=modified, receipt=receipt(modified))
            )
        Path(self.saved["file"]).write_bytes(encode(modified))
        with self.assertRaisesRegex(ValueError, "receipt"):
            self.d.prepare_contribution(self.ticket, self.saved["receipt"])
        t = self.d.describe(self.d.find("series")["items"][0]["choice"])["ticket"]
        with self.assertRaisesRegex(ValueError, "private"):
            self.d.prepare_contribution(t, "a" * 64)

    def test_open_question_needs_original_selection(self):
        name = "kodiak-time"
        task = self.api.index["questions"][name]["next"]
        report = json.loads(self.api.question(name))
        entry = copy.deepcopy(next(iter(report["proposals"].values())))
        entry["proposal"].update(
            handle="TestLab", claim="Test only, no scientific assertion."
        )
        packet = handoff.prepare(self.api, "next", name, entry, receipt(task))
        self.assertEqual(
            handoff.check(self.api, packet)["review"]["outcome"], "pending"
        )
        task["title"] = "A different question"
        with self.assertRaisesRegex(ValueError, "test changed"):
            handoff.check(self.api, packet)

    def test_another_project_can_receive_and_replay_without_a_fork(self):
        lab = self.home / "lab"
        publisher.initialize(lab, "Example/Observatory")
        self.assertTrue((lab / ".github/ISSUE_TEMPLATE/contribution.yml").exists())
        for f in [
            "datasets/xray.json",
            "datasets/cmp-field.json",
            "next/xray-audit.json",
            "data/cmp-field.csv",
            "questions/xray-audit.json",
            "repeats/xray-field.json",
        ]:
            shutil.copyfile(ROOT / f, lab / f)
        shutil.copytree(
            ROOT / "observations/xray-audit", lab / "observations/xray-audit"
        )
        pin = json.loads((lab / "datasets/cmp-field.json").read_bytes())["sha256"]
        (lab / "public_datasets.json").write_bytes(encode({"cmp-field": pin}))
        with patch.object(catalog, "BASE", lab):
            exchange.generate(True)
            api = public_client.Exchange(mirror=lab)
            with self.assertRaisesRegex(ValueError, "recipient"):
                handoff.check(api, self.packet)
            packet = handoff.prepare(api, "repeat", NAME, self.draft)
            info = handoff.check(api, packet)
            stage = self.home / "staged"
            handoff.stage(api, packet, stage, info["review_id"])
            shutil.copyfile(stage / info["path"], lab / info["path"])
            exchange.generate(True)
            after = public_client.Exchange(mirror=lab)
            checked = handoff.check(after, packet)
            self.assertEqual(checked["status"], "already_published")
            self.assertEqual(
                returns.replay(after, NAME, self.saved["receipt"])["disputed"],
                ["hard-rank"],
            )
            with self.assertRaisesRegex(ValueError, "already published"):
                handoff.stage(
                    after, packet, self.home / "duplicate", checked["review_id"]
                )

            question = "xray-audit"
            current = after.index["questions"][question]["next"]
            record = copy.deepcopy(
                next(iter(json.loads(after.question(question))["proposals"].values()))
            )
            record["proposal"].update(
                handle="Outside", claim="Simulated objection for the handoff test only."
            )
            note = handoff.prepare(after, "next", question, record, receipt(current))
            diagnosis = handoff.check(after, note)
            stage = self.home / "evidence"
            handoff.stage(after, note, stage, diagnosis["review_id"])
            shutil.copyfile(stage / diagnosis["path"], lab / diagnosis["path"])
            exchange.generate(True)
            latest = public_client.Exchange(mirror=lab)
            self.assertIsNone(latest.index["questions"][question]["next"])
            final = handoff.check(latest, note)
            self.assertEqual(final["status"], "already_published")
            self.assertEqual(final["review"], dict(outcome="pending", credit=None))
