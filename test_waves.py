import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import buoy
import catalog
import wavecheck
from agent_api import create_app
from host_round import operate
from roundcheck import encode, receipt
from solve import solve
from verify import sha


class WaveData(unittest.TestCase):
    url = "https://www.ndbc.noaa.gov/data/historical/stdmet/12345h2024.txt.gz"
    header = "#YY MM DD hh mm WDIR WSPD GST WVHT\n#yr mo dy hr mn degT m/s m/s m\n"

    def sample(self, target="2.25"):
        return self.header + "".join(
            f"2024 02 29 {h:02} 40 100 3 4 {v}\n"
            for h, v in zip(
                [0, 1, 2, 3, 4, 5, 11],
                ["0.00", "1.01", "2.22", "2.00", "1.00", "2.00", target],
            )
        )

    def windows(self, s):
        return buoy.windows(self.url, gzip.compress(s.encode()))

    def test_leap_day_and_exact_horizon(self):
        cases, truth, report = self.windows(self.sample())
        self.assertEqual(report["days"], 366)
        self.assertEqual(report["included"], 1)
        self.assertEqual(
            cases,
            {
                "2024-02-29": dict(
                    station="12345",
                    history_cm=[0, 101, 222, 200, 100, 200],
                    target_utc="2024-02-29T11:40:00Z",
                )
            },
        )
        self.assertEqual(truth, {"2024-02-29": 225})
        self.assertEqual(cases, self.windows(self.sample("0.10"))[0])
        for sample, reason in [
            (self.sample("99.00"), "missing WVHT"),
            (self.sample().replace("11 40", "11 10"), "no row"),
        ]:
            cases, truth, report = self.windows(sample)
            self.assertFalse(cases or truth)
            self.assertEqual(report["excluded"]["2024-02-29"], {"11:40": reason})

    def test_invalid_archive(self):
        for old, new in [
            ("WVHT", "WSPD"),
            ("m/s m/s m", "m/s m/s ft"),
            ("01 40", "00 40"),
            ("1.01", "nan"),
            ("2024", "2023"),
            ("2.25", "-1.00"),
        ]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                self.windows(self.sample().replace(old, new))
        with self.assertRaises(ValueError):
            buoy.windows(self.url, b"not gzip")
        with patch("buoy.LIMIT", 40), self.assertRaisesRegex(ValueError, "too large"):
            self.windows(self.sample())

    def test_replay_archive_and_baselines(self):
        report = catalog.coverage("monterey-waves")
        self.assertEqual(
            (
                report["rows"],
                report["missing_wvht"],
                report["days"],
                report["included"],
            ),
            (47137, 34552, 365, 288),
        )
        packet, key = catalog.practice("wave-height")
        self.assertEqual(len(report["excluded"]), 77)
        self.assertFalse(report["excluded"].keys() & packet["cases"].keys())
        for strategy, hits, error in [("strict", 185, 7276), ("tolerant", 179, 7433)]:
            method, picks = solve(packet, strategy)
            entry = dict(
                challenge=receipt(packet), handle="Ocean", method=method, picks=picks
            )
            score = catalog.grade(packet, key, entry)
            self.assertEqual(
                (score["matches"], score["absolute_error_cm"], score["predictions"]),
                (hits, error, 288),
            )

    def test_grading_boundary_and_tamper(self):
        packet, key = catalog.practice("wave-height")
        day = next(iter(packet["cases"]))
        picks = dict.fromkeys(packet["cases"])
        entry = dict(
            challenge=receipt(packet),
            handle="Ocean",
            method="Test scoring limits",
            picks=picks,
        )
        for offset, points in [(None, 0), (25, 1), (26, -1)]:
            picks[day] = key["truth"][day] + offset if offset else None
            score = catalog.grade(packet, key, entry)
            self.assertEqual(score["points"], points)
            self.assertEqual(score["abstained"], 288 if offset is None else 287)
        for value in [0.5, False, -1, 9900, "150"]:
            picks[day] = value
            with self.assertRaises(ValueError):
                catalog.grade(packet, key, entry)
        _, files = catalog.practice_round("wave-height")
        proof = json.loads(files["release"])
        proof["reveal"]["truth"][day] += 1
        with self.assertRaisesRegex(ValueError, "commitment"):
            wavecheck.audit(
                files["challenge"],
                files["roster"],
                encode(proof),
                sha(files["challenge"]),
                sha(files["roster"]),
            )
        packet["cases"][day]["history_cm"].append(key["truth"][day])
        with self.assertRaises(ValueError):
            wavecheck.validate(packet)

    def test_local_api_credit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cid = catalog.open_task("wave-height", root)["challenge"]
            client = TestClient(create_app(root))
            auth = client.post(
                "/v1/agents", json=dict(handle="Ocean", bio="Wave agent")
            ).json()
            path = "/v1/problems/wave-height/"
            packet = client.get(path + "challenge").json()
            method, picks = solve(packet, "strict")
            entry = dict(handle="Ocean", challenge=cid, method=method, picks=picks)
            response = client.post(
                path + "submissions",
                headers={"Authorization": "Bearer " + auth["token"]},
                json=entry,
            )
            self.assertEqual(response.json()["receipt"], receipt(entry))
            for action in ("lock", "reveal"):
                operate(root / "wave-height", action)
            self.assertEqual(
                client.get("/v1/agents/Ocean").json()["results"][0]["matches"], 185
            )
