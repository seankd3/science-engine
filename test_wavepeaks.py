import json
import unittest
from pathlib import Path

import public_client
import wavepeaks
from roundcheck import encode

ROOT = Path(__file__).resolve().parent


class WavePeaks(unittest.TestCase):
    def test_mask_uses_full_days_and_inclusive_tolerance(self):
        slots = [0] * 23 + [25] + ["missing"] + [1] * 23 + [0] * 23 + [26]
        complete, masks = wavepeaks.coverage_masks(slots, 25)
        self.assertEqual(complete, 2)
        self.assertEqual(masks[:23], [1] * 23)
        self.assertEqual(masks[23], 3)
        self.assertEqual(wavepeaks.count_hits([0, 1, 23], masks), 2)
        with self.assertRaisesRegex(ValueError, "complete"):
            wavepeaks.search({"missing": (0, [0] * 24)})

    def test_tie_break_and_early_stop(self):
        values = wavepeaks.search({"two": (2, [3] * 24), "one": (1, [1] * 24)})
        self.assertEqual(values["best_four"]["hours"], (0, 1, 2, 3))
        self.assertEqual(set(values["search"]), {"4"})
        self.assertEqual(values["search"]["4"]["qualifying"], 10626)

    def test_replay_published_search(self):
        root = ROOT / "audits/wave-peaks"
        api = public_client.Exchange(mirror=ROOT)
        result = wavepeaks.evaluate(api, json.loads((root / "plan.json").read_bytes()))
        self.assertEqual(
            encode(result), encode(json.loads((root / "result.json").read_bytes()))
        )
        self.assertEqual(
            [v["qualifying"] for v in result["search"].values()], [0, 0, 18]
        )
        self.assertEqual(result["search"]["6"]["first"]["hours"], (0, 2, 5, 9, 13, 23))

    def test_transfer_threshold_and_missing_days(self):
        hours = [0, 2, 5, 9, 13, 23]
        hit = [0, 25] + [0] * 22
        miss = [0, 26] + [0] * 22
        unknown = ["absent"] * 24
        result = wavepeaks.fixed_schedule(hit * 9 + miss + unknown, hours, 25)
        self.assertTrue(result["meets_target"])
        self.assertEqual(result["excluded"], 1)
        self.assertEqual(result["misses"], [dict(utc_date="2022-01-10", loss_ticks=26)])
        self.assertEqual(
            result["months"]["2022-01"], dict(complete=10, misses=1, excluded=1)
        )
        self.assertFalse(
            wavepeaks.fixed_schedule(hit * 8 + miss, hours, 25)["meets_target"]
        )
        self.assertIsNone(wavepeaks.fixed_schedule(unknown, hours, 25)["meets_target"])
        with self.assertRaises(ValueError):
            wavepeaks.fixed_schedule(hit, hours[:-1] + [13], 25)

    def test_frozen_transfer(self):
        root = ROOT / "audits/wave-peaks"
        baseline = json.loads((root / "result.json").read_bytes())
        plan = json.loads((root / "plan.json").read_bytes())
        api = public_client.Exchange(mirror=ROOT)
        measured = wavepeaks.transfer(api, plan, baseline)
        self.assertEqual(measured, json.loads((root / "transfer.json").read_bytes()))
        with self.assertRaisesRegex(ValueError, "baseline"):
            wavepeaks.transfer(api, dict(plan, tolerance_ticks=26), baseline)
        baseline["search"]["6"]["first"]["hours"][0] = 1
        with self.assertRaisesRegex(ValueError, "baseline"):
            wavepeaks.transfer(api, plan, baseline)
