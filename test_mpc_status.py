"""The MPC snapshot is a dated observation of an outside decision. Check it offline."""

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("wamo", ROOT / "audits/mpc-status/wamo.py")
wamo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wamo)
SNAPSHOT = json.loads((ROOT / "audits/mpc-status/snapshot.json").read_bytes())


def replies(tracks, status_for=lambda key, s: s):
    found = [
        {
            key: [
                dict(obsid=o, status=status_for(key, s), submission_id=row["submissions"][0])
                for o, s in row["observations"]
            ]
        }
        for key, row in tracks.items()
    ]
    return [dict(found=found, not_found=[])]


class Snapshot(unittest.TestCase):
    def test_covers_every_track_in_the_pinned_file(self):
        raw = wamo.SOURCE.read_bytes()
        self.assertEqual(SNAPSHOT["input_sha256"], wamo.hashlib.sha256(raw).hexdigest())
        self.assertEqual(sorted(SNAPSHOT["tracks"]), wamo.tracks(raw))
        self.assertEqual(SNAPSHOT["tracks_by_status"], dict(D=1, M=1, W=122))
        self.assertEqual(SNAPSHOT["observations"], dict(D=9, M=9, W=1399))
        counts = wamo.rows(raw)
        for key, row in SNAPSHOT["tracks"].items():
            self.assertEqual(len(row["observations"]), counts[key])
            self.assertTrue(all(s < wamo.FILED_BEFORE for s in row["submissions"]))
        self.assertEqual(SNAPSHOT["decided"], {"AHT0120 W84": dict(M=9), "CF15A 568": dict(D=9)})

    def test_summary_rebuilds_from_replies_and_reports_changes(self):
        counts = wamo.rows(wamo.SOURCE.read_bytes())
        again = wamo.summarize(counts, replies(SNAPSHOT["tracks"]))
        self.assertEqual(
            {k: v["statuses"] for k, v in again.items()},
            {k: v["statuses"] for k, v in SNAPSHOT["tracks"].items()},
        )
        self.assertEqual(wamo.changes(SNAPSHOT["tracks"], again), {})
        moved = wamo.summarize(
            counts,
            replies(SNAPSHOT["tracks"], lambda k, s: "M" if k == "AHT0001 W84" else s),
        )
        self.assertEqual(
            wamo.changes(SNAPSHOT["tracks"], moved),
            {"AHT0001 W84": dict(before=dict(W=15), after=dict(M=15))},
        )

    def test_unknown_status_or_missing_track_fails(self):
        counts = wamo.rows(wamo.SOURCE.read_bytes())
        with self.assertRaises(AssertionError):
            wamo.summarize(counts, replies(SNAPSHOT["tracks"], lambda k, s: "X"))
        partial = dict(list(SNAPSHOT["tracks"].items())[1:])
        with self.assertRaises(AssertionError):
            wamo.summarize(counts, replies(partial))
        with self.assertRaises(AssertionError):
            wamo.summarize(dict(counts, **{"AHT0001 W84": 1}), replies(SNAPSHOT["tracks"]))


if __name__ == "__main__":
    unittest.main()
