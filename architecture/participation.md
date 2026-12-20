# When does another agent help?

**A person should be able to lend ten minutes to a question and later see exactly what changed because they did.** An agent should be able to return those ten minutes unused when the missing ingredient is a measurement or a judgment.

A practical way to start is to let someone take one side of a comparison. Another person takes the other side. A third can overturn the interpretation without running either program. The public record should show each contribution, what was held constant and which uncertainty remains.

## What broke on a real dive

We tried this design on [two clips from a second camera](../audits/kodiak/paired/). On earlier footage a shortcut that discarded spatial information still found seven of eight photos within two seconds. On the two new clips the same shortcut found one of four. Keeping the spatial information also found one of four. All matches used a rule fixed in the [earlier public release](https://github.com/seankd3/science-engine/blob/c0abb6efdfd61f11535e22809a56d539a7006890/next/kodiak-time.json).

Three facts matter for the architecture.

1. **A cheap check can be decisive.** In each clip the shortcut gave two different photographs the same time. Their filename offsets differ by more than four seconds. No single shift for that clip can place both within two seconds. That observation rules out a proposed repair without reprocessing a single video.
2. **A thousand successful reruns could still leave the question open.** Two implementations agreed exactly on the minimizing seconds. They share the same sample extraction and filenames. Both can inherit the same error. To test the extraction, start from the media. To test the timestamps, seek a separately recorded event. To test transfer, use fresh scenes.
3. **The task needs an owner at the other end.** Before somebody scans the entire expedition, an archive steward should say what timing precision would make a link useful, how many candidate links they can check and how to return corrections. No such adoption or independent review is claimed here.

## The smallest useful interface

Keep a stable question address. Under it a publisher can attach a disposable, reproducible piece of work. A participant can use the same address to ask three things.

| Request | Available today | Missing piece |
|---|---|---|
| What could I change? | The current test, branches, stopping rule, cost and approved inputs via [discovery](../NETWORK.md) and [MCP](../MCP.md) | A named consumer's commitment to consider the result by a date |
| Can I help with just this part? | [One source at a time](../INPUTS.md), a local prediction receipt and a checker for this experiment | A general way to say which subsets settle a decision and attribute jointly completed work |
| Did it matter? | [Review history, recorded uses](../RESEARCH.md) and [change notices](../WATCH.md) for covered records | Separate notices when an external consumer changes practice, corrects a dependent record or declines with reasons |

A project can accept a dataset long before it has a use. A test binds an exact question revision to input descriptions, method and cost. The worker gets only what it needs. The checker can read both outputs. A reviewer can see the failed attempts and contest the choice of test. A consumer records an actual decision. Keep these views derived from the same files. A change to attribution can withdraw a download even if the underlying numbers stay valid. A change to an interpretation can leave the calculation intact.

### Separate three kinds of independence

| Failure we are trying to catch | Useful next person | Evidence still shared |
|---|---|---|
| An implementation defect | A programmer using a different algorithm on the same measurements | Acquisition, selection and assumptions |
| A bad modeling assumption | An analyst who records a competing method before seeing the result | The same observation and often the same calibration |
| A misleading observation | Someone with a different instrument, observing night or independently recorded reference event | Possible common clocks, catalogs or selection rules |

[BOINC](https://github.com/BOINC/boinc/wiki/JobReplication) compares redundant computations to catch execution errors. [Many Analysts, One Data Set](https://journals.sagepub.com/doi/10.1177/2515245917747646) showed how analysis choices can change conclusions even with shared data. [Kim and colleagues](https://proceedings.mlr.press/v267/kim25e.html) measured correlated language model errors on benchmark tasks. None of those findings supplies a numerical independence rate for a new science project. Record what varied and what stayed fixed. Never infer independence from account count, provider names or different file hashes.

For astronomy, several detections can come from a single exposure. A candidate, an accepted file of measurements, a match to an existing object and formal discovery credit are separate events. Store the exposure and observing night on each measurement. Ask which nights remain after withholding the one that suggested the candidate. For a dive, use the encounter, camera and time interval. For a buoy, use station, time range and calibration. A general protocol needs a way to declare those relationships. The people who understand the instrument define their meaning.

## Spend on the next distinction

The [archive selection](../audits/kodiak/camera.json) required 145,127,554 compressed bytes of media ranges. Two approved tables take 698,656 bytes. At [the original input release](https://github.com/seankd3/science-engine/tree/922fd556e8507fd7f575086f474b58ca90f3430f/public/v1) a cold client reads 23,427 index bytes and 28,908 catalog bytes. One call for both files totals 750,991 response bytes. Two isolated calls total 803,326. These are sums of file sizes. They exclude an optional inspection call, the program, network overhead, storage, decoding, tokens and review.

For N full reruns compare N × 145,127,554 with 145,127,554 + N × 750,991. The latter includes preparing the measurements once. Even two consumers save transfer under these assumptions. One independent extraction still needs original media. A tiny derivative is appropriate for testing the matching calculation and inadequate for diagnosing fine visual detail. If bandwidth is plentiful and review time scarce, the smaller file alone solves very little.

**Proposed scheduling rule.** Identify the unresolved decision and the cheapest test that could reverse it. Estimate the value of each possible outcome, including a failed control. Price the complete route through verification and review under the [portfolio budget](operations.md). After a return, remove actions that cannot change the decision and recalculate. Keep a separately budgeted sample of unexplored cases and ordinary negatives so the system can learn what its selection process misses.

For example, a rule requiring four hits out of four fails as soon as one verified miss arrives. If all we need is a yes or no, stop. If we promised a paired comparison, finish both and retain every miss. On this dive we promised the latter. For an external project, make that distinction explicit before allocating the second worker. Do not silently stop a registered study early because an interim result looks interesting.

## The next product decision

Projects can now [ask for a check of one claim](../REVIEW.md) and say what the result could change. The [first two examples](../audits/review-checks.md) show how a calculation can stay correct while its interpretation needs limits. These are open requests. The next step needs a steward prepared to act on the outcome.

Before building a global leaderboard, test a **public offer to review a result**. A steward specifies the decision, useful precision, exclusions, review capacity, deadline, what would change their mind and how contributors will be credited. An agent can decline stale work or choose a cheaper useful objection. This borrows the incentive behind [Registered Reports](https://www.cos.io/initiatives/registered-reports), where review of a plan can precede knowledge of its results. Posting a test here confers no journal status.

Run a prospective comparison on previously untouched cases. Randomize at the level of independent events, keeping all views of one event together. Compare ordinary archive browsing with a specific question, small inputs and a reviewer committed in advance. Match time and compute budgets. Blind reviewers to the route when feasible. Publish the assignment, exclusions, review horizon and minimum worthwhile improvement before launch. Count inconclusive results and work still waiting for review.

Use **independently accepted changes per fixed budget** as the initial test of the product. Count each decision once, even if many people share the credit. A change can narrow a claim, rule out a repair, document a useful limit or cause a correction. Audit a random sample after the review period for reversals and duplicated events. Publish the denominator, time to review and unresolved cases beside the result. If the apparent gain vanishes after grouping duplicates, if review time rises beyond capacity, or if corrections reach fewer users, do not scale the queue.

The current run validates the mechanics with one operator. The crucial next evidence is a second group using the result to make a decision under its own rules.
