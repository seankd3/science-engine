import gzip
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import desk
import gaps
import public_client
import sensor
import series
import watch
from roundcheck import receipt

ROOT = Path(__file__).resolve().parent
SAVED = ROOT / "audits/wave-peaks/gaps.json"


class Instrument(unittest.TestCase):
    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_owner_to_agent(self, _):
        meta = json.loads((ROOT / "examples/thermometer.json").read_bytes())
        raw = (ROOT / "examples/thermometer.csv").read_bytes()
        owner = sensor.prepare(meta, raw)
        self.assertEqual(owner["audit"]["comparison"]["matched"], 3)
        self.assertEqual(owner["audit"]["comparison"]["mean_ticks"], "0")
        self.assertEqual(owner["audit"]["coverage"]["usable"], 17)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            for config, data in (
                (meta, raw.replace(b"99.0", b"91.0")),
                (
                    dict(
                        meta,
                        measurement=dict(
                            meta["measurement"], calibration="A changed note"
                        ),
                    ),
                    raw,
                ),
            ):
                with self.assertRaisesRegex(ValueError, "inspect"):
                    sensor.prepare(config, data, root, owner["receipt"])
                self.assertFalse(root.exists())
            local = sensor.prepare(meta, raw, root, owner["receipt"])
            self.assertEqual(local["series"], receipt(owner["series"]))
            with self.assertRaises(FileExistsError):
                sensor.prepare(meta, raw, root, owner["receipt"])
            d = desk.Desk(
                [dict(mirror=root, repo=meta["repository"])],
                Path(tmp) / "desk",
                "analyst",
                watch.Budget(100000, 8),
                1,
            )
            self.addCleanup(d.db.close)
            self.assertFalse(d.find(quantity="humidity")["items"])
            (choice,) = d.find("series", quantity="air-temperature")["items"]
            info = d.describe(choice["choice"])
            self.assertEqual(info["measurement"]["quantity"], "air-temperature")
            t = info["ticket"]
            result = d.start(t)
            self.assertEqual(result["origin"]["audit"], receipt(owner["audit"]))
            self.assertEqual(
                json.loads(Path(result["file"]).read_bytes()), owner["audit"]
            )
            self.assertNotIn("dates", result["summary"]["comparison"])
            self.assertTrue(d.start(t)["reused"])
            with self.assertRaises(ValueError):
                d.finish(t, {})
            file = Path(result["worker"]) / "grid.json"
            packet = json.loads(file.read_bytes())
            self.assertEqual(packet["samples"][13], "flagged")
            packet["samples"][13] = 990
            file.write_text(json.dumps(packet))
            with self.assertRaisesRegex(ValueError, "changed measurements"):
                d.start(t)

    def test_calendar_and_unknowns(self):
        # Two readings per day at 00:40 and 12:40. Keep partial edges out.
        slots = [88, 15, 4, 5, "flagged", "absent", 2, "missing", "absent", 46]
        stats = gaps.compare(datetime(2022, 1, 29, 12, 40), 43200, slots)
        self.assertEqual((stats["leading_slots"], stats["trailing_slots"]), (1, 1))
        self.assertEqual(
            (stats["matched"], stats["unmatched"], stats["multiple"]), (1, 1, 1)
        )
        self.assertEqual(stats["mean_ticks"], "-10")
        self.assertIsNone(stats["months"]["2022-01"]["without_month_ticks"])
        self.assertIsNone(stats["dates"]["2022-02-01"]["control_sum"])
        # No observations in a different year should enter January's controls.
        values = [0, 1] + ["absent", "absent"] * 364 + [7, "missing"]
        empty = gaps.compare(datetime(2022, 1, 1), 43200, values)
        self.assertEqual(empty["matched"], 0)
        self.assertIsNone(empty["mean_ticks"])
        self.assertIsNone(empty["positive"])
        self.assertIsNone(empty["omission_range_ticks"])
        self.assertNotIn("mean_ticks", gaps.compare(datetime(2022, 1, 1), 901, slots))
        self.assertEqual(
            gaps.summary(
                datetime(2022, 1, 1),
                300,
                [0, "missing", "absent", 1, "flagged", "missing"],
            ),
            dict(first_start="2022-01-01T00:05:00Z", longest_run=2),
        )

    def test_monterey_from_source_rows(self):
        # A separate reader in decimal metres. Mask by UTC hour keys, not grid positions.
        data = {date(2022, 1, 1) + timedelta(days=i): {} for i in range(365)}
        with gzip.open(ROOT / "data/monterey-2022.txt.gz", "rt", encoding="ascii") as f:
            header = next(f).split()
            next(f)
            for line in f:
                row = dict(zip(header, line.split()))
                if row["mm"] != "40" or row["WVHT"] == "99.00":
                    continue
                day = date(int(row["#YY"]), int(row["MM"]), int(row["DD"]))
                data[day][int(row["hh"])] = int(Decimal(row["WVHT"]) * 100)
        diffs = {}
        saved = json.loads(SAVED.read_bytes())
        stats = saved["comparison"]
        for day, row in data.items():
            if len(row) != 23:
                continue
            (gap,) = set(range(24)) - row.keys()
            controls = [
                max(other[h] for h in row)
                for key, other in data.items()
                if key.month == day.month and len(other) == 24
            ]
            expected = stats["dates"][day.isoformat()]
            self.assertEqual(
                (gap, max(row.values()), sum(controls)),
                (expected["slot"], expected["peak"], expected["control_sum"]),
            )
            diffs[day] = Fraction(max(row.values())) - Fraction(
                sum(controls), len(controls)
            )
        self.assertEqual(len(diffs), 133)
        self.assertEqual(stats["matched"], len(diffs))
        self.assertEqual(stats["unmatched"], 0)
        self.assertEqual(
            sum(diffs.values()) / len(diffs), Fraction(stats["mean_ticks"])
        )
        omissions = []
        for month in range(1, 13):
            inside = [x for d, x in diffs.items() if d.month == month]
            outside = [x for d, x in diffs.items() if d.month != month]
            ref = stats["months"][f"2022-{month:02d}"]
            self.assertEqual(sum(inside) / len(inside), Fraction(ref["mean_ticks"]))
            self.assertEqual(
                sum(outside) / len(outside), Fraction(ref["without_month_ticks"])
            )
            omissions.append(sum(outside) / len(outside))
        self.assertEqual(
            [str(min(omissions)), str(max(omissions))], stats["omission_range_ticks"]
        )
        info, values = series.replay(
            public_client.Exchange(mirror=ROOT), "monterey-2022", saved["series"]
        )
        self.assertEqual(gaps.audit(info, values), saved)
