"""Reproduce the CMP0116 catalog comparison. Use only standard Python 3.10+."""

import argparse
import base64
import csv
import http.client
import io
import json
import math
import re
import struct
import sys
import xml.etree.ElementTree as ET
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlencode, urlsplit

HERE = Path(__file__).resolve().parent
BOUND = "ra BETWEEN 182.61 AND 182.67 AND dec BETWEEN 39.39 AND 39.43"
XMM = "XMMSL3 J121032.3+392421"
TARGET = "2CXO J121033.5+392433"
# Screening scale from XMMSL2 / WISE. No source-specific confidence is implied.
RADIUS = 11.3
XCOLS = "xmmslew_name obsid sourcenum ra dec radec_error ra_b7 dec_b7 radec_b7_error exp_map_b7 flux_b7 flux_b7_error".split()
CCOLS = "name ra dec err_ellipse_r0 err_ellipse_r1 err_ellipse_ang extent_flag flux_aper_b flux_aper_lolim_b flux_aper_hilim_b".split()
QUERIES = {
    "xmm.xml": (
        "heasarc.gsfc.nasa.gov",
        "/xamin/vo/tap/sync",
        "SELECT " + ",".join(XCOLS) + " FROM xmmslewcln WHERE " + BOUND,
    ),
    "chandra.xml": (
        "cda.cfa.harvard.edu",
        "/csc21tap/sync",
        "SELECT "
        + ",".join("m." + c for c in CCOLS)
        + " FROM csc21.master_source m WHERE "
        + BOUND,
    ),
}
LIMIT = 256 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def download(host, path):
    # CSC returns a temporary job URL. Only follow that job and its result.
    for attempt in range(3):
        conn = http.client.HTTPSConnection(host, timeout=25)
        try:
            conn.request(
                "GET", path, headers={"User-Agent": "ScienceEngine-CMP0116/1.0"}
            )
            response = conn.getresponse()
            if response.status == 303 and attempt < 2 and host == "cda.cfa.harvard.edu":
                redirect = re.fullmatch(
                    r"https://cda\.cfa\.harvard\.edu(/csc21tap/sync/[a-zA-Z0-9_-]+)"
                    if not attempt
                    else re.escape("https://" + host)
                    + "("
                    + re.escape(path)
                    + "/results/result)",
                    response.getheader("Location", ""),
                )
                require(redirect, "unexpected CSC job URL")
                path = redirect[1]
                continue
            require(response.status == 200, f"{host} returned HTTP {response.status}")
            data = response.read(LIMIT + 1)
            require(0 < len(data) <= LIMIT, "unexpected archive response size")
            return data
        finally:
            conn.close()


def candidate(csv_bytes):
    info = json.loads((HERE.parents[1] / "datasets/xray.json").read_bytes())
    require(sha256(csv_bytes).hexdigest() == info["sha256"], "candidate list changed")
    rows = [
        row
        for row in csv.DictReader(io.StringIO(csv_bytes.decode()))
        if row["catalog_id"] == "CMP0116"
    ]
    require(
        len(rows) == 1 and XMM in rows[0]["remarks"] and TARGET in rows[0]["remarks"],
        "unexpected candidate pair",
    )
    ratio = re.search(r"ratio=([0-9.]+)x", rows[0]["remarks"])
    require(ratio, "missing published ratio")
    return info["sha256"], float(ratio[1])


def fetch(folder):
    require(not folder.exists(), "choose a new directory for the archive responses")
    info = json.loads((HERE.parents[1] / "datasets/xray.json").read_bytes())
    source = urlsplit(info["url"])
    require(
        source.hostname == "raw.githubusercontent.com"
        and re.fullmatch(
            "/seankd3/astro-discoveries/[0-9a-f]{40}/gold_samples/xray_swings_gold_verified.csv",
            source.path,
        ),
        "unexpected source",
    )
    files = {"astro.csv": download("raw.githubusercontent.com", source.path)}
    candidate(files["astro.csv"])
    for filename, (host, path, query) in QUERIES.items():
        files[filename] = download(
            host,
            path
            + "?"
            + urlencode(
                dict(REQUEST="doQuery", LANG="ADQL", QUERY=query, FORMAT="votable")
            ),
        )
    folder.mkdir(parents=True)
    for name, raw in files.items():
        with (folder / name).open("xb") as out:
            out.write(raw)


def table(raw, cols, types, units):
    require(len(raw) <= LIMIT and b"<!DOCTYPE" not in raw, "invalid archive response")
    doc = ET.fromstring(raw)
    status = [
        el.get("value")
        for el in doc.findall(".//{*}INFO")
        if el.get("name") == "QUERY_STATUS"
    ]
    require(
        status and all(v == "OK" for v in status), "missing, partial or failed query"
    )
    (tab,) = doc.findall(".//{*}TABLE")
    fields = tab.findall("{*}FIELD")
    for key, expected in (("name", cols), ("datatype", types), ("unit", units)):
        require([e.get(key) for e in fields] == expected, "changed VOTable " + key)
    return tab.find("{*}DATA")


