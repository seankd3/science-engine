import base64
import json
import struct
import unittest
from unittest.mock import patch

from audits.cmp0116 import check


class XrayAudit(unittest.TestCase):
    def test_separation_and_screen(self):
        self.assertAlmostEqual(check.separation(359.999, 0, 0.001, 0), 7.2)
        self.assertAlmostEqual(check.separation(2, 60, 2.001, 60), 1.8, places=6)
        self.assertAlmostEqual(
            check.separation(
                182.637691696296,
                39.4070064996834,
                182.6397026443011,
                39.409198304018005,
            ),
            9.672,
            places=4,
        )
        x = dict(ra=0, dec=0, ra_b7=0.004, dec_b7=0)
        stars = [
            dict(name=check.TARGET, ra=0.004, dec=0),
            dict(name="other", ra=0.001, dec=0),
        ]
        general = check.rank(x, stars, "")
        self.assertEqual(general[0]["name"], "other")
        self.assertFalse(general[1]["inside"])
        self.assertEqual(check.rank(x, stars, "_b7")[0]["name"], check.TARGET)

    def test_published_result(self):
        result = json.loads((check.HERE / "result.json").read_bytes())
        self.assertEqual((result["xmm_count"], result["csc_count"]), (2, 14))
        rows = result["observations"]
        first = rows["9328500003"]
        self.assertEqual(round(first["hard_over_broad"], 1), result["reported_ratio"])
        for key in ("position", "hard_position"):
            self.assertEqual(sum(r["inside"] for r in first[key]), 3)
            self.assertFalse(
                next(r for r in rows["9338200003"][key] if r["name"] == check.TARGET)[
                    "inside"
                ]
            )
        self.assertEqual(first["position"][2]["name"], check.TARGET)
        self.assertEqual(first["hard_position"][0]["name"], check.TARGET)

    def test_archive_schema_and_incomplete_query(self):
        def chars(text):
            return struct.pack(">i", len(text)) + text.encode()

        encoded = base64.b64encode(
            chars(check.XMM)
            + chars("123")
            + struct.pack(">h9d", 9, 1, 2, 3, 4, 5, 6, 7, 8, 9)
        ).decode()
        units = ["", "", ""] + ["deg", "deg", "arcsec"] * 2 + ["s"] + ["erg/cm^2/s"] * 2
        types = ["char", "char", "short"] + ["double"] * 9
        fields = "".join(
            f'<FIELD name="{key}" datatype="{kind}"'
            + (f' unit="{unit}"' if unit else "")
            + "/>"
            for key, kind, unit in zip(check.XCOLS, types, units, strict=True)
        )
        raw = f'<VOTABLE><INFO name="QUERY_STATUS" value="OK"/><TABLE>{fields}<DATA><BINARY><STREAM encoding="base64">{encoded}</STREAM></BINARY></DATA></TABLE></VOTABLE>'.encode()
        (row,) = check.xmm_rows(raw)
        self.assertEqual((row["obsid"], row["flux_b7"]), ("123", 8))
        with self.assertRaisesRegex(ValueError, "partial"):
            check.xmm_rows(
                raw.replace(
                    b"</VOTABLE>",
                    b'<INFO name="QUERY_STATUS" value="OVERFLOW"/></VOTABLE>',
                )
            )
        with self.assertRaisesRegex(ValueError, "unit"):
            check.xmm_rows(raw.replace(b"arcsec", b"deg"))

    @patch("http.client.HTTPSConnection")
    def test_redirects_are_limited_to_same_job(self, connection):
        r = connection.return_value.getresponse.return_value
        r.status = 303
        r.getheader.side_effect = [
            "https://cda.cfa.harvard.edu/csc21tap/sync/abc",
            "https://cda.cfa.harvard.edu/csc21tap/sync/xyz/results/result",
        ]
        with self.assertRaisesRegex(ValueError, "job URL"):
            check.download("cda.cfa.harvard.edu", "/csc21tap/sync")
        self.assertEqual(connection.call_count, 2)
