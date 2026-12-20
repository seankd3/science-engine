"""Rebuild the minimal tracklet table from the published AstroOS snapshot."""

import argparse
import csv
import io
import re
import tarfile
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

from verify import require, sha

REVISION = "da002a64f4a1500fb0938cb5a4ded500db21e4db"
MANIFEST = "af4790d92e80cd65ffd41f9bf7b2d3534769afbcf23e58024d81dbb92faeca81"


def convert(archive):
    root = "astro-discoveries-" + REVISION + "/"
    with tarfile.open(archive, "r:gz") as bundle:

        def get(path):
            item = bundle.getmember(root + path)
            require(item.isfile() and item.size < 1000000, "invalid source file")
            return bundle.extractfile(item).read()

        manifest = get("SHA256SUMS.txt")
        require(sha(manifest) == MANIFEST, "wrong source manifest")
        files = {
            path: checksum
            for checksum, path in (
                line.split(maxsplit=1) for line in manifest.decode().splitlines()
            )
            if re.fullmatch(r"mpc/ades_xml/[A-Za-z0-9]+\.xml", path)
        }
        require(len(files) == 124, "expected all 124 published tracks")
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["case", "station", "utc", "ra_deg", "dec_deg"])
        for path, digest in sorted(files.items()):
            raw = get(path)
            require(sha(raw) == digest, "changed source record")
            observations = ElementTree.fromstring(raw).findall(".//optical")
            require(len(observations) >= 3, "missing optical data")
            for obs in sorted(
                observations,
                key=lambda v: datetime.fromisoformat(
                    v.findtext("obsTime").replace("Z", "+00:00")
                ),
            ):
                row = [
                    obs.findtext(field)
                    for field in ("trkSub", "stn", "obsTime", "ra", "dec")
                ]
                require(row[0] == Path(path).stem, "alias differs")
                w.writerow(row)
    return out.getvalue().encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    args = cli.parse_args()
    raw = convert(args.archive)
    require(
        raw == (Path(__file__).parent / "data/astroos.csv").read_bytes(),
        "derived table differs",
    )
    print("Verified all 124 records and the derived table", sha(raw))
