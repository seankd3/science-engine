import gzip
import json
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import catalog
import exchange
import network
import public_client
import publisher
import series
from roundcheck import encode, receipt
from verify import sha

ENGINE = Path(__file__).resolve().parent
SAMPLE = b"""utc,value,status
2023-01-01T00:00:00Z,-0.02,ok
2023-01-01T01:00:00Z,,missing
2023-01-01T03:00:00Z,123,flagged
2023-01-01T04:00:00Z,0,ok
2023-01-01T05:00:00Z,2.2,ok
"""


def source(raw):
    return dict(
        title="Temperature",
        url="https://example.org/thermometer.csv",
        format="csv",
        units="Degrees Celsius",
        rights="Example only",
        attribution="Test lab",
        notes="Explicit UTC grid",
        bytes=len(raw),
        sha256=sha(raw),
    )


def metadata(raw=SAMPLE):
    return dict(
        instrument="Thermometer 1",
        quantity="air-temperature",
        unit="degC",
        places=2,
        step_seconds=3600,
        start="2023-01-01T00:00:00Z",
        end="2023-01-01T06:00:00Z",
        timing="UTC",
        calibration="Unknown",
        uncertainty="Unknown",
        source=receipt(source(raw)),
        protocol=series.PROTOCOL,
    )


