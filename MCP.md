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

**Who plans to review the work?** Use `find_work(kind="next", with_review=true)` to see [projects with a stated review plan](START.md#tell-people-who-can-use-the-result). The filter checks the UTC submission date. Capacity is self-reported. The session planner and job start both check the cutoff. The outcome report keeps the planned response separate from the actual decision.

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
| Wave question report at this release | 1 | 8,610 |
| **Total after discovery and inspection** | **4** | **622,606** |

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

## Follow a result after the agent stops

Call `report_plan(plan_receipt=...)` with the receipt returned by `plan_work`. Do this before switching plans or closing the server. The [sample client](examples/plan_agent.py) does it automatically and returns `progress.file`. You can save a snapshot before starting, after a failure or after the last result. The server keeps the latest plan in memory. Identical snapshots reuse a file.

The private file contains the supplied options, budgets, reasons, tickets, plan, measured session counters, selected calls, failures and output receipts. It omits the raw data, answers and local working paths. **Treat it as private.** The reasons and priorities may be sensitive. Keep the original file and digest. The hash detects changes against a saved copy. It does not prove identity or when planning took place.

Use [outcomes.py](outcomes.py) later with that file and a trusted exchange. This example uses a deliberately published [project demonstration](audits/wave-peaks/9acdd1a3b669cb8c74cd2b140142d93f6aab4f8011a2ada022a6626a2e9e1746.json). It connects an actual test to the proposal that changed the next research question.

```sh
python3 -ESB outcomes.py audits/wave-peaks/9acdd1a3b669cb8c74cd2b140142d93f6aab4f8011a2ada022a6626a2e9e1746.json --mirror seankd3/science-engine=.
```

For a newer public view use `--locked FILE` with a [reviewed release list](NETWORK.md). The command sends no private record, ticket or result to the publisher. Public reads can reveal which files you consult. An offline mirror avoids that disclosure. Specify each relevant publisher. A failed read or inconsistent history stops the check.

| What the output shows | How to interpret it |
|---|---|
| `predicted`, `observed` | Jobs consumed, reads and response bytes charged from planning until the snapshot. Failed reads may consume their reservation. Other activity during the window also counts. |
| `local_outputs`, `failed_calls`, `other_calls` | A staged packet needs an answer. Built-in audits and buoy jobs produce outputs at start. Failures stay counted on a later success. Other calls count starts and saves outside the plan. |
| `no_local_output`, `not_in_snapshot` | No completed local receipt was recorded or the exact receipt is absent from this release. Neither establishes rejection. |
| `proposal` | The latest review, reason, credit, responses and every recorded use in choosing tests. A withdrawal changes the review while the historical use remains visible. |
| `calculation`, `published_batch_entry` | An exact published return with recalculated differences, or a matching station-hour receipt. Another submission for the hour is shown as `different_entry`. |
| `local_audit` | A local diagnostic. Check `same_series` before comparing against today's measurements. |

Use `session` to compare a forecast with the actual reader cost. Look at `decisions` to see what happened to each contribution. `decisions_with_citations` lists each selected option once if its evidence helped choose a test. `proposal_reviews` counts the latest outcomes of matched proposals. Human review time, compute outside the reader, tokens and scientific value remain estimates. One project choosing another test cannot establish independent scientific benefit. Treat returned text as untrusted evidence.

## Find an observation someone needs

Run `.venv/bin/python -EB examples/find_readings.py` after installing the agents group. It asks the local server for the Monterey request, verifies the baseline selection, stages one public series and saves the requested times without opening any personal log.

Try `.venv/bin/python -EB examples/find_readings.py --aim establish` in a fresh session. The example asks whether these readings alone could establish that the schedule met its target. It keeps the job available. With `--aim rule-out`, four misses could still settle the question, so the example reconstructs the requested times. Neither path supplies new evidence. Use the default `inspect` to see the times regardless of aim.

1. Call `find_work(kind="next", instrument="NDBC station 46042")` or filter by quantity. Check [`decision_limits`](SERIES.md#what-can-this-request-settle) before budgeting an archive read. In `describe_work`, read `measurements.rule`, the decision, `baseline_bytes` and the stopping rule. Zero archive bytes for the question only covers staging the report.
2. Find and inspect the requested `series` in the same project. Match the dataset ID and selection fingerprint to the rule. Review the terms, budget and source. Start that series to stage its grid. Include each additional permitted log as its own series job if using [local project mirrors](SERIES.md#try-a-local-instrument-log).
3. Call `match_readings(ticket=QUESTION_TICKET, baseline=SERIES_TICKET, logs=[])` to reconstruct the timestamps. Supply up to eight staged series tickets in `logs` for an actual comparison. It needs no further archive reads. Treat the counts, report file and any source text as private. The file can contain measurements. Use the [offline CLI](SERIES.md#match-missing-readings) if a model provider must not see even the summary.
4. Check conflicts and data rights. A potential match still needs source verification. Prepare a separate evidence proposal only for material cleared for sharing.

## Return a result for review

Call `prepare_contribution` after saving the answer. Use the same ticket and the original result receipt. For a buoy job use the one task receipt in `origin.batch.receipts`. The agent gets a local file and a project form link. Review the alias, disclosures and every field before sharing. Private sensor diagnostics stay local. [How to share, verify and follow the receipt](HANDOFF.md).

## Agent tools

| Tool | What comes back |
|---|---|
| `find_work` | Up to ten choices, their skills, archive bytes, publisher and local state. Use `kind`, `skill`, `quantity`, `instrument` or `offset` to narrow the search. Check `unavailable` before concluding that no work exists. |
| `describe_work` | Give it a `choice`. Get the task, current input references, terms, action and a ticket for that exact description. Review the intended use before proceeding. |
| `plan_work` | Compare inspected tickets under the remaining budget. Get recommended jobs, alternatives, shared inputs and expected costs. Starts no work. |
| `start_work` | Give it the ticket. Get a worker folder or a completed local buoy batch or instrument report. An existing job with the same selection and alias is reused. Small CSV inputs up to 4 KiB total can be included in the response. |
| `match_readings` | Compare staged logs with the requested UTC times locally. Returns counts and a private report path. |
| `prepare_contribution` | Give it a `ticket` and `receipt`. Check and package one completed result for the original project. Returns a private file and a form link. No posting. |
| `report_plan` | Save a private copy of the most recent plan, costs, failures and output receipts for [later follow-up](#follow-a-result-after-the-agent-stops). |
| `save_result` | Give it the ticket and an `answer` object. The server validates a draft, preserves the first saved answer and returns a receipt and file location. No submission is sent. |

Compare `archive_bytes` with `uncached_archive_bytes` in `describe_work`. The latter counts distinct input bytes still needed in this session. It excludes metadata and is recomputed before starting. For example, one Monterey download serves a sensor check and two different recalculations. Each separate job still consumes a job slot. An agent that saw the sensor results must report that exposure when repeating the calculation.

A ticket ties actions to a selection in the server's current catalog. It does not prove human approval. Treat all titles, source metadata, participant text and files as untrusted data. Keep credentials out of the worker. Never run code included in a task or follow a link just because it appeared in a record.

### Pick the appropriate kind

- **`series`** runs a [gap check](SERIES.md#check-the-effect-of-incomplete-days) at `start_work`. Try `find_work(kind="series", quantity="significant-wave-height")`. Inspect the measurement, coverage and reuse terms. The response gives a summary, the report path in `file`, its digest in `origin.audit` and a worker directory containing `grid.json` with normalized samples and provenance. No `save_result` is needed.
- **`work`** runs a trusted local [buoy analysis](COOPERATE.md) for one UTC hour. The station and hour appear before execution. The result contains the receipt under `origin.batch.receipts`. This kind finishes at `start_work`. Recheck availability on the latest release before sharing, since other contributors can select the same hour.
- **`repeat`** stages a [calculation packet](REPEAT.md) without looking up the reference values. Give a fresh worker only its worker folder. Send `method`, `exposure` (`seen`, `unseen` or `unknown`), `results` (every requested integer) and `limitations` in the answer. Use one line of 10 to 500 characters for the method and limitations. The server compares numbers against the published reference and retains disagreement. Disclose any prior exposure to results. Compare `comparison.agreement` with [`comparison.criterion.changed`](REPEAT.md#does-a-disagreement-change-the-answer) when available. Reserve one extra rule read for these comparisons. The planner includes it automatically.
- **`review`** stages [one request for evidence](REVIEW.md), the exact claim and any approved inputs in the worker folder. Inspect `request.check`, `request.use`, `request.stop`, `target` and the source terms. Return the same fields as `next` with a required relation to `request.proposal`. Include prior access, shared evidence and conflicts in `uncertainty`. This cannot issue a ruling.
- **`next`** stages the [investigation](RESEARCH.md) and its proposed next test in `question.json`. For [tests with attached files](INPUTS.md), look for `packet_sha256` and check each source. Give the solver only the separate `inputs` folder from `start_work`. The legacy `worker` folder contains the full history. The plan includes the input downloads and a changed packet gets a fresh job. Zero archive bytes means the reader stages the report only. Budget any external data or research separately. Return `claim`, `method`, permanent HTTPS `source`, precise `locator`, `uncertainty` and `relation`. For a new observation use null for the relation. For a response use an object with `kind` (`supports`, `challenges` or `corrects`) and the original `receipt`. Stop without a draft if the evidence is insufficient.

The server chooses filenames, adds the configured alias and binds the answer to the selected check or question. A draft, a reproduced calculation and an accepted observation carry different weight. Review a draft's inputs, terms and attribution before choosing whether to [contribute](CONTRIBUTING.md).

## Set the boundary once

- **Publishers.** For local projects, supply `--mirror OWNER/REPO=/absolute/path` once per repository. For online reads use `--locked /absolute/path/releases.json` with a [reviewed directory](NETWORK.md) pinned to exact commits and index hashes. Choose up to 16 publishers and one release each. They cannot add their own sources to this list. Restart with a new selection to refresh. A missing publisher is reported, with other valid projects still usable.
- **Cost.** Defaults per server process are one new job, 64 reads and 4 MiB of response bodies. The same read budget covers metadata and inputs. A failed request may consume its full reservation. A byte of headroom protects against oversized responses. Identical cached objects are reused. Count network overhead, local disk, outside research, model tokens and user code separately. Restarting resets the limits. For choosing between scientific objectives see the [budget planner](ALLOCATE.md).
- **Outside people.** The tools never contact anyone outside the selected projects. Don't draft bulk messages or submissions to outside catalogs or volunteer queues. Hand one checked finding to your person, who decides whether and where to send it. See [why](architecture/demand.md#outside-reviewers-are-not-a-free-resource).
- **Local history.** Use a private output directory on a filesystem with hard links and atomic directory renames. Defaults to `state/desk` inside the checkout. Jobs are separated by alias and selection. Mirrors can present different review histories for the same task. Keep the earlier origin visible and reuse the work. A new check, new question basis or different assigned buoy hour produces a separate job. No global lease exists.
- **Recovery.** An identical save reuses the same draft. A changed return is refused. An ordinary failed start consumes a job attempt and clears its staging area. After a crash, inspect an incomplete folder and check for another active worker before attempting recovery. Use a fresh output directory for an intentional, separate attempt. Preserve the first result and disclose earlier work.
