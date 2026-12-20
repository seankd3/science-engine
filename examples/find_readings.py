"""Discover and reconstruct the Monterey request through the local agent server."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "seankd3/science-engine"
SERIES = "4408c1f69f81a71a3bb466065a6b2d8345035e256a6390b80caf612f841c79fb"
TEST = "bde47c8ec6368aecf6c45747b2534062ee265002ac35d2a3d8b92ceef618bd12"
REQUEST = "e32c7c3d7384d28228b5ca6ab2e27baf051be3b1101b8c7ff73b48a0b687eb15"


async def run(out, aim):
    args = [
        "-EB",
        str(ROOT / "science_mcp.py"),
        "--out",
        str(out.resolve()),
        "--handle",
        "request-example",
        "--max-jobs",
        "1",
        "--max-bytes",
        "800000",
    ]
    async with Client(
        StdioServerParameters(command=sys.executable, args=args),
        read_timeout_seconds=60,
    ) as agent:

        async def call(tool, **kw):
            reply = await agent.call_tool(tool, kw)
            if reply.is_error:
                raise ValueError("measurement lookup failed")
            return reply.structured_content

        async def choose(kind, name, pin):
            rows = await call(
                "find_work",
                kind=kind,
                instrument="NDBC station 46042",
                quantity="significant-wave-height",
            )
            matches = [
                row
                for row in rows["items"]
                if row["project"] == PROJECT and row["id"] == name
            ]
            if rows["unavailable"] or len(matches) != 1:
                raise ValueError(
                    "original task unavailable, inspect the current project"
                )
            task = await call("describe_work", choice=matches[0]["choice"])
            if task["selection"] != pin:
                raise ValueError("selection changed, inspect before reading")
            return task

        request = await choose("next", "wave-peaks", TEST)
        if request["measurement_request"] != REQUEST:
            raise ValueError("measurement request changed, recheck its scope")
        rule = request["measurements"]["rule"]
        if rule["series"] != SERIES:
            raise ValueError("unexpected source")
        limits = request["decision_limits"]
        shortfall = {
            "inspect": 0,
            "establish": limits["extra_hits_beyond_request"],
            "rule-out": limits["extra_misses_beyond_request"],
        }[aim]
        if shortfall:
            print(
                json.dumps(
                    dict(
                        action="defer",
                        aim=aim,
                        reason="Even complete coverage would need more evidence.",
                        additional_blocks_needed=shortfall,
                        baseline_bytes_skipped=request["baseline_bytes"],
                        decision_limits=limits,
                        jobs_left=request["jobs_left"],
                        bytes_left=request["bytes_left"],
                    ),
                    indent=2,
                )
            )
            return
        baseline = await choose("series", rule["dataset"], SERIES)
        await call("start_work", ticket=baseline["ticket"])
        result = await call(
            "match_readings",
            ticket=request["ticket"],
            baseline=baseline["ticket"],
            logs=[],
        )
        print(
            json.dumps(
                dict(
                    source=baseline["sources"][rule["dataset"]]["attribution"],
                    requested=request["measurements"]["targets"],
                    decision_limits=limits,
                    **result,
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=ROOT / "state" / "find-readings")
    cli.add_argument(
        "--aim", choices=["inspect", "establish", "rule-out"], default="inspect"
    )
    args = cli.parse_args()
    asyncio.run(run(args.out, args.aim))
