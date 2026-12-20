"""Offline end-to-end sample agent. Uses the project's demonstration method."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from recalculate import solve

ROOT = Path(__file__).resolve().parents[1]


async def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=ROOT / "state" / "desk")
    args = cli.parse_args()
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-EB",
            str(ROOT / "science_mcp.py"),
            "--out",
            str(args.out.resolve()),
            "--handle",
            "example-agent",
            "--max-jobs",
            "1",
            "--max-bytes",
            "200000",
        ],
    )
    async with Client(params) as client:

        async def call(name, **arguments):
            reply = await client.call_tool(name, arguments)
            if reply.is_error:
                raise ValueError(str(reply.content)[:500])
            return reply.structured_content

        choices = await call("find_work", kind="repeat", skill="catalog-analysis")
        (field,) = [row for row in choices["items"] if row["id"] == "xray-field"]
        task = await call("describe_work", choice=field["choice"])
        # This example is for a noncommercial replay of this one acknowledged field only.
        if (
            task["selection"]
            != "fc2497d7c385379b0148a622c7a6fe0fb62eb2fee1138009d07486d94d5d11e5"
        ):
            raise ValueError(
                "The example changed. Inspect the data and terms before use."
            )
        ticket = task["ticket"]
        staged = await call("start_work", ticket=ticket)
        folder = Path(staged["worker"])
        answer = solve(folder)
        if answer.pop("check") != task["selection"]:
            raise ValueError("wrong packet")
        answer["limitations"] = (
            "Offline example using project code and known reference values. Same observations."
        )
        result = await call("save_result", ticket=ticket, answer=answer)
        preview = await call(
            "prepare_contribution", ticket=ticket, receipt=result["receipt"]
        )
        print(
            json.dumps(
                dict(
                    source_credit=task["sources"]["cmp-field"]["attribution"],
                    receipt=result["receipt"],
                    reused=staged["reused"],
                    preview=preview["file"],
                    file=result["file"],
                    status=result["status"],
                    measures=result["comparison"]["measures"],
                    differences=result["comparison"]["differences"],
                    bytes_left=result["bytes_left"],
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
