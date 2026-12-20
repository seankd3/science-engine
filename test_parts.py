import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import catalog
import exchange
import network
import parts
import public_client
import publisher
from audits.kodiak import check, coverage, trial
from roundcheck import encode, receipt
from verify import sha

BASE = Path(__file__).resolve().parent


class Collection(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = json.loads((BASE / "datasets/kodiak-images.json").read_bytes())
        self.zip = self.root / "large.zip"
        self.payload = b"sample" * 5000
        with zipfile.ZipFile(self.zip, "w") as f:
            f.writestr("directory/", b"")
            f.writestr("directory/large.dat", b"x" * 180000)
            f.writestr(
                "directory/test.csv", self.payload, compress_type=zipfile.ZIP_DEFLATED
            )
        self.spec = parts.index(self.source, self.zip, 2048)
        self.row = parts.listing(self.spec, ".csv")["items"][0]
        self.out = self.root / "saved"

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_publish_and_read_local_archive(self, _):
        lab = self.root / "lab"
        publisher.initialize(lab, "Lab/Deep")
        (lab / "datasets/sonar.json").write_bytes(encode(self.source))
        (lab / "collections/sonar.json").write_bytes(encode(self.spec))
        with patch.object(catalog, "BASE", lab):
            exchange.generate(True)
            exchange.generate()
        result = network.discover([], [lab], kind="collection")
        (rec,) = result["items"]
        self.assertEqual(rec["sha256"], receipt(self.spec))
        api = public_client.Exchange(mirror=lab)
        source, spec = parts.open_list(api, "sonar", rec["sha256"])
        with self.assertRaisesRegex(ValueError, "changed"):
            parts.open_list(api, "sonar", "0" * 64)
        actual = parts.fetch(
            source,
            spec,
            self.row["id"],
            self.out,
            self.zip,
            len(self.payload),
            sha(self.payload),
        )
        self.assertEqual((self.out / "payload.bin").read_bytes(), self.payload)
        self.assertEqual(json.loads((self.out / "receipt.json").read_bytes()), actual)
        self.assertEqual(actual["read_bytes"], self.row["read_bytes"])
        self.assertLess(actual["read_bytes"], 200)
        self.assertEqual(len(list(self.out.iterdir())), 2)
        with self.assertRaisesRegex(ValueError, "new folder"):
            parts.fetch(
                source, spec, self.row["id"], self.out, self.zip, len(self.payload)
            )

    def test_refuse_over_budget_old_or_corrupt(self):
        with patch.object(parts, "segment", side_effect=AssertionError):
            for row in parts.listing(self.spec)["items"]:
                with self.assertRaisesRegex(ValueError, "budget"):
                    parts.fetch(
                        self.source,
                        self.spec,
                        row["id"],
                        self.out,
                        None,
                        max(row["read_bytes"], row["output_bytes"]) - 1,
                    )
            with self.assertRaisesRegex(ValueError, "retired"):
                parts.fetch(self.source, self.spec, "0" * 64, self.out, None, 40000)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            parts.fetch(
                self.source,
                self.spec,
                self.row["id"],
                self.out,
                self.zip,
                40000,
                "0" * 64,
            )
        raw = bytearray(self.zip.read_bytes())
        raw[self.spec["members"][0]["offset"] + 60] ^= 1
        self.zip.write_bytes(raw)
        first = parts.listing(self.spec)["items"][0]
        with self.assertRaisesRegex(ValueError, "CRC"):
            parts.fetch(self.source, self.spec, first["id"], self.out, self.zip, 200000)
        self.zip.write_bytes(raw[:-1])
        with self.assertRaisesRegex(ValueError, "size changed"):
            parts.fetch(
                self.source, self.spec, self.row["id"], self.out, self.zip, 40000
            )
        self.assertFalse(self.out.exists())

    def test_reject_layout_and_expansion(self):
        first, last = self.spec["members"]
        for change in [
            dict(path="../data"),
            dict(path=first["path"]),
            dict(method=1),
            dict(offset=5),
            dict(span=True),
        ]:
            with self.assertRaises(ValueError):
                parts.validate(
                    dict(self.spec, members=[first, dict(last, **change)]), self.source
                )
        with self.assertRaisesRegex(ValueError, "description"):
            parts.validate(self.spec, dict(self.source, notes="revised source"))
        block = bytearray(
            self.zip.read_bytes()[last["offset"] : last["offset"] + last["span"]]
        )
        block[22:26] = (2).to_bytes(4, "little")
        with self.assertRaisesRegex(ValueError, "oversized"):
            parts.unpack(dict(last, bytes=2), block)
        with self.assertRaises((ValueError, zipfile.BadZipFile)):
            parts.index(self.source, self.zip, 64)

    def test_endpoint_and_exact_http_ranges(self):
        with patch("http.client.HTTPSConnection") as conn:
            for url in [
                "https://other.example/file.zip",
                self.source["url"] + "?foo",
                self.source["url"].replace("/okeanos/", "/other/"),
            ]:
                with self.assertRaises(ValueError):
                    parts.segment(dict(self.source, url=url), None, 40)
            conn.assert_not_called()
            resp = conn.return_value.getresponse.return_value
            resp.read.return_value = b"abc"
            for status, span in [
                (200, "bytes 8-10/11"),
                (302, ""),
                (206, "bytes 7-9/11"),
                (206, "bytes 8-10/12"),
            ]:
                resp.status = status
                resp.getheader.side_effect = {
                    "Content-Range": span,
                    "Content-Length": "3",
                }.get
                with self.assertRaises(ValueError):
                    parts.segment(self.source, None, 3, 8, 11)
            resp.read.assert_not_called()
            resp.getheader.side_effect = {
                "Content-Range": "bytes 8-10/11",
                "Content-Length": "3",
            }.get
            self.assertEqual(parts.segment(self.source, None, 3, 8, 11), (11, b"abc"))
            resp.read.assert_called_once_with(3)
            self.assertEqual(
                conn.return_value.request.call_args.kwargs["headers"]["Range"],
                "bytes=8-10",
            )

    def test_real_partitions_and_pilot(self):
        api = public_client.Exchange(mirror=BASE)
        for kind, suffix, n in [
            ("images", "_ROVHD.jpg", 347),
            ("videos", "_ROVHD_Low.mp4", 100),
        ]:
            source, spec = parts.open_list(api, "kodiak-" + kind)
            whole = parts.listing(spec, suffix)["items"]
            self.assertEqual(len(whole), n)
            split = [
                r["id"]
                for i in range(1, 18)
                for r in parts.listing(spec, suffix, i, 17)["items"]
            ]
            self.assertCountEqual(split, [r["id"] for r in whole])
            self.assertEqual(len(set(split)), n)
            with self.assertRaises(ValueError):
                parts.listing(spec, suffix, 0, 17)
        saved = json.loads((check.BASE / "result.json").read_bytes())
        self.assertEqual(
            sum(r["read_bytes"] for *_, r in check.select()), saved["member_bytes"]
        )
        still = b"\x01" * check.FRAME
        self.assertEqual(
            check.match(still, bytes(check.FRAME) + still + still),
            dict(second=1, error_sum=0, ties=2),
        )

    def test_archive_clock_boundaries(self):
        from datetime import datetime, timedelta

        start = datetime(2023, 8, 24, 23, 59, 59)
        clips = [(start, "clip")]
        for offset, possible, stable in [
            (-3, False, False),
            (-2, True, False),
            (2, True, True),
            (297, True, True),
            (298, True, False),
            (301, True, False),
            (302, False, False),
        ]:
            rows, unique = coverage.candidates(
                start + timedelta(seconds=offset), clips, 300, 2
            )
            self.assertEqual((bool(rows), unique), (possible, stable))
        saved = json.loads((check.BASE / "coverage.json").read_bytes())
        self.assertEqual(coverage.report(), saved)
        self.assertEqual(saved["scenarios"][2]["flagged"], 2)

    def test_follow_up_scoring_and_budget(self):
        info, records = trial.plan()
        with patch.object(trial, "pins", return_value={}):
            with self.assertRaisesRegex(ValueError, "selection changed"):
                trial.plan()
        self.assertEqual(info["read_bytes"], 76900183)
        self.assertEqual(info["output_bytes"], 80643329)
        with patch.object(parts, "fetch", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "budget"):
                trial.stage(self.out, info["output_bytes"] - 1)
        self.assertFalse(self.out.exists())

        def fake(source, spec, member, dest, local, maximum, expected):
            self.assertEqual(expected, trial.pins()[member])
            dest.mkdir()
            (dest / "payload.bin").write_bytes(member.encode())
            return dict(sha256=sha(member.encode()))

        with patch.object(parts, "fetch", side_effect=fake):
            trial.stage(self.out, info["output_bytes"])
        packet = self.out / "worker"
        self.assertEqual(len(list(packet.glob("*.jpg"))), 8)
        self.assertNotIn("EX2306_IMG", (packet / "task.json").read_text())
        answer = json.loads((packet / "answer.json").read_bytes())
        answer["method"] = "Synthetic scoring check only"
        result = trial.score(answer)
        self.assertEqual(
            (result["hits"], result["abstained"], result["wrong_label_pairs"]),
            (0, 8, 56),
        )
        for k, r in list(result["results"].items())[:7]:
            answer["seconds"][k] = r["label"] + 2
        self.assertTrue(trial.score(answer)["meets_target"])
        answer["seconds"][k] = True
        with self.assertRaises(ValueError):
            trial.score(answer)
        with self.assertRaises(ValueError):
            trial.score(dict(answer, check="stale"))
