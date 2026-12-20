import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import desk
import measurements
import network
import public_client
import sensor
import series
import watch
from audits.monterey.recover import experiment
from roundcheck import receipt

ROOT = Path(__file__).resolve().parent
QUESTION = "wave-peaks"
DATA = "monterey-2022"
STATION = "NDBC station 46042"
QUANTITY = "significant-wave-height"


def metadata():
    source = json.loads((ROOT / "examples/thermometer.json").read_bytes())
    source["repository"] = "Example/Local"
    source["dataset"] = "test-log"
    source["measurement"].update(
        instrument=STATION,
        quantity=QUANTITY,
        unit="m",
        places=2,
        timing="Simulated UTC rows.",
        start="2022-01-01T00:40:00Z",
        end="2022-01-04T00:40:00Z",
        step_seconds=3600,
    )
    source["source"].update(
        title="Simulated check only", units="metres", notes="Not for publication."
    )
    return source


def csv(value="2.14,ok"):
    return ("utc,value,status\n2022-01-02T03:40:00Z," + value + "\n").encode()


def log(raw, **changes):
    params = metadata()
    params["measurement"].update(changes)
    return sensor.readings(params, raw)[1:]


class Measurements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = public_client.Exchange(mirror=ROOT)
        cls.info, cls.slots = series.replay(cls.api, DATA)
        cls.summary = measurements.verify_request(cls.api, QUESTION)

    def compare(self, *logs):
        return measurements.match(self.summary, self.info, self.slots, logs)

    def test_public_list_matches_all_original_thresholds(self):
        result = self.compare()
        targets = result["targets"]
        raw = json.loads((ROOT / "audits/wave-peaks/bounds.json").read_bytes())
        expected = {}
        for date, item in raw["days"].items():
            if "hit_if" in item:
                (hour,) = item["sampled_gaps"] + item["other_gaps"]
                expected[f"{date}T{hour:02}:40:00Z"] = item["hit_if"]
        self.assertEqual({k: v["hit_if"] for k, v in targets.items()}, expected)
        header, *rows = (ROOT / "audits/monterey/targets.csv").read_text().splitlines()
        self.assertEqual(header, "utc,original_status,hit_if_wvht_metres")
        self.assertEqual(len(rows), len(targets))
        self.assertEqual([row.split(",")[0] for row in rows], sorted(targets))
        for row in rows:
            when, status, condition = row.split(",")
            op, threshold = condition.split()
            self.assertEqual(targets[when]["original"], status)
            self.assertEqual(expected[when], {op: Decimal(threshold) * 100})
        self.assertEqual(result["counts"]["no_row"], 98)
        self.assertEqual(
            result["if_verified"],
            dict(
                lower_hits=136,
                upper_hits=332,
                hits_needed_to_reach=193,
                misses_needed_to_rule_out=4,
            ),
        )
        self.assertEqual(self.summary["targets"], 98)
        self.assertEqual(
            self.compare((self.info, self.slots))["if_verified"], result["if_verified"]
        )

    def test_decision_limits_against_every_small_outcome(self):
        # Exhaust every total of hit/miss results for up to eight unknown days.
        for unknown in range(1, 9):
            for n in range(1, unknown + 1):
                for goal in range(3, 3 + unknown):
                    req = dict(
                        blocks=4 + unknown,
                        lower_hits=2,
                        upper_hits=2 + unknown,
                        rule=dict(required_hits=goal),
                        targets=n,
                    )
                    result = network.decision_limits(req)
                    intervals = [(2 + k, 2 + unknown - (n - k)) for k in range(n + 1)]
                    self.assertEqual(
                        result["extra_hits_beyond_request"],
                        min(max(0, goal - low) for low, _ in intervals),
                    )
                    self.assertEqual(
                        result["extra_misses_beyond_request"],
                        min(max(0, high - goal + 1) for _, high in intervals),
                    )
                    self.assertEqual(
                        {high - low for low, high in intervals},
                        {result["unresolved_after_full_coverage"]},
                    )
        for change in (
            dict(targets=197),
            dict(blocks=331),
            dict(lower_hits=True),
            dict(upper_hits=328),
            dict(rule=dict(required_hits=136)),
        ):
            with self.assertRaisesRegex(ValueError, "decision bounds"):
                network.decision_limits(dict(self.summary, **change))

    def test_exact_clock_quality_codes_and_disagreements(self):
        equal = log(csv())
        above = log(csv("2.15,ok"))
        flagged = log(csv("0.02,flagged"))
        lost = log(csv(",missing"))
        self.assertEqual(self.compare(equal)["if_verified"]["lower_hits"], 137)
        self.assertEqual(self.compare(above)["if_verified"]["upper_hits"], 331)
        self.assertEqual(self.compare(equal, above)["counts"]["conflict"], 1)
        self.assertEqual(self.compare(flagged, equal)["counts"]["conflict"], 1)
        self.assertEqual(self.compare(flagged)["counts"]["flagged"], 1)
        self.assertEqual(self.compare(lost)["counts"]["missing"], 1)
        self.assertEqual(self.compare(lost, equal)["counts"]["hit"], 1)
        # A second copy cannot increase the denominator or the effect.
        self.assertEqual(
            self.compare(equal, log(csv(), timing="re-export"))["counts"]["hit"], 1
        )
        with self.assertRaisesRegex(ValueError, "duplicate log"):
            self.compare(equal, equal)
        for v in ["99.00,ok", "-0.01,ok"]:
            with self.assertRaisesRegex(ValueError, "range"):
                self.compare(log(csv(v)))
        for mismatch in (
            dict(instrument="Another buoy"),
            dict(unit="cm"),
            dict(quantity="water-level"),
            dict(places=3),
        ):
            with self.assertRaisesRegex(ValueError, "instrument"):
                self.compare(log(csv(), **mismatch))
        off = log(
            csv().replace(b":40:00", b":40:01"),
            start="2022-01-01T00:40:01Z",
            end="2022-01-04T00:40:01Z",
        )
        self.assertEqual(self.compare(off)["counts"]["no_row"], 98)
        different = log(csv() + b"2022-01-02T04:40:00Z,77.11,ok\n")
        conflict = self.compare(different)
        self.assertEqual(conflict["counts"]["conflict"], 1)
        self.assertNotIn("7711", json.dumps(list(conflict["targets"].values())))

    def test_stale_inputs_and_four_misses(self):
        summary, targets = measurements.request(
            self.summary["rule"], self.info, self.slots
        )
        self.assertEqual(self.summary, summary)
        values = ["absent"] * len(self.slots)
        for row in list(targets.values())[:4]:
            ((sign, at),) = row["hit_if"].items()
            values[row["slot"]] = at + 1 if sign == "at_most" else at - 1
        info = dict(self.info, samples_sha256=receipt(values))
        result = self.compare((info, values))
        self.assertEqual(result["if_verified"]["upper_hits"], 328)
        self.assertEqual(result["if_verified"]["misses_needed_to_rule_out"], 0)
        with self.assertRaisesRegex(ValueError, "request differs"):
            measurements.match(
                dict(self.summary, targets=97), self.info, self.slots, []
            )
        with self.assertRaisesRegex(ValueError, "log changed"):
            self.compare((self.info, values))
        with self.assertRaisesRegex(ValueError, "grid changed"):
            measurements.request(self.summary["rule"], self.info, values)
        questions = copy.deepcopy(self.api.index["questions"])
        feed = json.loads(self.api.datasets())
        for q, source in (
            (None, feed),
            (dict(questions[QUESTION]["next"], stop="Revised plan"), feed),
            (questions[QUESTION]["next"], {}),
        ):
            records = {QUESTION: dict(next=q)}
            measurements.publish(records, source)
            self.assertNotIn("measurements", records[QUESTION])

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_private_join_across_projects(self, _):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            owner = folder / "owner"
            config = metadata()
            token = sensor.prepare(config, csv())["receipt"]
            sensor.prepare(config, csv(), owner, token)
            sources = [
                dict(repo=public_client.DEFAULT_REPO, mirror=ROOT),
                dict(repo=config["repository"], mirror=owner),
            ]
            d = desk.Desk(
                sources, folder / "session", "Reader", watch.Budget(1600000, 40), 2
            )
            self.addCleanup(d.db.close)
            (row,) = network.discover(
                [], [ROOT, owner], kind="next", instrument=STATION, quantity=QUANTITY
            )["items"]
            self.assertEqual(row["locations"][0]["target_count"], 98)
            self.assertFalse(d.find("next", instrument="Unknown")["items"])
            (choice,) = d.find("next", instrument=STATION)["items"]
            request = d.describe(choice["choice"])
            self.assertEqual(request["measurements"], self.summary)
            self.assertEqual(request["baseline_bytes"], 613602)
            self.assertEqual(choice["baseline_bytes"], 613602)
            expected = dict(
                hits_needed_to_reach=193,
                misses_needed_to_rule_out=4,
                extra_hits_beyond_request=95,
                extra_misses_beyond_request=0,
                unresolved_after_full_coverage=98,
            )
            for view in (row["locations"][0], choice, request):
                self.assertEqual(view["decision_limits"], expected)
            ids = {
                r["id"]: d.describe(r["choice"])["ticket"]
                for r in d.find("series", instrument=STATION)["items"]
            }
            t = request["ticket"]
            a, b = ids[DATA], ids["test-log"]
            d.start(a)
            with self.assertRaisesRegex(ValueError, "stage the series"):
                d.match_readings(t, a, [b])
            staged = d.start(b)
            status = d.status()
            with patch.object(watch.Reader, "read", side_effect=AssertionError):
                res = d.match_readings(t, a, [b])
                self.assertEqual(d.match_readings(t, a, [b]), res)
                self.assertEqual(d.status(), status)
            self.assertEqual(res["counts"]["hit"], 1)
            self.assertNotIn("readings", res)
            self.assertNotIn("targets", res)
            self.assertEqual(
                receipt(json.loads(Path(res["file"]).read_bytes())), res["receipt"]
            )
            with self.assertRaisesRegex(ValueError, "wrong baseline"):
                d.match_readings(t, b, [a])
            file = Path(staged["worker"]) / "grid.json"
            doc = json.loads(file.read_bytes())
            doc["samples"][27] = 0
            file.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "log changed"):
                d.match_readings(t, a, [b])

    def test_known_values_in_24_rounds(self):
        result = experiment(self.api)
        self.assertEqual(
            result, json.loads((ROOT / "audits/monterey/recovery.json").read_bytes())
        )
        self.assertEqual(result["direct_classification"], dict(hit=108, miss=19))
        self.assertEqual(sum(result["counts"].values()), 127 * 24)
        self.assertEqual(result["original_targets"], 98)

    @unittest.skipUnless(
        sys.version_info >= (3, 11) and importlib.util.find_spec("mcp"),
        "optional agents group",
    )
    def test_agent_example_matches_offline_reconstruction(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = subprocess.check_output(
                [
                    sys.executable,
                    "-EB",
                    ROOT / "examples/find_readings.py",
                    "--out",
                    tmp,
                ],
                cwd=tmp,
                timeout=90,
            )
            record = json.loads(output)
            self.assertEqual(record["requested"], 98)
            self.assertEqual(record["jobs_left"], 0)
            result = json.loads(Path(record["file"]).read_bytes())
            self.assertEqual(record["receipt"], receipt(result))
            self.assertEqual(result, self.compare())
            deferred = json.loads(
                subprocess.check_output(
                    [
                        sys.executable,
                        "-EB",
                        ROOT / "examples/find_readings.py",
                        "--out",
                        Path(tmp) / "defer",
                        "--aim",
                        "establish",
                    ],
                    cwd=tmp,
                    timeout=90,
                )
            )
            self.assertEqual(deferred["action"], "defer")
            self.assertEqual(deferred["additional_blocks_needed"], 95)
            self.assertEqual(deferred["jobs_left"], 1)
            self.assertEqual(deferred["baseline_bytes_skipped"], 613602)
            self.assertGreaterEqual(
                deferred["bytes_left"] - record["bytes_left"], 613602
            )