class Series(unittest.TestCase):
    def test_paired_maxima(self):
        report = series.peaks(
            [0, 25, 0, 0, 0, 26, 0, 1, "absent", 1, 2, 3, 12], 4, 2, 25
        )
        self.assertEqual(
            (report["complete"], report["excluded"], report["tail_slots"]), (2, 1, 1)
        )
        self.assertEqual(
            report["offsets"][0],
            dict(
                offset=0, lower=2, beyond_tolerance=1, loss_ticks=51, max_loss_ticks=26
            ),
        )
        self.assertEqual(report["offsets"][1]["max_loss_ticks"], 0)
        self.assertEqual(series.peaks(["missing"] * 4, 4, 2)["offsets"], [])
        for block, stride, tolerance in ((4, 1, 2), (4, 3, 1), (6, 2, 1), (4, 2, -1)):
            with self.assertRaises(ValueError):
                series.peaks([0] * 4, block, stride, tolerance)

    def test_reject_ambiguous_rows_and_stale_metadata(self):
        for old, new in (
            (b"-0.02", b"nan"),
            (b"-0.02", b"1.019"),
            (b"-0.02", b"1e4"),
            (b"-0.02", b"=1+2"),
            (b",,missing", b",0,missing"),
            (b"03:00", b"03:01"),
            (b"05:00", b"06:00"),
            (b"04:00", b"03:00"),
            (b"Z,", b"+01:00,"),
            (b"status", b"status,extra"),
        ):
            raw = SAMPLE.replace(old, new)
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                series.extract(metadata(raw), source(raw), raw)
        for spec in (
            dict(step_seconds=True),
            dict(end="2099-01-01T06:00:00Z"),
            dict(places=23),
            dict(timing=""),
        ):
            with self.assertRaises(ValueError):
                series.extract(dict(metadata(), **spec), source(SAMPLE), SAMPLE)
        with self.assertRaisesRegex(ValueError, "description"):
            series.extract(metadata(), dict(source(SAMPLE), rights="changed"), SAMPLE)
        with self.assertRaisesRegex(ValueError, "file changed"):
            series.extract(metadata(), source(SAMPLE), SAMPLE.replace(b"2.2", b"1.2"))

    def run_cli(self, root, *args):
        return json.loads(
            subprocess.check_output(
                [sys.executable, "-ESB", ENGINE / "series.py", *args], cwd=root
            )
        )

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_csv_owner_to_agent(self, _):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / "lab"
            publisher.initialize(base, "Example/Lab")
            (base / "series.py").write_text(
                "raise RuntimeError('never run project code')"
            )
            (base / "data/air.csv").write_bytes(SAMPLE)
            (base / "datasets/air.json").write_bytes(encode(source(SAMPLE)))
            args = [
                x
                for k, v in metadata().items()
                if k in series.MEASUREMENT
                for x in ("--" + k.replace("_", "-"), str(v))
            ]
            spec = self.run_cli(base, "prepare", "air", "--root", base, *args)
            self.assertEqual(spec, metadata())
            (base / "series").mkdir(exist_ok=True)
            (base / "series/air.json").write_bytes(encode(spec))
            with patch.object(catalog, "BASE", base):
                with self.assertRaisesRegex(ValueError, "approved archive"):
                    exchange.snapshot()
                (base / "public_datasets.json").write_bytes(
                    encode(dict(air=sha(SAMPLE)))
                )
                exchange.generate(write=True)
            inventory = network.discover([], [base], kind="series")
            self.assertTrue(inventory["complete"])
            self.assertEqual(
                network.discover([], [base], quantity="air-temperature"), inventory
            )
            self.assertEqual(
                network.discover([], [base], quantity="humidity")["items"], []
            )
            (item,) = inventory["items"]
            response = self.run_cli(
                base,
                "read",
                "air",
                "--mirror",
                base,
                "--samples",
                "--expect",
                item["sha256"],
            )
            self.assertEqual(
                response["samples"], [-2, "missing", "absent", "flagged", 0, 220]
            )
            self.assertEqual(
                response["coverage"],
                dict(usable=3, flagged=1, missing=1, absent=1, off_grid=0, slots=6),
            )
            api = public_client.Exchange(mirror=base)
            with patch.object(api, "data", side_effect=AssertionError):
                with self.assertRaisesRegex(ValueError, "budget"):
                    series.replay(api, "air", maximum=len(SAMPLE) - 1)
                with self.assertRaisesRegex(ValueError, "fingerprint"):
                    series.replay(api, "air", expected="0" * 64)
            feed = json.loads(api.datasets())
            feed["air"]["series"]["coverage"]["usable"] = 4
            with patch.object(api, "datasets", return_value=encode(feed)):
                with self.assertRaisesRegex(ValueError, "differs from archive"):
                    series.replay(api, "air")

    def test_archives_and_csv_agree(self):
        # Interpret the source as a table by field names, then group by UTC date.
        # Keep this calculation separate from buoy.observations and series.peaks.
        api = public_client.Exchange(mirror=ENGINE)
        for name in ("monterey-waves", "bodega-waves", "canaveral-waves"):
            info, slots = series.replay(api, name)
            rows = gzip.decompress(api.data(name)).decode("ascii").splitlines()
            columns = rows[0].split()
            wave = columns.index("WVHT")
            days = {}
            csv = ["utc,value,status"]
            for line in rows[2:]:
                row = line.split()
                if row[columns.index("mm")] != "40":
                    continue
                date = "-".join(row[:3])
                hour = row[3]
                value = Decimal(row[wave])
                stamp = f"{date}T{hour}:40:00Z"
                if value == 99:
                    csv.append(stamp + ",,missing")
                else:
                    days.setdefault(date, {})[int(hour)] = int(value * 100)
                    csv.append(stamp + "," + str(value) + ",ok")
            raw = ("\n".join(csv) + "\n").encode()
            src = dict(source(raw), units="metres")
            spec = dict(info["definition"], source=receipt(src))
            check, values = series.extract(spec, src, raw)
            self.assertEqual(info["samples_sha256"], check["samples_sha256"])
            self.assertEqual(values, slots)
            full = [d for d in days.values() if len(d) == 24]
            report = series.peaks(slots, 24, 6, 25)
            self.assertGreater(len(full), 0)
            self.assertEqual(report["complete"], len(full))
            for offset, row in enumerate(report["offsets"]):
                losses = [
                    max(d.values()) - max(v for h, v in d.items() if h % 6 == offset)
                    for d in full
                ]
                self.assertEqual(
                    row,
                    dict(
                        offset=offset,
                        lower=sum(x > 0 for x in losses),
                        beyond_tolerance=sum(x > 25 for x in losses),
                        loss_ticks=sum(losses),
                        max_loss_ticks=max(losses),
                    ),
                )
