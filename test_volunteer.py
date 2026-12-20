import copy
import gzip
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
import handoff
import network
import public_client
import publisher
import volunteer
import waveclock
from roundcheck import encode, receipt
from verify import sha

ENGINE = Path(__file__).resolve().parent


class Volunteer(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        root = self.root = Path(home.name) / "lab"
        publisher.initialize(root, "North/sea")
        base = patch.object(catalog, "BASE", root)
        base.start()
        self.addCleanup(base.stop)
        self.name = "trial"
        plan = json.loads((ENGINE / "studies/wave-clock/plan.json").read_bytes())
        plan.update(id=self.name, reference="first", sources={})
        folder = root / "studies" / self.name
        folder.mkdir(parents=True)
        for idx, station in enumerate(("first", "second")):
            rows = [
                "#YY MM DD hh mm WDIR WSPD GST WVHT",
                "#yr mo dy hr mn degT m/s m/s m",
            ]
            for h in range(12 + idx * 10):
                rows.append(f"2024 01 01 {h:02} 40 0 0 0 1.{h:02}")
            raw = gzip.compress(("\n".join(rows) + "\n").encode(), mtime=0)
            (root / "data" / (station + ".txt.gz")).write_bytes(raw)
            info = json.loads((ENGINE / "datasets/bodega-waves.json").read_bytes())
            info.update(
                sha256=sha(raw),
                bytes=len(raw),
                url=f"https://www.ndbc.noaa.gov/data/historical/stdmet/1234{idx}h2024.txt.gz",
            )
            (root / "datasets" / (station + ".json")).write_bytes(encode(info))
            plan["sources"][station] = sha(raw)
        (folder / "plan.json").write_bytes(encode(plan))
        self.spec, self.inputs = waveclock.design(self.name)
        self.pin = receipt(self.spec)
        (root / "public_work.json").write_bytes(encode({self.name: self.pin}))
        self.refresh()

    def refresh(self):
        exchange.generate(write=True)
        self.api = public_client.Exchange(mirror=self.root)

    def install(self, batch):
        path = self.root / volunteer.relative(self.name, batch)
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(encode(batch))
        return path

    def test_handoff_competing_batch_and_already_received(self):
        batch, info = volunteer.run(self.api, self.name, self.pin, "Reader", "first", 2)
        packet = handoff.prepare(self.api, "work", self.name, batch)
        alt = copy.deepcopy(packet)
        alt["record"][0]["handle"] = "Different"
        alt["receipt"] = receipt(alt["record"])
        self.assertEqual(handoff.check(self.api, packet)["receipts"], info["receipts"])
        self.install(batch)
        self.refresh()
        with self.assertRaisesRegex(ValueError, "already covered"):
            handoff.check(self.api, alt)
        self.assertEqual(handoff.check(self.api, packet)["status"], "already_published")
        with self.assertRaisesRegex(ValueError, "already published"):
            handoff.prepare(self.api, "work", self.name, batch)

    def test_follow_distinguishes_receipts_from_conclusions(self):
        base = self.root.parent / "base"
        shutil.copytree(self.root / "public", base / "public")
        original = public_client.Exchange(mirror=base)
        batch, details = volunteer.run(
            self.api, self.name, self.pin, "Reader", "first", 2
        )
        self.install(batch)
        self.refresh()
        change = follow.compare(original, self.api, "work", self.name, "Reader")
        self.assertEqual(change["status"], "open")
        self.assertEqual(change["new_profile_receipts"], details["receipts"])
        self.assertEqual(change["remaining_by_station"], {"first": 22, "second": 24})
        with self.assertRaisesRegex(ValueError, "earlier evidence"):
            follow.compare(self.api, original, "work", self.name)
        with (
            patch.object(
                self.api,
                "profile",
                return_value=encode(
                    {
                        "handle": "Reader",
                        "work": {self.name: {"study": self.pin, "receipts": {}}},
                    }
                ),
            ),
            self.assertRaisesRegex(ValueError, "profile"),
        ):
            follow.compare(original, self.api, "work", self.name, "Reader")
        self.api.index["repository"] = "South/sea"
        with self.assertRaisesRegex(ValueError, "publisher"):
            follow.compare(original, self.api, "work", self.name)

    def test_contribute_replay_finish(self):
        first, detail = volunteer.run(
            self.api, self.name, self.pin, "Reader", "first", 2
        )
        self.assertEqual(
            volunteer.run(self.api, self.name, self.pin, batch=first)[1], detail
        )
        self.install(first)
        self.refresh()
        token = receipt(first[0])
        self.api.work(self.name, token)
        _, verified = volunteer.run(self.api, self.name, self.pin, mine=token)
        self.assertEqual(verified["handle"], "Reader")
        self.assertEqual(verified["task"], first[0]["task"])
        profile = json.loads(self.api.profile("Reader"))
        profile["work"][self.name]["receipts"].clear()
        with (
            patch.object(self.api, "profile", return_value=encode(profile)),
            self.assertRaisesRegex(ValueError, "profile"),
        ):
            volunteer.run(self.api, self.name, self.pin, mine=token)
        with self.assertRaisesRegex(ValueError, "missing contributor"):
            self.api.work(self.name, "0" * 64)
        with self.assertRaisesRegex(ValueError, "already covered"):
            volunteer.run(self.api, self.name, self.pin, batch=first)
        partial = self.api.index["work"][self.name]
        self.assertEqual(len(partial["open"]), 46)
        self.assertIsNone(partial["summary"])
        profile = json.loads(self.api.profile("reader"))
        self.assertEqual(profile["work"][self.name]["receipts"], detail["receipts"])
        self.assertEqual(json.loads(self.api.standings())["agents"], [])
        self.assertEqual(
            len(network.discover([], [self.root], kind="work")["items"]), 2
        )
        for station in ("first", "second"):
            batch, _ = volunteer.run(
                self.api, self.name, self.pin, "Other", station, 24
            )
            self.install(batch)
            self.refresh()
        item = self.api.index["work"][self.name]
        self.assertEqual(item["open"], [])
        self.assertFalse(network.discover([], [self.root], kind="work")["items"])
        summary = json.loads(
            self.api.checked(item["summary"], "work/trial/summary.json")
        )
        self.assertEqual(
            summary,
            waveclock.audit(
                json.loads(self.api.work(self.name)), self.spec, self.inputs, [token]
            ),
        )
        self.assertEqual(summary["checked"], 48)
        with self.assertRaisesRegex(ValueError, "no open"):
            volunteer.run(self.api, self.name, self.pin, "Third")

    def test_forged_counts_duplicate_handle_and_name(self):
        batch, _ = volunteer.run(self.api, self.name, self.pin, "Reader", "first", 2)
        for edit, reason in (
            ([batch[0]] * 2, "already covered"),
            ([batch[0], dict(batch[1], handle="Wrong")], "mixed"),
            ([dict(batch[0], study="b" * 64)], "wrong work"),
            ([dict(batch[0], handle="Strict")], "reserved"),
        ):
            with self.assertRaisesRegex(ValueError, reason):
                volunteer.run(self.api, self.name, self.pin, batch=edit)
        fake = copy.deepcopy(batch)
        fake[0]["result"]["boundary"] += 1
        path = self.install(fake)
        with self.assertRaisesRegex(ValueError, "do not replay"):
            exchange.snapshot()
        path.write_bytes(encode(batch))
        with self.assertRaisesRegex(ValueError, "filename"):
            exchange.snapshot()
        path.unlink()
        self.install(batch)
        self.install([dict(batch[0], handle="Other")])
        with self.assertRaisesRegex(ValueError, "already covered"):
            exchange.snapshot()

    def test_budget_and_changed_inputs(self):
        size = self.spec["archives"]["first"]["bytes"]
        with patch.object(self.api, "data", side_effect=AssertionError):
            for kwargs in (
                dict(limit=0),
                dict(limit=25),
                dict(budget=size - 1, station="first"),
            ):
                with self.assertRaises(ValueError):
                    volunteer.run(self.api, self.name, self.pin, "Reader", **kwargs)
            with self.assertRaisesRegex(ValueError, "revision"):
                volunteer.run(self.api, self.name, "0" * 64, "Reader")
        with patch.object(self.api, "data", wraps=self.api.data) as fetch:
            entries, _ = volunteer.run(
                self.api, self.name, self.pin, "Reader", budget=size, limit=24
            )
            self.assertEqual(fetch.call_count, 1)
            self.assertTrue(all(row["task"].startswith("first.") for row in entries))
        self.api.index["work"][self.name]["open"].pop()
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            self.api.work(self.name)
        (self.root / "data/first.txt.gz").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "snapshot changed"):
            volunteer.run(
                public_client.Exchange(mirror=self.root),
                self.name,
                self.pin,
                "Test",
                "first",
            )

    def test_external_agent_and_inspection(self):
        dest = self.root.parent / "participant"
        dest.mkdir()

        def cli(action, *args):
            p = subprocess.run(
                [
                    sys.executable,
                    "-ESB",
                    ENGINE / "volunteer.py",
                    "--mirror",
                    self.root,
                    action,
                    self.name,
                    self.pin,
                    *args,
                ],
                cwd=dest,
                capture_output=True,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)

        details = cli("run", "Contributor", "--limit", "3")
        self.assertEqual(len(details["receipts"]), 3)
        self.assertEqual(cli("inspect", details["path"]), details)
        self.assertEqual(list(dest.rglob("*.json")), [dest / details["path"]])
        self.assertFalse((self.root / details["path"]).exists())
        retry = subprocess.run(
            [
                sys.executable,
                "-ESB",
                ENGINE / "volunteer.py",
                "--mirror",
                self.root,
                "run",
                self.name,
                self.pin,
                "Contributor",
            ],
            cwd=dest,
            capture_output=True,
        )
        self.assertNotEqual(retry.returncode, 0)
        self.assertIn(b"overlaps a local batch", retry.stderr)
