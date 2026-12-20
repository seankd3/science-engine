import copy
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import catalog
import cooperate
import exchange
import public_client
import waveclock
import worker
from agent_api import create_app
from roundcheck import encode, receipt


class WaveClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec, cls.inputs = waveclock.design("wave-clock")
        cls.pin = receipt(cls.spec)

    def test_midnight_leap_day_boundary_and_missing(self):
        rows = ["#YY MM DD hh mm WDIR WSPD GST WVHT", "#yr mo dy hr mn degT m/s m/s m"]
        for day, hour, value in [
            ("02 29", 23, "1.10"),
            ("03 01", 0, "1.01"),
            ("03 01", 1, "0.00"),
            ("03 01", 2, "1.00"),
            ("03 01", 3, "1.70"),
            ("03 01", 4, "1.75"),
            ("03 01", 10, "2.00"),
        ]:
            rows.append(f"2024 {day} {hour:02} 40 0 0 0 {value}")
        values = waveclock.series(gzip.compress("\n".join(rows).encode()), 2024)
        self.assertEqual(len(values), 366 * 24)
        want = dict.fromkeys(waveclock.COUNTS, 0)
        want.update(
            boundary=1, history_gap=364, last_only=1, last_error_cm=25, mean_error_cm=52
        )
        for check in (waveclock.measure, worker.compare):
            self.assertEqual(check(values, 23), want)
            self.assertEqual(check(values, 12)["boundary"], 0)
            self.assertEqual(check(values, 13)["boundary"], 1)
        values[60 * 24 + 10] = None
        result = worker.compare(values, 23)
        self.assertEqual(result["target_gap"], 1)
        self.assertEqual(waveclock.measure(values, 23), result)
        self.assertIsNone(waveclock.totals([result])["last_mae_cm"])

    def test_shards_and_replay(self):
        with patch("waveclock.design", return_value=(self.spec, self.inputs)):
            for part, total in ((0, 3), (3, 2), (1, 73)):
                with self.assertRaises(ValueError):
                    worker.batch("wave-clock", self.pin, "Group", part, total)
            with self.assertRaises(ValueError):
                worker.batch("wave-clock", "f" * 64, "Group", 1, 3)
            batches = [
                worker.batch("wave-clock", self.pin, f"Team{i}", i, 3)
                for i in range(1, 4)
            ]
        self.assertEqual([len(b) for b in batches], [24] * 3)
        with self.assertRaisesRegex(ValueError, "overlapping"):
            waveclock.combine(self.spec, self.inputs, [*batches, batches[0]])
        with self.assertRaisesRegex(ValueError, "missing"):
            waveclock.combine(self.spec, self.inputs, batches[:-1])
        report = waveclock.combine(self.spec, self.inputs, reversed(batches))
        saved = receipt(batches[0][0])
        actual = waveclock.audit(report, self.spec, self.inputs, [saved])
        self.assertTrue(actual["last_better_at_all_additional_stations"])
        with self.assertRaisesRegex(ValueError, "missing contributor"):
            waveclock.audit(report, self.spec, self.inputs, ["a" * 64])
        row = report["results"][batches[0][0]["task"]]
        row["entry"]["result"]["boundary"] = False
        row["receipt"] = receipt(row["entry"])
        with self.assertRaisesRegex(ValueError, "do not replay"):
            waveclock.audit(report, self.spec, self.inputs)
        report["manifest"] = dict(self.spec, id="changed")
        with self.assertRaisesRegex(ValueError, "study changed"):
            waveclock.audit(report, self.spec, self.inputs)

    def test_public_results_from_raw_inputs(self):
        def get(ref, path, limit):
            data = (catalog.BASE / exchange.OUTPUT / path).read_bytes()
            self.assertLessEqual(len(data), limit)
            return data

        with patch("public_client.get", get):
            client = public_client.Exchange()
            name = "wave-clock"
            self.assertEqual(json.loads(client.study(name)), self.spec)
            report = json.loads(client.study(name, "report"))
            summary = json.loads(client.study(name, "summary"))
            self.assertEqual(waveclock.audit(report, self.spec, self.inputs), summary)
            self.assertEqual(summary["checked"], 72)
            for ident in self.spec["cases"]:
                self.assertEqual(
                    client.data(ident),
                    (catalog.BASE / "data" / (ident + ".txt.gz")).read_bytes(),
                )
            client.index["studies"][name]["study"] = "a" * 64
            with self.assertRaisesRegex(ValueError, "manifest"):
                client.study(name)
        for key, n, last, mean in (
            ("monterey-waves", 6817, 180827, 189122),
            ("bodega-waves", 7273, 210901, 220422),
            ("canaveral-waves", 8467, 145473, 153859),
        ):
            row = summary["stations"][key]
            self.assertEqual(
                (row["pairs"], row["last_error_cm"], row["mean_error_cm"]),
                (n, last, mean),
            )
            self.assertEqual(row["starts"], 8760)
            self.assertEqual(sum(row["start_hours_by_lower_error"].values()), 24)
        control = report["results"]["monterey-waves.00"]["entry"]["result"]
        self.assertEqual(
            (control["last_error_cm"], control["mean_error_cm"]), (7276, 7433)
        )

    def test_direction_and_incomplete_stations(self):
        rows = {
            task: dict(entry=dict(result=dict.fromkeys(waveclock.COUNTS, 0)))
            for task in waveclock.tasks(self.spec)
        }
        report = dict(manifest=self.spec, results=rows)

        def decision():
            return waveclock.summarize(report)["last_better_at_all_additional_stations"]

        self.assertIsNone(decision())
        for key in self.spec["cases"]:
            rows[key + ".00"]["entry"]["result"].update(
                both=1, last_error_cm=1, mean_error_cm=2
            )
        rows["monterey-waves.00"]["entry"]["result"]["last_error_cm"] = 3
        self.assertTrue(decision())
        rows["bodega-waves.00"]["entry"]["result"]["last_error_cm"] = 2
        self.assertFalse(decision())

    def test_api_two_handles_share_and_check_results(self):
        with tempfile.TemporaryDirectory() as home:
            root = Path(home)
            api = TestClient(create_app(root))
            info = cooperate.register(root, self.spec, self.inputs)
            self.assertEqual(info["available"], 72)
            with self.assertRaisesRegex(ValueError, "already registered"):
                cooperate.register(root, dict(self.spec, id="second"), self.inputs)
            for handle in ["StationA", "StationB"]:
                token = api.post(
                    "/v1/agents", json={"handle": handle, "bio": "Test station"}
                ).json()["token"]
                (root / (handle + ".key")).write_text(token)

            def call(path, body=None, token=None):
                r = api.request(
                    "POST" if body else "GET",
                    "/v1" + path,
                    content=body,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": "Bearer " + str(token),
                    },
                )
                r.raise_for_status()
                return r.content

            job = json.loads(
                call("/studies/wave-clock/claims", encode(dict(study=self.pin)), token)
            )
            wrong = copy.deepcopy(job)
            wrong["traces"][0] = 9900
            with self.assertRaises(ValueError):
                worker.answer(self.spec, wrong, handle)
            entry = worker.answer(self.spec, job, handle)
            entry["result"]["both"] += 1
            bad = api.post(
                info["results"],
                json=dict(lease=job["lease"], entry=entry),
                headers={"Authorization": "Bearer " + token},
            )
            self.assertEqual(bad.status_code, 422)
            with (
                patch("worker.HOME", root),
                patch("worker.call", call),
                patch("builtins.print"),
                patch("waveclock.design", return_value=(self.spec, self.inputs)),
            ):
                worker.work("wave-clock", self.pin, "StationA", 36)
                self.assertEqual(api.get(info["summary"]).status_code, 409)
                worker.work("wave-clock", self.pin, "StationB", 36)
                summary = worker.download("wave-clock", self.pin, root / "replay")
            self.assertEqual(summary, api.get(info["summary"]).json())
            self.assertEqual(summary["checked"], 72)
            self.assertEqual(
                [r["checked"] for r in api.get(info["leaderboard"]).json()["rankings"]],
                [36, 36],
            )
            self.assertEqual(
                api.get("/v1/agents/StationB").json()["achievements"][0]["checked"], 36
            )
