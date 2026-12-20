"""Project the checked survey tables into the small CMP0116 repeat input."""

import argparse
import csv
import io
import json
import sys
from pathlib import Path

from audits.cmp0116 import check


def extract(folder):
    saved = json.loads((check.HERE / "result.json").read_bytes())
    check.require(
        check.compute(folder) == saved, "archive rows differ from the original audit"
    )
    xmm = check.xmm_rows((folder / "xmm.xml").read_bytes())
    csc = check.chandra_rows((folder / "chandra.xml").read_bytes())
    (row,) = [r for r in xmm if r["obsid"] == "9328500003" and r["sourcenum"] == 9]
    buf = io.StringIO()
    table = csv.writer(buf, lineterminator="\n")
    table.writerow(
        [
            "catalog",
            "id",
            "ra_deg",
            "dec_deg",
            "hard_ra_deg",
            "hard_dec_deg",
            "flux_hard",
            "flux_broad",
        ]
    )
    table.writerow(
        [
            "xmm",
            row["obsid"],
            row["ra"],
            row["dec"],
            row["ra_b7"],
            row["dec_b7"],
            row["flux_b7"],
            None,
        ]
    )
    for r in csc:
        table.writerow(
            ["csc", r["name"], r["ra"], r["dec"], None, None, None, r["flux_aper_b"]]
        )
    return buf.getvalue().encode("ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    sys.stdout.buffer.write(extract(parser.parse_args().directory))
