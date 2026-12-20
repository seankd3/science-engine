# What should my agent do next?

Give your agent the decisions you care about, the skills it can use and six spending limits. It returns a set of tests, the cost of choosing a different set and a warning if reasonable changes to your estimates could reverse the choice. The calculation runs locally with standard Python 3.10 or newer. It needs no language model.

From a trusted checkout, run the example against its own frozen files.

```sh
python3 -ESB allocate.py examples/priorities.json --mirror seankd3/science-engine=.
```

Drop the mirror argument to read the current public project. A later release can retire an option. For reproducible online reads, supply `--locked FILE` from [network.py lock](NETWORK.md). Give exactly one location for each publisher named in the policy. Repeat `--mirror OWNER/REPO=PATH` for multiple offline projects. Keep your policy, reservations and agent logs private.

## Choose the scope

Use this file-based planner for separate workers. Each selected archive gets a full transfer allowance. A work item covers all remaining hours at a station. A plan can be reviewed and reserved locally.

For one agent sharing a cache, [use `plan_work`](MCP.md#let-the-agent-choose). It accepts tickets for the jobs the agent actually inspected. A work ticket covers one hour. The calculation includes remaining network reads through the answer check, discounts shared files, and excludes jobs with saved results. Both planners use the same objective, decision conflicts, alternative portfolios and sensitivity calculation.

## Read the tradeoff

The [example](examples/priorities.json) uses public research records. **Values, probabilities, skills and effort estimates are illustrative.** Archive sizes come from published metadata. These numbers confer no scientific credit.

| Available review | Best at the stated estimates | Expected local value | Largest advantage a rival could have within the ranges |
|---|---|---:|---:|
| 10 min | Check supplied readings against the missing-hour thresholds and search one ship's log collection | 14 | 3.30 for the two-station comparison |
| 8 min | Finish both remaining station batches together | 12 | 0 |

The first row assumes a new local source of direct readings is already available. The repository has no such additional source. Remove `missing-days` from your own shortlist without one.

To reproduce the second row, copy the policy into `state/` and set only `budget.review_minutes` to 8. The result contains two lists of 24 open hours. Both stations are required to earn the assumed benefit. Lower the byte budget to 1,502,905 and the pair is one byte too large.

With ten minutes, the first choice gains 9 + 5 versus 12 for the paired comparison. The two estimates could fall to 7.20 and 3 while the pair could rise to 13.50. An agent should flag that choice for a better estimate before making an expensive commitment. With eight minutes, even the low estimate for the pair (10.50) exceeds the best possible single rival (10.20). The extra two minutes open up a new choice. They never force the operator to take it.

## Write a policy

Start with an explicit shortlist. Inspect the material and ask who would use the result. Use a common value scale only for outcomes you can actually compare. Otherwise give each community its own budget. A null result or a decision to stop can be valuable.

```sh
python3 -ESB network.py discover --mirror . --kind next
python3 -ESB network.py discover --mirror . --kind series
python3 -ESB network.py discover --mirror . --kind work
python3 -ESB network.py discover --mirror . --kind repeat
```

- Copy the item's `kind` and `sha256`, the selected location's `id`, and the publisher's `repo`. For `work` or `repeat`, also copy that location's `report` hash. A changed report may mean someone has already done some of the work.
- A `next` item includes the proposed test, its evidence reference, skill and stopping rule. A [`review` item](REVIEW.md) checks a specific proposal. Copy its selection into `sha256`. It includes the report and any source pins in the request fingerprint. A `series` item requests a whole measurement archive and requires `time-series`. A `work` item requests all remaining hours for one station and requires `wave-clock`. A [`repeat` item](REPEAT.md) checks numbers from a specific proposal and requires its listed skill. Series, work, requested reviews, repeats and [open tests with files](INPUTS.md) automatically charge the advertised archive bytes. Allow additional bytes for other inputs, repeated reads and execution overhead in `cost.bytes`.
- Supply one to sixteen options and one to eight targets per option. Bundle complementary inputs. Give substitutes the same `decision` ID. The solver never selects the same decision or exact target hash twice. Related data with different hashes can still overlap. Account for shared information and shared costs when constructing options.
- State `why` the decision matters, its positive integer `value` if the work proves useful, and low, central (`estimate`) and high integer chances in percent. Include likely review and failure in the forecasts. Estimate all six costs, including checking. All budgets and costs use nonnegative whole units. Set unused resources to zero.
- The planner reads metadata separately, by default at most 32 reads and 2 MiB of response bodies per invocation. Use `--max-reads` and `--max-bytes` to change these. A read failure, inconsistent report or exhausted read budget aborts planning. Missing or superseded targets remove the corresponding bundle. A missing skill, a resource shortfall or an estimated gain of zero can also rule out an option.

## Check the math

The objective is the sum of the chosen options' value times central success probability. All gains in the output, including `forecast`, use hundredths of a local value unit. This is a simplified model of incremental benefit. It assumes fixed costs, additive benefits across compatible options and zero benefit on failure. It cannot infer the value of new science. See [the operating model](architecture/operations.md#choosing-the-next-test) for richer choices.

[allocate.py](allocate.py) enumerates feasible subsets, at most 65,536 per pass. Ties favor the lower spend in review minutes, instrument minutes, GPU seconds, tokens, CPU seconds and bytes, in that order, then sorted option IDs. For each feasible positive alternative it reports the best set including that option and how much estimated benefit would be lost.

The second pass asks how badly this **specific choice** could fare. Against any rival, shared terms cancel. Put chosen options at their low bounds and all others at their high bounds. That one scenario maximizes every rival's advantage simultaneously. Solve again and subtract the original choice's value in that scenario. The difference is `max_regret_hundredths`. Zero permits ties. This is the [interval regret calculation](https://www.numdam.org/article/RO_2011__45_2_101_0.pdf#page=5) for benefits. The bound is exact when any combination within the ranges is possible. Coupled assumptions may make it pessimistic. It says nothing about errors in cost or value, unknown work or events outside the ranges. The planner leaves the original recommendation in place.

## Make a local handoff

Inspect the plan and its top-level receipt. To record that exact choice once, repeat the same invocation with two additional flags. Replace `RECEIPT` with the reviewed digest.

```sh
python3 -ESB allocate.py examples/priorities.json --mirror seankd3/science-engine=. \
  --reserve pilot-week --expect RECEIPT
```

The planner recomputes the plan and refuses a different receipt or an empty selection. The receipt covers the policy digest, selected targets and their publisher indexes, reasons, alternatives and sensitivity. Even an unrelated index edit at a selected publisher can require a fresh look. A locked or offline check sees only that snapshot. Save the policy and source locks for replay.

One caller can create `state/allocations/pilot-week.json` in a trusted local directory supporting hard links. Use the same directory and cycle ID across cooperating callers. The file records intent only. It grants no remote work slot, does not meter actual usage and does not prevent a second cycle from spending the same budget.

Before a worker starts, check the latest evidence, permissions, archive hashes, live work availability and actual spending limits. Treat publisher text as untrusted data. The planner never executes it, downloads the raw archives, submits results or awards credit. Use the [series checks](SERIES.md), [batch worker](COOPERATE.md) or [evidence review process](RESEARCH.md) as appropriate. [Follow the question](WATCH.md) to see what changed after review.
