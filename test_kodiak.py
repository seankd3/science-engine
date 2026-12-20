import json
import tempfile
import unittest
from itertools import accumulate
from pathlib import Path
from unittest.mock import patch

import desk
import public_client
import repeat
import watch
from audits.kodiak import align, brightness, camera, replay, trial
from audits.kodiak.check import BASE, ROOT, second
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

    def test_brightness_against_cumulative_counts(self):
        locked = json.loads((BASE / "brightness-lock.json").read_bytes())
        report = json.loads((BASE / "brightness.json").read_bytes())
        self.assertEqual(locked, brightness.lock())
        self.assertEqual(report, brightness.score(locked))
        # Count how many pixels cross each of the 255 cut points.
        rows = []
        for raw in TABLE.read_bytes().splitlines()[1:]:
            counts = [0] * 256
            for x in bytes.fromhex(raw.partition(b",")[2].decode()):
                counts[x] += 1
            rows.append(list(accumulate(counts))[:-1])
        predictions = {}
        for i, still in enumerate(rows[300:], 1):
            distances = [
                sum(abs(a - b) for a, b in zip(still, frame)) for frame in rows[:300]
            ]
            costs = sorted((n, sec) for sec, n in enumerate(distances))
            expected = locked["results"][f"still-{i}"]
            self.assertEqual(costs[0], (expected["error"], expected["second"]))
            self.assertGreater(costs[1][0], costs[0][0])
            self.assertEqual(expected["minima"], [costs[0][1]])
            predictions[f"gray-{i}"] = costs[0][1]
        # Independently recover offsets from the archive index.
        records = trial.plan()[1]
        by_id = sorted((item["id"], name) for name, _, _, item in records[:-1])

        labels = {
            f"still-{i}": second(name) - second(records[-1][0])
            for i, (_, name) in enumerate(by_id, 1)
        }
        for key, row in report["rows"].items():
            self.assertEqual(row["label"], labels[key])
            self.assertEqual(row["guess"], predictions[key.replace("still", "gray")])
            self.assertEqual(row["delta"], row["guess"] - labels[key])
            self.assertEqual(
                row["wrong_deltas"],
                {k: row["guess"] - v for k, v in labels.items() if k != key},
            )
        for name, prefix in [("kodiak-frame", "still"), ("kodiak-brightness", "gray")]:
            api = public_client.Exchange(mirror=ROOT)
            task, _, _ = repeat.open_task(api, name)
            ref = repeat.reference(api, name, task)
            if prefix == "gray":
                self.assertEqual(ref, predictions)
            rule = json.loads(
                (ROOT / f"public/v1/repeats/{name}/criterion.json").read_bytes()
            )["rule"]
            self.assertEqual(
                rule["labels"],
                {k.replace("still", prefix): v for k, v in labels.items()},
            )
        self.assertEqual(
            (
                report["hits"],
                report["exact"],
                report["wrong_comparisons"],
                report["wrong_hits"],
            ),
            (7, 2, 56, 0),
        )
        locked["results"]["still-1"]["second"] -= 1
        with self.assertRaisesRegex(ValueError, "predictions"):
            brightness.score(locked)

    def test_camera_selection_by_index_only(self):
        with patch("http.client.HTTPSConnection", side_effect=AssertionError):
            self.assertEqual(
                camera.plan(), json.loads((BASE / "camera.json").read_bytes())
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
