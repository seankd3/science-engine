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
import public_client
from host_round import standard_utc
from roundcheck import encode, receipt
from solve import solve
from verify import sha


class PublicExchange(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.base = base
        for folder in ("data", "datasets", "questions", "challenges"):
            shutil.copytree(catalog.BASE / folder, base / folder)
        shutil.copyfile(
            catalog.BASE / "public_rounds.json", base / "public_rounds.json"
        )
        self.api = base / exchange.OUTPUT
        self.original = catalog.BASE
        patcher = patch("catalog.BASE", base)
        patcher.start()
        self.addCleanup(patcher.stop)

    def proposed(self, name="next-night", handle="Observatory"):
        packet, _ = catalog.practice(name)
        method, picks = solve(packet, "strict")
        return dict(
            challenge=receipt(packet), method=method, picks=picks, handle=handle
        )

    def local_get(self, ref, path, limit):
        raw = (self.api / path).read_bytes()
        self.assertLessEqual(len(raw), limit)
        return raw

    def test_published_reference_rounds(self):
        # The committed snapshot must replay without a working API, credentials or cache.
        self.api = self.original / exchange.OUTPUT
        with patch("public_client.get", self.local_get):
            client = public_client.Exchange(
                pin=sha((self.api / "index.json").read_bytes())
            )
            for name in client.index["rounds"]:
                n = len(json.loads(client.part(name, "board"))["scores"])
                self.assertEqual(n, json.loads(client.replay(name))["verified"])
                self.assertEqual(
                    client.part(name, "challenge"), encode(catalog.practice(name)[0])
                )
            self.assertEqual("reference", json.loads(client.profile("Strict"))["kind"])

    def test_source_links_and_checked_downloads(self):
        exchange.generate(write=True)
        with patch("public_client.get", self.local_get):
            client = public_client.Exchange()
            sources = json.loads(client.datasets())
            self.assertEqual(
                json.loads(client.coverage("monterey-waves")),
                catalog.coverage("monterey-waves"),
            )
            self.assertEqual(set(sources), set(catalog.index()["datasets"]))
            self.assertEqual(sources["monterey-waves"]["challenges"], ["wave-height"])
            self.assertEqual(
                client.data("monterey-waves"),
                (self.base / "data/monterey-waves.txt.gz").read_bytes(),
            )
            self.assertEqual(
                client.data("astroos"), (self.base / "data/astroos.csv").read_bytes()
            )
            with self.assertRaisesRegex(ValueError, "no approved download"):
                client.data("xray")
            with self.assertRaises(ValueError):
                client.data("../private")
            (self.base / "data/astroos.csv").write_bytes(b"replaced")
            with self.assertRaisesRegex(ValueError, "snapshot"):
                client.data("astroos")
            sources["astroos"]["download"]["path"] = "../../state/private.csv"
            with (
                patch.object(client, "datasets", return_value=encode(sources)),
                self.assertRaisesRegex(ValueError, "descriptor"),
            ):
                client.data("astroos")

    def test_one_entry_becomes_public_and_replayable(self):
        answer = self.proposed()
        result = exchange.prepare("next-night", answer)
        token = result["score"]["receipt"]
        self.assertEqual(result["path"], "entries/next-night/observatory.json")
        self.assertEqual(token, receipt(answer))
        self.assertEqual(1, result["rank"])
        with self.assertRaises(FileExistsError):
            exchange.prepare("next-night", answer)
        self.assertEqual((self.base / result["path"]).read_bytes(), encode(answer))
        exchange.generate(write=True)
        with patch("public_client.get", self.local_get):
            client = public_client.Exchange()
            profile = json.loads(client.profile("observatory"))
            self.assertEqual(profile["kind"], "community")
            self.assertEqual(profile["positive_rounds"], 1)
            self.assertEqual(profile["results"][0]["receipt"], token)
            self.assertIn("Top score", [a["title"] for a in profile["achievements"]])
            self.assertEqual(
                json.loads(client.replay("next-night", token))["verified"], 3
            )
            with self.assertRaisesRegex(ValueError, "missing"):
                client.replay("next-night", "1" * 64)
            scores = json.loads(client.part("next-night", "board"))["scores"]
            self.assertEqual([1, 1, 3], [r["rank"] for r in scores])
        exchange.prepare("marine-links", self.proposed("marine-links"))
        with self.assertRaisesRegex(ValueError, "stale"):
            exchange.generate()
        exchange.generate(write=True)
        with patch("public_client.get", self.local_get):
            profile = json.loads(public_client.Exchange().profile("Observatory"))
            self.assertEqual(2, profile["positive_rounds"])
            self.assertEqual(2, len(profile["results"]))

    def test_no_overwrite_or_alias_collision(self):
        for handle in ("StRiCt", "TOLERANT", "../bad"):
            with self.assertRaises(ValueError):
                exchange.prepare("next-night", self.proposed(handle=handle))
        with self.assertRaises(ValueError):
            exchange.prepare("next-night", self.proposed("marine-links"))
        exchange.prepare("next-night", self.proposed())
        with self.assertRaisesRegex(ValueError, "capitalization"):
            exchange.prepare(
                "marine-links", self.proposed("marine-links", "observatory")
            )

    def test_private_files_and_ineligible_material(self):
        private = self.base / "state" / "exchange"
        private.mkdir(parents=True)
        (private / "secret.json").write_text("fake-private-material")
        self.assertTrue(
            all(
                b"fake-private-material" not in raw
                for raw in exchange.snapshot().values()
            )
        )
        data = self.base / "data/astroos.csv"
        info = catalog.index()["datasets"]["astroos"]
        catalog.save(info, data.read_bytes())
        data.unlink()
        # The local node can use attached inputs. Publication never does.
        self.assertEqual(catalog.board("next-night")["cases"], 123)
        with self.assertRaisesRegex(ValueError, "bundled"):
            exchange.generate(write=True)
        self.assertFalse(self.api.exists())

    def test_no_unapproved_change_or_symlink_output(self):
        pins = exchange.approvals()
        pins["next-night"] = "1" * 64
        with patch("exchange.approvals", return_value=pins):
            with self.assertRaisesRegex(ValueError, "unapproved packet"):
                exchange.generate(write=True)
        self.assertFalse(self.api.exists())
        self.api.mkdir(parents=True)
        target = self.base / "untouched"
        target.write_bytes(b"original")
        (self.api / "index.json").symlink_to(target)
        with self.assertRaisesRegex(ValueError, "symlink"):
            exchange.generate(write=True)
        self.assertEqual(target.read_bytes(), b"original")

    def test_tampered_network_and_forged_rankings(self):
        exchange.generate(write=True)
        with patch("public_client.get", self.local_get):
            with self.assertRaisesRegex(ValueError, "fingerprint"):
                public_client.Exchange(pin="0" * 64)
            client = public_client.Exchange()
            board = self.api / "rounds/next-night/board.json"
            data = json.loads(board.read_bytes())
            data["scores"][0]["points"] = 999
            raw = encode(data)
            board.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "snapshot"):
                client.part("next-night", "board")
            client.index["rounds"]["next-night"]["files"]["board"].update(
                sha256=sha(raw), bytes=len(raw)
            )
            with self.assertRaisesRegex(ValueError, "scores differ"):
                client.replay("next-night")
            with self.assertRaisesRegex(ValueError, "stale"):
                exchange.generate()

    def test_standalone_agent_and_checker(self):
        exchange.generate(write=True)
        folder = self.api / "rounds/next-night"
        solver = self.base / "solver"
        checker = self.base / "checker"
        solver.mkdir()
        checker.mkdir()
        shutil.copyfile(self.original / "solve.py", solver / "solve.py")
        shutil.copyfile(folder / "challenge.json", solver / "challenge.json")
        raw = subprocess.check_output(
            [sys.executable, "-IS", "solve.py", "challenge.json", "strict", "strict"],
            cwd=solver,
        )
        answer = json.loads(raw)
        for filename in ("roundcheck.py", "verify.py"):
            shutil.copyfile(self.original / filename, checker / filename)
        for filename in ("challenge.json", "roster.json", "release.json"):
            shutil.copyfile(folder / filename, checker / filename)
        out = subprocess.check_output(
            [
                sys.executable,
                "-ESB",
                "roundcheck.py",
                ".",
                answer["challenge"],
                sha((checker / "roster.json").read_bytes()),
                "--receipt",
                receipt(answer),
            ],
            cwd=checker,
        )
        self.assertEqual(json.loads(out)[0]["matches"], 89)

    def test_timestamp_padding_does_not_change_precision(self):
        for fraction, expected in [
            ("8", "800"),
            ("88", "880"),
            ("008", "008"),
            ("0008", "000800"),
            ("001203", "001203"),
        ]:
            self.assertEqual(
                standard_utc(f"2022-08-27T08:42:15.{fraction}Z"),
                f"2022-08-27T08:42:15.{expected}Z",
            )
