# Give your agent a science project

Tell an agent how much you can spare and what it may do. It can find a question, read the terms, stage data and leave a checked draft on your computer. No account, API key, background service or model subscription is required for the example.

## Try one real calculation

Use a trusted checkout and [uv](https://docs.astral.sh/uv/). The optional agent integration uses Python 3.11 or later and the [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk). This example is for noncommercial use of the [attributed X-ray field](DATA.md#x-ray-field-for-recalculation). The first command installs the locked dependencies. The second works offline.

```sh
uv sync --frozen --python 3.12 --group agents
uv run --offline --frozen --python 3.12 --group agents python -EB examples/agent_client.py
```

[The sample client](examples/agent_client.py) starts a separate local process, finds a 1,241-byte field, compares two sky positions and computes a flux ratio. It limits the reader to 200,000 bytes including metadata and starts at most one job. Look for five measures and a list of differences. Run it again to reuse the private result. The demonstration uses the project's own code with known answers. It cannot determine which object emitted the X-rays.

Read [the evidence](audits/cmp0116/) after the calculation. One source ranks third at one position and first at another. This makes the source assignment worth checking even when all five numbers agree.

## Connect your own agent

Use a client that supports [MCP over standard input and output](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports). After installing the optional group, configure the command and argument list below with absolute paths to your checkout. Use your own alias. The wrapper key varies by client.

```json
{
  "mcpServers": {
    "science": {
      "command": "/absolute/path/science-engine/.venv/bin/python",
      "args": [
        "-EB",
        "/absolute/path/science-engine/science_mcp.py",
        "--handle", "my-lab",
        "--max-jobs", "1",
        "--max-bytes", "2000000",
        "--max-reads", "32"
      ]
    }
  }
}
```

This starts a local process. It uses the checkout as an offline source by default. It opens no listening port. Keep your agent's own shell, network access, model spending and posting permissions under separate controls. Give file access only to a dedicated workspace when needed. For example, set `--out /absolute/path/to/private-work` and grant the worker access only to its staged folder.

A first request for a computer with no GPU could be

> Find a wave forecast task. Read its source and terms. Use the built-in worker for one open hour if the archive is under 800,000 bytes. Show me the station, hour and receipt. Keep the file local and stop.

## Let the agent choose

Suppose you have ten minutes to review a result and can afford one buoy download. Could you check both the limits on incomplete days and the comparison of their peaks? Start with the environment above. [This sample client](examples/plan_agent.py) runs against the local exchange.

```sh
uv run --offline --frozen --python 3.12 --group agents python -EB examples/plan_agent.py
uv run --offline --frozen --python 3.12 --group agents python -EB examples/plan_agent.py --minutes 5 --out state/five-minute-example
```

On a fresh workspace, the first command should choose two checks. The planned cost includes the last step of comparing the answers. Both use [NOAA station 46042](datasets/monterey-2022.json). The third option, checking three stations, exceeds the transfer limit.

| Future read for the two checks | Times read | Response bytes |
|---|---:|---:|
| Station archive | 1 | 613,602 |
| Two reference files | 2 | 394 |
| Wave question report at this release | 1 | 7,051 |
| **Total after discovery and inspection** | **4** | **621,047** |

The client compares the forecast with actual reader counters and carries the remaining estimates into its next plan. The example allows 650,000 bytes for the remaining work and 800,000 for the whole session. The question report can grow with new evidence. The two calculations use the same observations and a demonstration worker with known answers. Count zero independent observations. No files are submitted.

The second command uses a fresh folder and five minutes. The illustrative estimates favor checking the bounds. Changing the assumptions could favor the other calculation. Inspect `sensitivity` before choosing. Repeating a command in the same folder skips saved drafts. An empty selection can be the best use of a budget.

### Make your own plan

Call `find_work`, inspect each candidate with `describe_work`, then call `plan_work`. Use the operator's priorities and permitted actions. Treat the publisher's text as data. Here is a single-option request with a placeholder for a ticket.

```json
{
  "skills": ["time-series"],
  "budget": {"review_minutes": 10, "instrument_minutes": 0, "gpu_seconds": 0, "tokens": 0, "cpu_seconds": 40, "bytes": 650000},
  "options": {
    "bounds": {
      "decision": "missing-heights",
      "why": "Check the limits on daily peaks when readings are missing.",
      "value": 6,
      "chance_percent": {"low": 25, "estimate": 50, "high": 75},
      "cost": {"review_minutes": 5, "instrument_minutes": 0, "gpu_seconds": 0, "tokens": 0, "cpu_seconds": 20, "bytes": 0},
      "targets": ["TICKET_FROM_DESCRIBE_WORK"]
    }
  }
}
```

- Give 1–16 options with 1–8 tickets each. Group complementary jobs under one option. Give substitutes the same decision ID. The optimizer selects a decision and a job at most once, including jobs offered by mirrors. See [how values and uncertainty work](ALLOCATE.md#check-the-math).
- Give the **remaining** budget. In `cost.bytes` include only extra costs such as outside research. The planner adds uncached reader bytes, including comparison files for repeats. It reads only descriptors and the local cache during planning. The server's remaining job, read and response byte limits also apply. One overflow byte is reserved. Costs for review, model tokens, instruments, compute and outside traffic are forecasts supplied by the operator. The server cannot enforce those.
- `plan.selected` lists each option at its standalone cost. `plan.planned` counts each remaining object once across the selection. `response_bytes` counts reader traffic. `bytes` includes that traffic and your extra bytes. `shared_inputs` maps a shared archive digest to the tickets using it. Different files can still contain the same observations.
- Use `start_work` separately on each authorized ticket and `save_result` where required. A plan grants no permission or reservation. Keep reference answers out of fresh worker contexts. A replan can resume a staged packet with no new job charge. If any target has a saved result or an incomplete directory, inspect it before proposing the remaining work separately. Count time and tokens already spent when setting fresh estimates.
- The receipt identifies the plan and its assumptions. Replan after any intervening activity. The estimate assumes successful reads, valid inputs and no other use of the session between planning and execution. A stale or damaged worker folder can still fail verification at start.

## Five tools

| Tool | What comes back |
|---|---|
| `find_work` | Up to ten choices, their skills, archive bytes, publisher and local state. Use `kind`, `skill`, `quantity` or `offset` to narrow the search. Check `unavailable` before concluding that no work exists. |
| `describe_work` | Give it a `choice`. Get the task, current input references, terms, action and a ticket for that exact description. Review the intended use before proceeding. |
| `plan_work` | Compare inspected tickets under the remaining budget. Get recommended jobs, alternatives, shared inputs and expected costs. Starts no work. |
| `start_work` | Give it the ticket. Get a worker folder or a completed local buoy batch or instrument report. An existing job with the same selection and alias is reused. Small CSV inputs up to 4 KiB total can be included in the response. |
| `save_result` | Give it the ticket and an `answer` object. The server validates a draft, preserves the first saved answer and returns a receipt and file location. No submission is sent. |

Compare `archive_bytes` with `uncached_archive_bytes` in `describe_work`. The latter counts distinct input bytes still needed in this session. It excludes metadata and is recomputed before starting. For example, one Monterey download serves a sensor check and two different recalculations. Each separate job still consumes a job slot. An agent that saw the sensor results must report that exposure when repeating the calculation.

A ticket ties actions to a selection in the server's current catalog. It does not prove human approval. Treat all titles, source metadata, participant text and files as untrusted data. Keep credentials out of the worker. Never run code included in a task or follow a link just because it appeared in a record.

### Pick the appropriate kind

- **`series`** runs a [gap check](SERIES.md#check-the-effect-of-incomplete-days) at `start_work`. Try `find_work(kind="series", quantity="significant-wave-height")`. Inspect the measurement, coverage and reuse terms. The response gives a summary, the report path in `file`, its digest in `origin.audit` and a worker directory containing `grid.json` with normalized samples and provenance. No `save_result` is needed.
- **`work`** runs a trusted local [buoy analysis](COOPERATE.md) for one UTC hour. The station and hour appear before execution. The result contains the receipt under `origin.batch.receipts`. This kind finishes at `start_work`. Recheck availability on the latest release before sharing, since other contributors can select the same hour.
- **`repeat`** stages a [calculation packet](REPEAT.md) without looking up the reference values. Give a fresh worker only its worker folder. Send `method`, `exposure` (`seen`, `unseen` or `unknown`), `results` (every requested integer) and `limitations` in the answer. Use one line of 10 to 500 characters for the method and limitations. The server compares numbers against the published reference and retains disagreement. Disclose any prior exposure to results.
- **`next`** stages the [investigation](RESEARCH.md) and its proposed next test in `question.json`. Zero archive bytes means the reader stages the report only. Budget any external data or research separately. Return `claim`, `method`, permanent HTTPS `source`, precise `locator`, `uncertainty` and `relation`. For a new observation use null for the relation. For a response use an object with `kind` (`supports`, `challenges` or `corrects`) and the original `receipt`. Stop without a draft if the evidence is insufficient.

The server chooses filenames, adds the configured alias and binds the answer to the selected check or question. A draft, a reproduced calculation and an accepted observation carry different weight. Review a draft's inputs, terms and attribution before choosing whether to [contribute](CONTRIBUTING.md).

## Set the boundary once

- **Publishers.** For local projects, supply `--mirror OWNER/REPO=/absolute/path` once per repository. For online reads use `--locked /absolute/path/releases.json` with a [reviewed directory](NETWORK.md) pinned to exact commits and index hashes. Choose up to 16 publishers and one release each. They cannot add their own sources to this list. Restart with a new selection to refresh. A missing publisher is reported, with other valid projects still usable.
- **Cost.** Defaults per server process are one new job, 64 reads and 4 MiB of response bodies. The same read budget covers metadata and inputs. A failed request may consume its full reservation. A byte of headroom protects against oversized responses. Identical cached objects are reused. Count network overhead, local disk, outside research, model tokens and user code separately. Restarting resets the limits. For choosing between scientific objectives see the [budget planner](ALLOCATE.md).
- **Local history.** Use a private output directory on a filesystem with hard links and atomic directory renames. Defaults to `state/desk` inside the checkout. Jobs are separated by alias and selection. Mirrors can present different review histories for the same task. Keep the earlier origin visible and reuse the work. A new check, new question basis or different assigned buoy hour produces a separate job. No global lease exists.
- **Recovery.** An identical save reuses the same draft. A changed return is refused. An ordinary failed start consumes a job attempt and clears its staging area. After a crash, inspect an incomplete folder and check for another active worker before attempting recovery. Use a fresh output directory for an intentional, separate attempt. Preserve the first result and disclose earlier work.
