# How to spend the next hour of research

The goal is to change what someone can justifiably conclude or do with the resources they have. This document separates measurements from projections and proposes tests that could overturn the architecture.

## Where the work goes

The [empty plan](https://github.com/seankd3/science-engine/tree/d3ac74c9d95cff9851615be86413f271663d4756/public/v1/work/wave-2024) and [first batch](https://github.com/seankd3/science-engine/tree/fa96f773771aa551e7c33c748abbdfa5100d02b5/public/v1/work/wave-2024) make the following calculations reproducible. Run `python3 -IS architecture/measure.py` in a checkout with both commits. Compare with [measurements.json](measurements.json). It uses only those snapshots and never scores open tasks.

| Evidence | What we learn |
|---|---|
| The San Francisco worker reported 21,534 CPU microseconds for 24 comparison loops. The input archive was 349,937 bytes. | Coordination can cost more than calculation. This timing excludes startup, archive parsing, networking, checking and review. It is self-reported. No claim about total latency follows. |
| The first batch required 379,475 bytes of index, report, data description and archive content. | Repeating those reads cold for 24 individual tasks at that snapshot would require 9,107,400 bytes. Bundle the hours for execution. Keep separate receipts so partial progress can survive interruption. |
| The report grew from 4,719 to 16,724 bytes. | Roughly 500 bytes per task in this batch. At that rate a million rows would be about 500 MB before other overhead. The current bounded format would reject that report much earlier. Page the receipts and publish a compact summary before growing a project to that size. |
| The two remaining station archives require 1,584,974 bytes including two sets of metadata at that snapshot. | Splitting into 48 cold single-hour downloads at the same revision would require 38,039,376 bytes. Actual transfer varies with caching, compression and headers. |

**Decision.** For this study, one batch per station is the efficient way to finish. We offer one hour as a small entry point. A separate pull request per hour would squander volunteer and maintainer time. Increase the default batch size for repeat workers when pilots confirm demand. On large archives, let the owner expose a bounded compute job near the source and return permitted summaries.

### What if everyone starts at once?

Use the 48 outstanding station-hours in the first batch revision. Each worker independently sees the same snapshot, takes just one task and never retries. The simulated aliases `agent-0` through `agent-47` use the same selection rule as the released [worker](../volunteer.py). This exercise simulates selections and involves no real volunteers.

| Simultaneous agents | Everyone takes first task | Alias-based picks, distinct tasks | Uniform independent expectation | Ideal exclusive assignments |
|---:|---:|---:|---:|---:|
| 8 | 1 | 6 | 7.44 | 8 |
| 24 | 1 | 16 | 19.04 | 24 |
| 48 | 1 | 33 | 30.53 | 48 |
| 96 | 1 | 44 | 41.64 | 48 |

For N tasks and k uniform choices the expected number of distinct choices is N × (1 − (1 − 1/N)ᵏ). Across 100 disjoint groups of 48 simulated aliases, the observed mean was 30.25 and the range 25–35. An agent can choose aliases deliberately, so this rule cannot enforce fairness. Ideal assignments assume coordination with no failures. They are an upper bound.

For a known team, allocate nonoverlapping partitions. For a public burst, offer short leases only where the expected cost of collisions exceeds coordination and waiting. The [local API](../cooperate.py) already has expiring leases, retry handling and checks outside the database write lock. Before exposing a hosted service, test quota enforcement, authentication, expiry, replay and recovery. Keep the offline path usable. A lease determines a work slot. Scientific priority and eligibility for review remain separate.

### A million users is a workload question

One million contributions per day average 11.57 arrivals per second before bursts. A million readers, a million simultaneously streaming instruments and a million daily submissions require different designs. We have not measured capacity at this scale.

If 1% of those submissions require three minutes of attention, that is **500 reviewer-hours per day**. Ten people contributing four hours each could handle 800 of those 10,000 cases. The queue would grow by 9,200 per day. At that capacity the maximum human escalation fraction is 0.08% even before appeals, reviewer disagreement or breaks. Hiding an excess queue would produce a misleading impression of progress.

Use admission limits before launching work. Group correlated findings into a single review with all underlying contributions available. Automatically replay exact outputs, route exceptions to experts and maintain a probability sample of accepted and rejected items. Record selection probabilities. Report the unreviewed backlog, age and sampled error rates. When the backlog grows, pause production of the affected class and route volunteers toward review, calibration or a different open question. Keep a separate appeal budget. A low escalation rate is healthy only if missed errors remain acceptably rare.

## One objective with explicit tradeoffs

Use one portfolio objective over a fixed period. **Maximize independently reviewed scientific value within the actual budget.** If two policies spend different amounts, compare their value at a common budget and publish value per unit of the binding resource. There is no defensible universal exchange rate between an hour at a telescope and a GPU hour.

1. Before work begins, identify the decision owner, what evidence would change their action, alternative explanations and what an inconclusive result would leave open. Agree on a small value rubric and a review date. Record dissent. If valuations cannot be compared across domains, allocate separate envelopes and publish the allocation. A single numeric rollup would obscure that choice.
2. Track actual CPU, GPU, tokens, bytes, instrument time and review minutes, including failed checks and follow-up. Keep self-reported costs distinguishable from operator measurements. Include real opportunity costs even when compute is donated.
3. Credit an outcome once against its original decision. Project-defined benefits might include avoiding an unnecessary observation, excluding a plausible explanation to a useful bound, or correcting an input used by many studies. Log who adopted it. Show downstream reuse separately to avoid paying again for a mirror. Reverse or revise the estimate after a withdrawal.
4. Compare cumulative reviewed value at the same budget and follow-up horizon. Report uncertainty, outstanding reviews and how conclusions change under different weights. Keep scientific value off the public points board. Rewarding a team for choosing its own high value is circular.

### Choosing the next test

**Working example.** [Plan a week of work](../ALLOCATE.md) with your own value estimates. A ten-minute review budget favors two investigations in the example, but a plausible change in success rates reverses that choice. The planner reports the largest possible loss within the supplied ranges. Its receipt records a forecast. Measure actual costs and wait for independent review before judging the policy.

For a decision with possible actions, compare the expected utility after seeing the result with the best action available now. For uncertain outcomes y including inconclusive and failed controls, use the [expected value of sample information](https://pmc.ncbi.nlm.nih.gov/articles/PMC7612319/) when credible estimates exist.

```text
gain(test) = sum over y of P(y) × best expected utility after y
             − best expected utility now

choose the feasible portfolio with greatest expected joint gain
subject to spend, instrument, review, time and access constraints
```

Treat new information conditionally on work already funded. Two queries to the same catalog can share almost all their value. A calibration check can unlock several later tests. Cost per gain is a useful shortcut for divisible, independent work under one limit. Greedy ratios can fail with dependencies, indivisible work or several limits. Start with small explicit alternatives and re-evaluate after every important observation. Never silently map an unknown probability to zero.

**Illustration only.** A steward has ten review minutes. The best current decision has utility 60. A two-minute archive check has a 25% chance of raising the best decision to 84, a 50% chance of 64 and a 25% chance of 60. Its expected gain is 8. A ten-minute image fit has expected gain 11. If buying the check precludes the fit, a greedy gain-per-minute policy loses 3. If, after any check outcome, the remaining eight minutes can resolve another case worth 5 with certainty, the joint gain becomes 13. The preferred allocation changes with the available follow-up. These utilities are illustrative. CMP0116 has no such estimates.

When probabilities are speculative, ask for plausible ranges and prefer cheap discriminating pilots. Show whether the choice changes across those ranges. Reserve capacity for exploratory searches, accessibility, replication and review of unpopular results. Without exploration, a system trained on previously recognized successes will learn to avoid questions that lack prior measurements.

### Design the cheapest informative first step

Take the [Monterey investigation](../public/v1/questions/wave-peaks.md). Its complete-day result is fixed at 108 hits on 127 days. A different question asks whether the same rule could have met 90% over all 365 days if we had full observations. With no assumptions about the other 238 days, the possible hit count runs from 108 to 346. The threshold is 329. To rule out the target, find **18 additional definite misses**. With 17, 329 hits would still be possible. To establish success would instead require **221 additional definite hits**.

That asymmetry tells an agent where to look. Start with incomplete dates on which all six scheduled readings exist. A valid observed hourly reading more than 25 cm above the scheduled maximum proves a miss regardless of the missing hours. Failure to find such a reading leaves the day unresolved. Keep the dates and evidence for each classification. Stop buying more data to settle the threshold once a bound decides it. If the assignment also requires an exact inventory, finish the inventory. The [subsequent test](../audits/wave-peaks/#which-missing-observations-matter) found 14 of the 18 required misses and 28 more definite hits. Four additional misses would decide the threshold. The second encoding recovered no missing readings.

This is the boundary between the project and the general planner. A domain expert defines what would settle the question. A worker can propose a cheaper route and supply a check of its reasoning. The planner can compare that route with others using explicit budgets. Under a different decision, the exact same archive could deserve a very different priority.

## How this could improve over time

The [session record](../MCP.md#follow-a-result-after-the-agent-stops) now follows the original forecast through measured reader costs, exact public receipts, withdrawals and documented uses. The [Monterey example](../audits/wave-peaks/#what-changed-with-nearby-controls) shows a first-party change of direction with review still pending at publication. Keep these records separate from independently evaluated outcomes.

The learning target is a useful decision upheld at follow-up. A click, a badge, a strong anomaly and an agent's self-reported certainty are weak proxies. The proposed scheduler should record the eligible alternatives, selection reason, forecasts, resource ceilings, policy revision and eventual outcomes before it can learn from them.

| Pilot | Comparison | Evidence that would change our choice |
|---|---|---|
| Review triage | Compare arrival order, simple cost-aware rules and model suggestions at equal budgets. Sample some low-ranked cases with known probability. | Promote a policy only if it improves reviewed value on later projects without increasing missed corrections, concentrating access or creating an older backlog. |
| Hidden evaluation | Use a frozen artifact on future data or a withheld observation family. Split by instrument, event or season where needed. | If gains vanish when source families are separated, retire the benchmark as evidence of generalization. Keep it for practice. |
| Independent checks | Compare immediate discussion with an initial private estimate followed by discussion. Group by shared data, software and model family. | If agreement rises without improved accuracy on controls, preserve disagreement and diversify evidence before increasing confidence. |
| Participation | Compare a generic leaderboard with a personal account of which decision changed, who used the work and what remains uncertain. | Measure first valid contribution, second contribution, corrections upheld, and participation by low-resource teams. Keep whichever experience delivers durable useful work. |
| Open discovery | Run a random sample alongside anomaly ranking. Hide known positive controls and decoys from solvers. | Report recall, false alarms per hour, missed groups and total coverage. A failed positive control blocks absence claims. Stop scaling if review cost exceeds capacity. |

Randomize at a unit that limits information leakage, such as an observation family or project. Record selection probabilities, allocate a fresh evaluation period and preregister stopping rules. Do not repeatedly tune on the same holdout. Treat unresolved outcomes as censored and show both optimistic and conservative bounds. If studies are too few for useful estimates, keep the transparent baseline. A new policy runs in shadow first. A named steward approves promotion and can roll it back. No autonomous edits to the acceptance rules or the held-out set.

[Architecture](../ARCHITECTURE.md) · [Evidence review](precedents.md)
