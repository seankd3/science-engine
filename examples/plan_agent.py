"""Plan, run and reconcile two related NOAA checks with a single MCP session."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from recalculate import solve

ROOT = Path(__file__).resolve().parents[1]
# These exact calculation packets use public NOAA buoy data.
CHECKS = {
    "monterey-gaps": (
        "5c071c53722976781f53ff4d1bd27fb3710d4638f3f8f3cc6fc556ac8ec5c431",
        "Check how many days have a known verdict despite incomplete readings.",
        6,
    ),
    "monterey-matched": (
        "5db0459d85c01706256fd17bd0b0233f4f61e404964839a45a01ea79b0c9eb54",
        "Check the sensitivity of the observed difference to the choice of months.",
        4,
    ),
    "three-buoys": (
        "c0aed245822d6d9911423229cda922bbae343e4bfb305d30f89b689dd0bfd21b",
        "Check whether the fixed schedule transferred across three stations.",
        9,
    ),
}
COST = dict(
    review_minutes=5,
    instrument_minutes=0,
    gpu_seconds=0,
    tokens=0,
    cpu_seconds=20,
    bytes=0,
)


async def run(args):
    server = [
        "-EB",
        str(ROOT / "science_mcp.py"),
        "--handle",
        "budget-agent",
        "--max-jobs",
        "2",
        "--max-bytes",
        "800000",
        "--out",
        str(args.out.resolve()),
    ]
    if args.locked:
        server.extend(["--locked", str(args.locked.resolve())])
    params = StdioServerParameters(command=sys.executable, args=server)
    async with Client(params, read_timeout_seconds=90) as agent:

        async def call(name, **kwargs):
            reply = await agent.call_tool(name, kwargs)
            if reply.is_error:
                raise ValueError(str(reply.content)[:300])
            return reply.structured_content

        options = {}
        tasks = {}
        offset = 0
        while offset is not None:
            page = await call(
                "find_work", kind="repeat", skill="time-series", offset=offset
            )
            for row in page["items"]:
                name = row["id"]
                if row["project"] != "seankd3/science-engine" or name not in CHECKS:
                    continue
                task = await call("describe_work", choice=row["choice"])
                pin, why, value = CHECKS[name]
                if task["selection"] != pin or name in tasks:
                    raise ValueError("Review the changed packet and terms before use.")
                tasks[name] = task
                # Values and chances illustrate this operator's priorities only.
                options[name] = dict(
                    decision=name,
                    why=why,
                    value=value,
                    chance_percent=dict(low=25, estimate=50, high=75),
                    cost=COST,
                    targets=[task["ticket"]],
                )
            offset = page["next_offset"]
        if tasks.keys() != CHECKS.keys():
            raise ValueError("Missing demonstration checks")
        request = dict(
            budget=dict(
                COST, bytes=650000, review_minutes=args.minutes, cpu_seconds=40
            ),
            skills=["time-series"],
            options=options,
        )
        forecast = await call("plan_work", **request)
        plan = forecast["plan"]
        returns = {}
        for name, choice in plan["selected"].items():
            task = tasks[name]
            ticket = task["ticket"]
            if [t["ticket"] for t in choice["targets"]] != [ticket]:
                raise ValueError("unexpected plan target")
            staged = await call("start_work", ticket=ticket)
            answer = solve(Path(staged["worker"]))
            if answer.pop("check") != task["selection"]:
                raise ValueError("packet changed")
            answer["limitations"] = (
                "Example worker with prior exposure to published answers. Same observations."
            )
            result = await call("save_result", ticket=ticket, answer=answer)
            returns[name] = dict(
                receipt=result["receipt"],
                file=result["file"],
                measures=result["comparison"]["measures"],
                differences=result["comparison"]["differences"],
            )
        report = await call("report_plan", plan_receipt=forecast["receipt"])
        # Keep the promised review/compute allowance for the work we just chose.
        # The server independently tracks its response bytes, reads and job slots.
        request["budget"] = {k: plan["remaining"][k] for k in request["budget"]}
        after = await call("plan_work", **request)
        actual = {
            k: forecast[k + "_left"] - after[k + "_left"]
            for k in ("jobs", "reads", "bytes")
        }
        predicted = dict(
            jobs=plan["planned"]["jobs"],
            reads=plan["planned"]["reads"],
            bytes=plan["planned"]["response_bytes"],
        )
        if actual != predicted or report["observed"] != dict(
            jobs=actual["jobs"], reads=actual["reads"], response_bytes=actual["bytes"]
        ):
            raise ValueError(f"usage differed from plan {actual} vs {predicted}")
        return dict(
            progress=report,
            plan_receipt=forecast["receipt"],
            selected=list(plan["selected"]),
            skipped=plan["skipped"],
            discovery_bytes=800000 - forecast["bytes_left"],
            predicted=predicted,
            actual=actual,
            shared_inputs=len(plan["shared_inputs"]),
            sensitivity=plan["sensitivity"],
            returns=returns,
            remaining_budget=request["budget"],
            remaining_choices=list(after["plan"]["selected"]),
            source="NOAA National Weather Service, National Data Buoy Center, 2022.",
            scope="Local demonstration using known results. No independent observations or submissions.",
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--minutes", type=int, default=10)
    cli.add_argument("--out", type=Path, default=ROOT / "state" / "desk")
    cli.add_argument("--locked", type=Path)
    print(json.dumps(asyncio.run(run(cli.parse_args())), indent=2, sort_keys=True))
