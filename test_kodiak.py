import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import desk
import public_client
import watch
from audits.kodiak import align, replay, trial
from audits.kodiak.check import BASE, ROOT
from examples.recalculate import kodiak, solve

TABLE = ROOT / "data/kodiak-gray.csv"


class Kodiak(unittest.TestCase):
    def test_replay_and_wrong_labels(self):
        check = replay.replay()
        self.assertEqual(check, json.loads((BASE / "transfer.json").read_bytes()))
        score = check["score"]
        self.assertEqual(
            sorted(r["delta"] for r in score["results"].values()), [0] * 7 + [1]
        )
        wrong = [v for row in check["wrong_deltas"].values() for v in row.values()]
        self.assertEqual(len(wrong), 56)
        self.assertTrue(all(abs(n) > 2 for n in wrong))
        self.assertTrue(score["meets_target"])
        self.assertEqual(align.CHECK, trial.plan()[0]["check"])
        rows = [
            bytes.fromhex(line.split(",")[1])
            for line in TABLE.read_text().splitlines()[1:]
        ]
        details = json.loads((BASE / "distances.json").read_bytes())["results"]
        for n, still in enumerate(rows[300:], 1):
            item = details[check["stills"][f"still-{n}"]]
            costs = sorted(
                (sum(max(x, y) - min(x, y) for x, y in zip(frame, still)), i)
                for i, frame in enumerate(rows[:300])
            )
            best, t = costs[0]
            self.assertEqual((best, t), (item["error_sum"], item["second"]))
            self.assertGreater(costs[1][0] * 100, 101 * best)
            self.assertEqual(item["near"], [])
            self.assertEqual(
                next(pair for pair in costs if abs(pair[1] - t) > 2),
                (item["runner_sum"], item["runner_second"]),
            )

    def test_bad_inputs_before_decode(self):
        rows = TABLE.read_bytes().splitlines()
        for bad in [
            rows[:-1],
            rows[:1] + rows[2:3] + rows[1:2] + rows[3:],
            rows[:1] + [rows[1][:-1]] + rows[2:],
        ]:
            with self.assertRaises(ValueError):
                kodiak(b"\n".join(bad))
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(align, "decode", side_effect=AssertionError),
        ):
            worker = Path(tmp)
            pins = trial.pins()
            keys = {k[:16] + ".jpg": v for k, v in pins.items()}
            keys[align.CLIP] = keys.pop(sorted(keys)[0])
            (worker / "task.json").write_text(json.dumps(dict(files=keys)))
            with self.assertRaisesRegex(ValueError, "wrong worker"):
                align.predict(worker)
            files = {
                align.CLIP if k == align.VIDEO else k[:16] + ".jpg": v
                for k, v in pins.items()
            }
            (worker / "task.json").write_text(json.dumps(dict(files=files)))
            for key in files:
                (worker / key).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed media"):
                align.predict(worker)

    def test_agent_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = desk.Desk(
                [dict(repo=public_client.DEFAULT_REPO, mirror=ROOT)],
                Path(tmp) / "desk",
                "TestAgent",
                watch.Budget(500000, 20),
                1,
            )
            self.addCleanup(d.db.close)
            item = next(
                i
                for i in d.find("repeat", "video-alignment")["items"]
                if i["id"] == "kodiak-frame"
            )
            ticket = d.describe(item["choice"])["ticket"]
            work = d.start(ticket)
            answer = solve(Path(work["worker"]))
            answer.pop("check")
            ret = d.finish(
                ticket,
                dict(answer, limitations="Same data and previously seen answers."),
            )
            self.assertTrue(ret["comparison"]["agreement"])
            self.assertEqual(d.jobs, 0)
