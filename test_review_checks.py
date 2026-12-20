"""Recompute published sensitivity checks using different methods on the same sources."""

import csv
import json
import math
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import public_client
from examples import review_checks

ROOT = Path(__file__).resolve().parent


class Measurements(unittest.TestCase):
    def test_worker_and_frozen_results(self):
        api = public_client.Exchange(mirror=ROOT)
        for name, path in (
            ("wave-peaks", "wave-peaks/control-deletions.json"),
            ("xray-audit", "cmp0116/margins.json"),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp) / name
                packet = api.review(name, work, 700000)
                self.assertEqual(
                    review_checks.run(work),
                    json.loads((ROOT / "audits" / path).read_bytes()),
                )
                (source,) = packet["sources"].values()
                (work / source["file"]).write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "changed samples"):
                    review_checks.run(work)

    def test_haversine_boundary_distance(self):
        # h = sin^2(angle/2). For a unit direction p, p.(a-b) = 2(h_pb-h_pa)
        # and |a-b| = 2 sqrt(h_ab). Their ratio is sin(distance to the bisector).
        def h(p, q):
            a, b = p
            x, y = q
            return (
                math.sin((b - y) / 2) ** 2
                + math.cos(b) * math.cos(y) * math.sin((a - x) / 2) ** 2
            )

        with (ROOT / "data/cmp-field.csv").open() as f:
            xmm, *rows = csv.DictReader(f)

        def point(r, prefix=""):
            return tuple(
                math.radians(float(r[prefix + k])) for k in ("ra_deg", "dec_deg")
            )

        points = {r["id"]: point(r) for r in rows}
        result = json.loads((ROOT / "audits/cmp0116/margins.json").read_bytes())
        for key, prefix in (("catalog", ""), ("hard", "hard_")):
            p = point(xmm, prefix)
            winner = min(points, key=lambda k: h(p, points[k]))
            a = points[winner]
            angle, rival = min(
                (math.asin((h(p, b) - h(p, a)) / math.sqrt(h(a, b))), name)
                for name, b in points.items()
                if name != winner
            )
            expected = result[key]
            self.assertEqual([winner, rival], expected["sides"])
            shift = math.degrees(angle) * 3600
            self.assertAlmostEqual(shift, expected["shift_arcsec"], delta=0.00000051)
            self.assertEqual(shift >= 1, expected["stable_below_one_arcsec"])

    def test_control_effects_from_original_pair_ledger(self):
        path = ROOT / "audits/wave-peaks"
        baseline = json.loads((path / "nearby.json").read_bytes())
        observed = json.loads((path / "control-deletions.json").read_bytes())
        total = Fraction(baseline["nearby_cm"]) * baseline["eligible"]
        self.assertEqual(set(observed["deletions"]), set(baseline["uses"]))
        means = {}
        for key, count in baseline["uses"].items():
            removed = [
                Fraction(r["nearby_cm"])
                for r in baseline["dates"].values()
                if "nearby_cm" in r and key in (r["before"], r["after"])
            ]
            self.assertEqual(len(removed), count)
            n = baseline["eligible"] - count
            means[key] = (total - sum(removed)) / n
            self.assertEqual(
                observed["deletions"][key], dict(remaining=n, mean_cm=str(means[key]))
            )
        self.assertEqual(observed["reversals"], sum(v < 0 for v in means.values()))
        for key, fn in (("lowest", min), ("highest", max)):
            self.assertEqual(
                observed[key],
                sorted(k for k, v in means.items() if v == fn(means.values())),
            )
