"""Cross-check the source reconstruction against the actual scored practice input."""

import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

import public_client
import roundcheck
import verify
from examples import lead_times

ROOT = Path(__file__).resolve().parent


class Clocks(unittest.TestCase):
    def test_exact_frozen_split(self):
        trial = json.loads(
            (ROOT / "public/v1/rounds/next-night/challenge.json").read_bytes()
        )["cases"]
        with tempfile.TemporaryDirectory() as temp:
            worker = Path(temp) / "worker"
            public_client.Exchange(mirror=ROOT).inputs("sky-gaps", worker, 82452)
            result = lead_times.run(worker)
            self.assertEqual(
                result, json.loads((ROOT / "audits/sky-gaps/result.json").read_bytes())
            )
            data = worker / "input-1.csv"
            excluded, cases = lead_times.split(data.read_bytes())
            data.write_bytes(data.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                lead_times.run(worker)
        self.assertEqual(cases.keys(), trial.keys())
        self.assertEqual((len(cases), len(excluded)), (123, 1))
        for key, entry in trial.items():
            station, history, target = cases[key]
            self.assertEqual(station, entry["station"])
            self.assertEqual(
                history, [roundcheck.utc(row[0]) for row in entry["history"]]
            )
            self.assertEqual(target, roundcheck.utc(entry["target_utc"]))
            self.assertEqual(
                result["by_case_us"][key],
                (target - history[-1]) // timedelta(microseconds=1),
            )

    def test_short_leads_share_clocks_and_both_baselines_match(self):
        release = json.loads(
            (ROOT / "public/v1/rounds/next-night/release.json").read_bytes()
        )
        _, cases = lead_times.split((ROOT / "data/astroos.csv").read_bytes())
        short = {
            k
            for k, (_, times, target) in cases.items()
            if target - times[-1] < timedelta(hours=12)
        }
        self.assertEqual(len(short), 7)
        self.assertEqual(len({(cases[k][0], cases[k][2]) for k in short}), 2)
        self.assertEqual(
            min(t - h[-1] for k, (_, h, t) in cases.items() if k not in short),
            timedelta(hours=19, minutes=14, seconds=29, milliseconds=850),
        )
        entries = {v["handle"]: v["picks"] for v in release["entries"].values()}
        truth = release["reveal"]["truth"]
        for alias, hits in [("strict", 82), ("tolerant", 81)]:
            matches = {
                k
                for k, p in entries[alias].items()
                if verify.separation(p, truth[k]) <= 30
            }
            self.assertTrue(short <= matches)
            self.assertEqual(len(matches - short), hits)

    def test_midnight_strict_cutoffs_and_bad_clocks(self):
        raw = (",".join(lead_times.HEADER) + "\n").encode()
        raw += b"id,A,2022-01-03T02:00:00Z,,\nid,A,2022-01-01T19:00:00Z,,\nid,A,2022-01-03T00:00:00Z,,\nid,A,2022-01-02T12:00:00.0Z,,\n"
        self.assertEqual(
            [
                x["count"]
                for x in lead_times.measure(raw)["strictly_under_hours"].values()
            ],
            [0, 0, 1],
        )
        self.assertEqual(
            lead_times.measure(raw + b"id,A,2022-01-02T23:59:59.999999Z,,\n")[
                "minimum_us"
            ],
            1,
        )
        for row in (
            b"id,B,2022-01-03T01:00:00Z,,",
            b"id,A,2022-02-30T01:00:00Z,,",
            b"id,A,2022-01-02T12:00:00.000Z,,",
        ):
            with self.assertRaises(ValueError):
                lead_times.measure(raw + row)