def xmm_rows(raw):
    data = table(
        raw,
        XCOLS,
        ["char", "char", "short"] + ["double"] * 9,
        [None] * 3 + ["deg", "deg", "arcsec"] * 2 + ["s", "erg/cm^2/s", "erg/cm^2/s"],
    )
    (stream,) = data.findall("{*}BINARY/{*}STREAM")
    require(stream.get("encoding") == "base64", "unexpected XMM encoding")
    blob = base64.b64decode("".join(stream.text.split()), validate=True)
    buf = io.BytesIO(blob)

    def string():
        (n,) = struct.unpack(">i", buf.read(4))
        require(0 < n <= 100, "invalid archive string length")
        return buf.read(n).decode("ascii")

    rows = []
    while buf.tell() < len(blob):
        values = [string(), string(), *struct.unpack(">h9d", buf.read(74))]
        require(all(math.isfinite(v) for v in values[2:]), "nonfinite XMM measurement")
        rows.append(dict(zip(XCOLS, values, strict=True)))
    return sorted(rows, key=lambda r: (r["obsid"], r["sourcenum"]))


def chandra_rows(raw):
    data = table(
        raw,
        CCOLS,
        ["char"] + ["double"] * 5 + ["boolean"] + ["double"] * 3,
        [None, "deg", "deg", "arcsec", "arcsec", "deg", None] + ["erg/s/cm**2"] * 3,
    )
    rows = []
    for tr in data.findall("{*}TABLEDATA/{*}TR"):
        row = dict(zip(CCOLS, [td.text for td in tr.findall("{*}TD")], strict=True))
        for key in CCOLS[1:]:
            if key == "extent_flag":
                require(row[key] in ("T", "F", None), "unexpected extent flag")
            elif row[key] is not None or not key.startswith("flux_"):
                row[key] = float(row[key])
                require(math.isfinite(row[key]), "nonfinite CSC measurement")
        rows.append(row)
    require(len({r["name"] for r in rows}) == len(rows), "duplicate CSC entry")
    return sorted(rows, key=lambda r: r["name"])


def separation(ra, dec, other_ra, other_dec):
    """Haversine distance in arcseconds."""
    a, b, c, d = map(math.radians, (ra, dec, other_ra, other_dec))
    h = (
        math.sin((b - d) / 2) ** 2
        + math.cos(b) * math.cos(d) * math.sin((a - c) / 2) ** 2
    )
    return 7200 * math.degrees(math.asin(math.sqrt(min(1, h))))


def rank(x, stars, suffix):
    offsets = sorted(
        (separation(x["ra" + suffix], x["dec" + suffix], s["ra"], s["dec"]), s["name"])
        for s in stars
    )
    return [
        dict(name=name, arcsec=round(dist, 4), inside=dist <= RADIUS)
        for dist, name in offsets
        if dist <= RADIUS or name == TARGET
    ]


def analyze(slews, stars):
    (target,) = [s for s in stars if s["name"] == TARGET]
    require(target["flux_aper_b"] and target["flux_aper_b"] > 0, "missing target flux")
    observations = {}
    for row in slews:
        if row["xmmslew_name"] != XMM:
            continue
        obs = row["obsid"]
        require(obs not in observations, "duplicate XMM observation")
        observations[obs] = dict(
            source_number=row["sourcenum"],
            hard_over_broad=round(row["flux_b7"] / target["flux_aper_b"], 3),
            position_stat_arcsec=round(row["radec_error"], 4),
            hard_position_stat_arcsec=round(row["radec_b7_error"], 4),
            hard_exposure_s=row["exp_map_b7"],
            position=rank(row, stars, ""),
            hard_position=rank(row, stars, "_b7"),
        )
    require(observations, "missing slew designation")
    fingerprint = sha256(
        json.dumps(
            [slews, stars], sort_keys=True, allow_nan=False, separators=(",", ":")
        ).encode()
    ).hexdigest()
    return dict(
        xmm_count=len(slews),
        csc_count=len(stars),
        radius_arcsec=RADIUS,
        rows_sha256=fingerprint,
        observations=observations,
    )


def compute(folder):
    def read(name):
        with (folder / name).open("rb") as f:
            return f.read(LIMIT + 1)

    pin, reported = candidate(read("astro.csv"))
    result = analyze(xmm_rows(read("xmm.xml")), chandra_rows(read("chandra.xml")))
    return dict(astro_sha256=pin, reported_ratio=reported, **result)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument(
        "--fetch",
        action="store_true",
        help="read public archives into a new local directory first",
    )
    args = cli.parse_args()
    if args.fetch:
        fetch(args.directory)
    result = compute(args.directory)
    print(json.dumps(result, indent=2, sort_keys=True))
    require(
        result == json.loads((HERE / "result.json").read_bytes()),
        "archive rows or results differ from the published check",
    )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        TypeError,
        OSError,
        KeyError,
        struct.error,
        ET.ParseError,
        http.client.HTTPException,
    ) as error:
        sys.exit(str(error))
