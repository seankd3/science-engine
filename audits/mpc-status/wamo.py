"""Ask the Minor Planet Center what it has done with each AstroOS track.

Run from the checkout: python3 -ISB audits/mpc-status/wamo.py --out FILE [--against OLD].
Read-only. Sends the public track aliases, at most 25 per request, to the MPC's
public WAMO lookup and keeps only identifiers and status codes.
"""

import argparse
import csv
import hashlib
import json
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL = "https://data.minorplanetcenter.net/api/wamo"
SOURCE = ROOT / "data/astroos.csv"
# The pinned table comes from filings made 1-4 December 2026. Later filings of the
# same track are outside it and left out, so each kept observation is one CSV row.
FILED_BEFORE = "2026-12-05"
# Status codes this audit has seen. Any other code fails rather than being guessed.
MEANING = {
    "W": "waiting in the MPC processing queue",
    "M": "flagged as a near-duplicate of measurements the MPC already held",
    "D": "deleted by the MPC",
}


def rows(raw):
    return Counter(
        f"{r['case']} {r['station']}" for r in csv.DictReader(raw.decode().splitlines())
    )


def tracks(raw):
    return sorted(rows(raw))


def ask(keys):
    request = urllib.request.Request(
        URL,
        data=json.dumps(keys).encode(),
        method="GET",
        headers={"Content-Type": "application/json", "User-Agent": "science-engine"},
    )
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.loads(reply.read(4_000_000))


def summarize(counts, replies):
    keys = sorted(counts)
    found = {}
    for reply in replies:
        assert not reply.get("not_found"), reply.get("not_found")
        for item in reply["found"]:
            found.update(item)
    assert sorted(found) == keys, "every track must come back exactly once"
    out = {}
    for key in keys:
        kept = [o for o in found[key] if o["submission_id"] < FILED_BEFORE]
        obs = sorted((o["obsid"], o["status"]) for o in kept)
        assert len(obs) == counts[key], f"{key}: MPC holds a different number of rows"
        codes = Counter(s for _, s in obs)
        assert codes.keys() <= MEANING.keys(), f"unknown status {codes} for {key}"
        out[key] = dict(
            statuses=dict(sorted(codes.items())),
            submissions=sorted({o["submission_id"] for o in kept}),
            observations=obs,
        )
    return out


def changes(old, new):
    keys = sorted(old.keys() | new.keys())
    return {
        k: dict(before=old.get(k, {}).get("statuses"), after=new.get(k, {}).get("statuses"))
        for k in keys
        if old.get(k, {}).get("statuses") != new.get(k, {}).get("statuses")
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--against", type=Path, help="Earlier snapshot to compare with.")
    args = p.parse_args()
    raw = SOURCE.read_bytes()
    counts = rows(raw)
    keys = sorted(counts)
    asked = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    replies = [ask(keys[i : i + 25]) for i in range(0, len(keys), 25)]
    status = summarize(counts, replies)
    totals = Counter()
    for row in status.values():
        totals.update(row["statuses"])
    by_track = Counter("+".join(row["statuses"]) for row in status.values())
    snapshot = dict(
        asked_utc=asked,
        source=URL,
        input_sha256=hashlib.sha256(raw).hexdigest(),
        filed_before=FILED_BEFORE,
        meaning=MEANING,
        observations=dict(sorted(totals.items())),
        tracks_by_status=dict(sorted(by_track.items())),
        decided={k: v["statuses"] for k, v in status.items() if set(v["statuses"]) != {"W"}},
        tracks=status,
    )
    args.out.write_text(json.dumps(snapshot, indent=1, sort_keys=True) + "\n")
    report = {k: snapshot[k] for k in ("asked_utc", "observations", "tracks_by_status", "decided")}
    if args.against:
        report["changed"] = changes(json.loads(args.against.read_bytes())["tracks"], status)
    print(json.dumps(report, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
