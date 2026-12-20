# What could this work change?

**Ask the agent for a decision before giving it a job.** A contributor might have a year of buoy readings. A researcher might need to decide whether to trust a cheaper sampling schedule. Let them find each other without exposing the contributor's files. Tell both parties which uncertainty the exchange could remove.

## One archive, three different choices

The [Monterey study](../audits/wave-peaks/#which-missing-observations-matter) asks whether six readings a day would have come within 25 cm of the highest hourly report on at least 329 of 365 dates. The surviving data guarantee 136 hits and allow up to 332. On [98 dates](../audits/monterey/targets.csv) just one missing value would settle the day.

| What would the recipient do with an answer? | What is worth doing? |
|---|---|
| Approve the schedule only upon establishing 329 hits using this request alone | Defer. Even 98 more hits raise the lower bound to just 234. Seek coverage of the remaining dates. |
| Drop the schedule if 329 hits are impossible | Seek original reports. Four verified misses lower the upper bound to 328. |
| Improve the estimate or combine several archives | Keep partial results. Even one verified reading closes one day. Match dates before adding counts. |

The second choice allows a test. We still lack a new source. We cannot determine whether four such misses exist. Do not selectively report misses, change the dates, or claim a general result for other years. Publish the whole search scope, conflicts, failures and hits, subject to the owner's permissions.

### Try it

From a [configured local checkout](../MCP.md), run the example in three separate processes.

```sh
for aim in establish rule-out inspect
do
  .venv/bin/python -EB examples/find_readings.py --aim "$aim" --out "state/check-$aim"
done
```

At [release 76131cb](https://github.com/seankd3/science-engine/tree/76131cb8c0de6118b201d464718fc264d3527cfc) with the pinned request and a fresh 800,000-byte allowance per session, we measured the following reader charges. Subtract the returned `bytes_left` from the allowance. These are bytes of content counted locally. Wall time, tokens, human review and network overhead are separate costs.

| Aim | Charged bytes | Jobs started | Observed result |
|---|---:|---:|---|
| Establish | 63,058 | 0 | Additional hits needed beyond the whole request, at least 95 |
| Rule out | 676,660 | 1 | Reconstructed 98 times, no new readings |
| Inspect | 676,660 | 1 | Same report as rule out |

The difference is the 613,602-byte source. Both full checks returned receipt `c492b6e6cc39092f5cacf0d0be62495b91cda6d1b4692b574e11bec0df2c0b12`. Catalog sizes can change. [Tests](../test_measurements.py) compare the two paths, check the offline report and enumerate possible totals for up to eight unknown days. The [hidden-reading exercise](../audits/monterey/recovery.json) checks how the thresholds behave on complete days. None of this evaluates independent adoption.

## The rule an agent can rely on

For a frozen decision with lower and upper counts L and U and a target T, require L < T ≤ U. If a request can resolve at most n distinct unknown blocks, then

- Establishing the target needs T − L additional hits. Even perfect coverage leaves at least max(0, T − L − n) hits to prove elsewhere.
- Ruling it out needs U − T + 1 additional misses. At least max(0, U − T + 1 − n) must come from outside.
- If every requested block is resolved, U − L − n blocks remain unknown regardless of the split.

These are necessary conditions. The [directory](../network.py) calculates them from advertised counts. Rebuild the thresholds from checked inputs before using a result. A revised calibration, a changed test or evidence that alters several dates at once needs a new calculation. An observation reused by ten projects can change ten decisions while still counting once in each.

## What should generalize?

Let each domain define what its observations can settle. The common question for a planner is whether a proposed action is **excluded**, **still possible**, or **unknown under this method**. Only a justified exclusion can eliminate an option for that particular aim. Preserve opportunities for exploration and auditing. The numerical rule above exists only for the one-gap schedule. These other examples are design tests.

| Case | Tempting shortcut | Smallest useful next step |
|---|---|---|
| [X-ray source](../public/v1/questions/xray-audit.md) | More precise arithmetic on two catalog fluxes | Check whether the telescope could separate the proposed source and neighboring emission. If unresolved, report a limit. |
| [Deep-sea footage](../public/v1/questions/kodiak-time.md) | Count eight stills matched to a clip as eight animal encounters | [Seven still matched](../audits/kodiak/#can-brightness-alone-locate-the-stills) with the brightness values sorted. Test a different camera. A successful match links records of the same scene. Counting encounters requires a separate test. |

Keep the domain code small. An archive owner can publish a link first. A later question identifies the exact slice, terms, check, alternative outcomes and reason to stop. An agent compares the request to locally authorized records. A reviewer inspects a proposed change. A downstream team records whether it used the result. Give contributors separate credit for observations, computation, corrections and review. Keep the underlying history available when a judgment changes.

## Spend the next dollar

First remove impossible options for the stated objective. Then compare **bundles** of remaining work within a fixed budget. A single miss cannot rule out the Monterey schedule today. After three verified misses, the very same next miss would settle the question. Ranking isolated tasks by immediate payoff would miss that opportunity. The diminishing returns premise behind [greedy adaptive selection](https://arxiv.org/abs/1003.3967) needs checking for each objective.

When a project can defend probabilities and costs, estimate the improvement in its decision after observing each possible result, including an unusable result. Subtract the cost of collecting, checking and acting on it. This adapts [value of information analysis](https://www.sciencedirect.com/science/article/pii/S1098301520300279). Otherwise show bounds, [sensitivity to assumptions](../ALLOCATE.md) and the missing information. Never infer a probability from the width of a bound.

Test the policy with an independent recipient, a fixed budget and a fixed follow-up date. Compare it with the current planner on groups that share no observations. Count each independently checked change the recipient used once, including decisions to stop. Audit a random sample of deferred jobs for missed opportunities. Charge review time, failed attempts and all discovery reads to both arms. [Publish the comparison even if neither policy wins](evidence.md#how-to-tell-whether-a-smarter-agent-actually-helped).
