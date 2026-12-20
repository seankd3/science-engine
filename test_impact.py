import json
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

import impact
import public_client
import watch
from roundcheck import encode
from verify import sha

ROOT = Path(__file__).resolve().parent


class Impact(unittest.TestCase):
    def setUp(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        watch.setup(db)
        self.api = watch.Reader(
            db, public_client.DEFAULT_REPO, watch.Budget(200000, 32), mirror=ROOT
        )

    def test_shared_input_and_scope(self):
        with patch.object(self.api, "read", wraps=self.api.read) as reads:
            out = impact.trace(self.api, "monterey-2022")
        self.assertEqual(
            set(out["recheck"]), {"monterey-gaps", "monterey-matched", "three-buoys"}
        )
        self.assertEqual(list(out["questions"]), ["wave-peaks"])
        self.assertEqual(len(out["questions"]["wave-peaks"]), 3)
        for call in reads.call_args_list:
            path = call.args[0]
            self.assertFalse(path.startswith("../") or path.endswith("reference.json"))
        self.assertEqual(
            [c.args[0] for c in reads.call_args_list].count("datasets.json"), 1
        )
        self.assertEqual(
            list(impact.trace(self.api, "bodega-2022")["recheck"]), ["three-buoys"]
        )

    def test_alias_reaches_the_same_pending_proposal_and_current_test(self):
        feed = json.loads(self.api.datasets())
        feed["copied-table"] = feed["kodiak-gray"]
        with patch.object(self.api, "datasets", return_value=encode(feed)):
            out = impact.trace(self.api, "copied-table")
        self.assertEqual(out["names_for_same_bytes"], ["copied-table", "kodiak-gray"])
        token = out["recheck"]["kodiak-frame"]["proposal"]
        item = out["questions"]["kodiak-time"][token]
        self.assertEqual(item["review"], {"credit": None, "outcome": "pending"})
        self.assertTrue(any(x["current_test"] for x in item["uses"].values()))

    def test_incomplete_is_not_zero(self):
        with self.assertRaisesRegex(ValueError, "link only"):
            impact.trace(self.api, "kodiak-videos")
        self.api.index["repeats"]["xray-field"]["task"]["sha256"] = sha(b"changed")
        with self.assertRaisesRegex(ValueError, "snapshot"):
            impact.trace(self.api, "kodiak-gray")
        self.api.budget.remaining = 0
        with self.assertRaises(watch.Limit):
            impact.trace(self.api, "monterey-2022")
