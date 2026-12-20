"""Offline sizing exercise. Uses two published Git revisions. Does not score open work."""

import json
import subprocess
from hashlib import sha256
from pathlib import Path

BASE = "d3ac74c9d95cff9851615be86413f271663d4756"
AFTER = "fa96f773771aa551e7c33c748abbdfa5100d02b5"


def read(revision, path):
    return subprocess.check_output(
        ["git", "show", revision + ":public/v1/" + path],
        cwd=Path(__file__).resolve().parents[1],
    )


def digest(value):
    return sha256(
        (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    ).hexdigest()


def picks(study, remaining, agents, offset=0):
    # Reproduce the worker's stable per-alias first choice for a single open hour.
    return len(
        {
            min(
                remaining,
                key=lambda task: digest([study, "agent-" + str(i + offset), task]),
            )
            for i in range(agents)
        }
    )


def main():
    key = "wave-2024"
    path = f"work/{key}/report.json"
    before = read(BASE, path)
    after = read(AFTER, path)
    report = json.loads(after)
    spec = report["manifest"]
    assert (
        report["manifest"] == json.loads(before)["manifest"]
        and not json.loads(before)["results"]
    )
    rows = report["results"]
    ref = spec["plan"]["reference"]
    assert all(task.startswith(ref + ".") for task in rows)
    hours = len(rows)
    index = read(AFTER, "index.json")
    remaining = json.loads(index)["work"][key]["open"]
    n = len(remaining)
    starting_read = (
        len(read(BASE, "index.json"))
        + len(read(BASE, "datasets.json"))
        + len(before)
        + spec["archives"][ref]["bytes"]
    )
    cohorts = [picks(digest(spec), remaining, n, n * i) for i in range(100)]
    metadata = len(index) + len(read(AFTER, "datasets.json")) + len(after)
    single_station = [
        spec["archives"][name]["bytes"] + metadata
        for name in sorted({task.split(".")[0] for task in remaining})
    ]
    output = dict(
        measured=dict(
            base=BASE,
            after=AFTER,
            reference=ref,
            archive_bytes=spec["archives"][ref]["bytes"],
            reference_payload_bytes=starting_read,
            reference_hours=hours,
            open_hours=n,
            claimed_loop_cpu_us=sum(row["entry"]["cpu_us"] for row in rows.values()),
            report_before=len(before),
            report_after=len(after),
            index_bytes=len(index),
        ),
        scenarios=dict(
            two_full_station_batches_bytes=sum(single_station),
            forty_eight_cold_individual_tasks_bytes=sum(single_station) * 24,
            hundred_cohorts_of_48=dict(
                minimum=min(cohorts),
                mean=sum(cohorts) / len(cohorts),
                maximum=max(cohorts),
            ),
            separate_reference_payloads_same_snapshot=hours * starting_read,
            marginal_report_bytes_per_task=(len(after) - len(before)) / hours,
            one_million_equal_rows_bytes=round(
                (len(after) - len(before)) / hours * 10**6
            ),
            simultaneous_individual_picks=[
                dict(
                    agents=k,
                    first_available_unique=1,
                    actual_alias_order_unique=picks(digest(spec), remaining, k),
                    independent_uniform_expected_unique=round(
                        n * (1 - (1 - 1 / n) ** k), 2
                    ),
                    ideal_exclusive_assignment=min(k, n),
                )
                for k in (8, 24, 48, 96)
            ],
            daily_million=dict(
                mean_arrivals_s=round(10**6 / 86400, 2),
                one_percent_reviewed_at_3_minutes_hours=10**6 * 0.01 * 3 / 60,
                review_backlog_per_day_with_10_people_4h=10**6 * 0.01 - 10 * 4 * 60 / 3,
            ),
        ),
    )
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
