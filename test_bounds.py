import gzip
import json
import unittest
from datetime import date, timedelta
from decimal import Decimal
from itertools import product
from pathlib import Path

import public_client
import series
import wavepeaks

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "audits/wave-peaks"


class PeakBounds(unittest.TestCase):
    def test_every_small_gap_pattern(self):
        # Missing values can attain both extremes relative to every known value.
        for values in product((-1, 0, 2, "flagged"), repeat=4):
            gaps = [i for i, x in enumerate(values) if x == "flagged"]
            for offsets in ([0], [0, 2], [1, 2, 3]):
                for tolerance in (0, 1):
                    results = set()
                    for fill in product((-10, 10), repeat=len(gaps)):
                        row = list(values)
                        for i, value in zip(gaps, fill):
                            row[i] = value
                        results.add(
                            max(row) - max(row[h] for h in offsets) <= tolerance
                        )
                    expected = (
                        {True: "hit", False: "miss"}[next(iter(results))]
                        if len(results) == 1
                        else "unresolved"
                    )
                    actual = series.peak_bounds(values, 4, offsets, tolerance)
                    item = actual["rows"][0]
                    self.assertEqual(item["outcome"], expected)
                    self.assertEqual(actual["lower_hits"], int(all(results)))
                    self.assertEqual(actual["upper_hits"], int(any(results)))
                    if len(gaps) == 1 and expected == "unresolved":
                        ((relation, bound),) = item["hit_if"].items()
                        for x in [bound - 1, bound, bound + 1]:
                            row = list(values)
                            row[gaps[0]] = x
                            self.assertEqual(
                                max(row) - max(row[h] for h in offsets) <= tolerance,
                                x >= bound if relation == "at_least" else x <= bound,
                            )
                    else:
                        self.assertNotIn("hit_if", item)

    def test_invalid_grid(self):
        for block, offsets, tolerance in [
            (0, [1], 0),
            (3, [1], 0),
            (4, [], 0),
            (4, [0, 1, 2, 3], 0),
            (4, [2, 1], 0),
            (4, [0, 0], 0),
            (4, [True], 0),
            (4, [4], 0),
            (4, [0], -1),
        ]:
            with self.assertRaises(ValueError):
                series.peak_bounds([1, 2, 3, 4], block, offsets, tolerance)
        for x in (False, 1.2, None, "unknown"):
            with self.assertRaises(ValueError):
                series.peak_bounds([1, x], 2, [0])

    def test_check_each_date_against_raw_text(self):
        baseline = json.loads((BASE / "transfer.json").read_bytes())
        api = public_client.Exchange(mirror=ROOT)
        with self.assertRaisesRegex(ValueError, "transfer result changed"):
            wavepeaks.bounds(api, dict(baseline, tolerance_ticks=26))
        report = wavepeaks.bounds(api, baseline)
        self.assertEqual(report, json.loads((BASE / "bounds.json").read_bytes()))
        self.assertEqual(
            (report["lower_hits"], report["upper_hits"], report["required_hits"]),
            (136, 332, 329),
        )
        self.assertEqual(report["one_gap_decisive"], 98)
        self.assertEqual(
            report["counts"]["incomplete"], dict(hit=28, miss=14, unresolved=196)
        )
        calendar = {
            (date(2022, 1, 1) + timedelta(days=i)).isoformat(): [None] * 24
            for i in range(365)
        }
        with gzip.open(ROOT / "data/monterey-2022.txt.gz", "rt") as f:
            col = next(f).split().index("WVHT")
            next(f)
            for line in f:
                fields = line.split()
                if fields[4] == "40" and fields[col] != "99.00":
                    calendar["-".join(fields[:3])][int(fields[3])] = Decimal(
                        fields[col]
                    )
        self.assertEqual(calendar.keys(), report["days"].keys())
        self.assertEqual(sum(obs.count(None) == 1 for obs in calendar.values()), 133)
        self.assertEqual(
            sum(
                len(d["sampled_gaps"]) for d in report["days"].values() if "hit_if" in d
            ),
            4,
        )
        selected = {0, 2, 5, 9, 13, 23}
        for day, obs in calendar.items():
            row = report["days"][day]
            for label, group in [
                ("sampled", selected),
                ("other", set(range(24)) - selected),
            ]:
                self.assertEqual(
                    row[label + "_gaps"], sorted(i for i in group if obs[i] is None)
                )
                known = [obs[i] * 100 for i in group if obs[i] is not None]
                self.assertEqual(row[label], max(known, default=None))

            # Evaluate the original metric at two extreme completions in metres.
            def hits(favourable):
                filled = [
                    x
                    if x is not None
                    else Decimal(98 if (i in selected) == favourable else 0)
                    for i, x in enumerate(obs)
                ]
                return max(filled) - max(filled[h] for h in selected) <= Decimal("0.25")

            outcome = "hit" if hits(False) else "unresolved" if hits(True) else "miss"
            self.assertEqual(row["outcome"], outcome, day)
