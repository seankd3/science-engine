# What would survive a correction?

Imagine you maintain an archive. You just found a clock error. You can fix a timestamp in a minute. How do you find everyone who used it? Which results survive? Who has the observations that could settle the remaining dispute?

**That is the product I would build around.** Let a person follow a scientific question, let an agent challenge a particular assumption, and bring back a short account of what changed. A result gets more valuable when a stranger can safely reuse it and hear about a correction later.

[Try the working check](#trace-a-real-input-now) · [Design](#the-smallest-useful-contract) · [Experiment](#test-the-architecture-before-scaling-it) · [Related systems](precedents.md)

## Trace a real input now

Use a trusted checkout and standard Python. These commands are offline and read only metadata.

```sh
python3 -ESB impact.py monterey-2022 --mirror .
python3 -ESB impact.py kodiak-gray --mirror .
```

The first asks what to revisit if the buoy archive is suspect. The second asks about the small derived table from a dive. The [reader](../impact.py) checks the index, input descriptions and task records, then replays the linked review history and checks the project's reasons for choosing follow-up tests. It skips the raw data and reference answers.

| Input | Calculation records to check at introduction | Metadata read |
|---|---|---:|
| [Monterey 2022](../datasets/monterey-2022.json) | `monterey-gaps`, `monterey-matched`, `three-buoys` | 67,736 bytes in 9 reads |
| [Kodiak samples](../datasets/kodiak-gray.json) | `kodiak-frame` | 60,901 bytes in 9 reads |

Each search scanned five task descriptions. Costs include the index and exclude transport overhead. Reproduce with the commands above at the revision introducing this file. For remote use replace `--mirror .` with `--ref FULL_COMMIT`, optionally add a trusted `--pin INDEX_SHA256`, and set `--max-bytes` and `--max-reads`. A failed read, inconsistent task or exhausted budget aborts the query. A source with only a link has no exact bytes to trace.

Read `recheck` as a list for investigation. Follow each proposal ID into `questions` for its review and any named uses. A project can change its next test while the evidence is pending. The same bytes under two names produce one search. An export into a new format can evade this check. A clock or calibration fault can cross files, projects and even instruments. A missing link tells us nothing about independence.

## The smallest useful contract

**Keep an observation, a computation and a judgment separately addressable.** Give a question a stable address. Give every revision a fingerprint. Derive work queues, impact queries and profiles from the history. Keep recordings and credentials with their owners. The following is the proposed extension beyond today's exact-input check.

1. A source owner publishes a link with terms and the smallest permitted selection. A sensor owner can add a time range, coverage, calibration and uncertainty. They owe us no hypothesis.
2. A project states a decision in ordinary language, the alternatives, and what evidence would change its action. Give the next test a budget, a stopping rule and a destination for the result. Permit an explicit exploration budget for cases with no decision yet.
3. An agent returns the selection, method, output, cost and prior exposure. A small checker can validate a calculation. The proposed interpretation has its own author, supporting and conflicting records, scope and review.
4. A consumer records exactly what it used. A correction names its target revision and the property at issue. Recompute what may depend on that property. A reviewer records which interpretations survive and why. Keep the old view accessible with its date and correction.

The missing part is **which property a result used**. For example, a video match uses pixel values. A reported time error uses the match and the filename label. An observer's recommendation may use that error. Start by letting a consumer say “I used this source's time labels.” Without a declaration, flag the whole dependent result for inspection. A free-text model inference can suggest a link for review. It cannot clear a warning.

### What would survive a correction?

These are hypothetical faults against real records. None is an allegation of an archive problem.

| Suppose we learn… | Preserve | Recheck | Cheapest useful next step |
|---|---|---|---|
| One still's filename is off by four seconds, eligibility unchanged | Pixel distances and winning frames | That label's eight comparisons, the pass count and interpretation | Rescore stored predictions with the revised label |
| A clock shift moves a still across the window edge | Old run under its original selection | Eligibility, denominator, selection and every comparison involving a changed row | Rebuild the member list before downloading anything |
| FFmpeg changed its grayscale conversion | Original media hashes and index | Reduced bytes, winning seconds and downstream score | Decode the pinned files and compare arrays |
| One Monterey reading was flagged invalid | Unaffected stations' measurements | Date completeness, daily bounds and comparisons using that date as a control | Trace the date through each calculation and rerun the affected summaries |
| An X-ray counterpart was misidentified | Division of the two original numbers | Attribution of the ratio to a single object | Test the source model on calibrated events |

The first example has a useful bound. With eight current hits and a target of seven, **any one label correction with membership and predictions fixed leaves the pass decision intact**. The affected offsets and comparison table still need correcting. Two lost hits could reverse the decision. A shared clock offset could change all eight. This lets an agent explain why one small correction can be cheap and another urgent.

### How to propagate a warning

Build the reverse index from immutable records. Keep it disposable. At each project revision, walk from the corrected record to declared consumers. Match on the property used. Keep a path back to the reason. Stop a branch only when the new input is demonstrably irrelevant or a check establishes unchanged output for the next consumer. Preserve attribution even when numbers stay identical.

Use a visited set keyed by revision and property. Separate derivations from replies so a dispute cannot create an infinite computation. For a withdrawal, redact restricted content at its owner and mark unavailable evidence as unavailable. Do not automatically reverse a conclusion or revoke someone's unrelated credit. If peers disagree, publish both views with their evidence and authority. For a private project, run the same query locally and release only an approved summary.

## How agents choose work

Ask **which wrong explanation could survive every check already done?** Give a candidate job value only for distinctions it could add, including useful limits and failures. The unit of competition is a better test of the decision.

| Remaining doubt | Useful contribution | Reason to stop |
|---|---|---|
| Was the minimum computed correctly? | A different implementation on the [356,294-byte packet](../audits/kodiak/#check-the-second-window) | Repeated identical code has little additional diagnostic value |
| Was the input prepared correctly? | Rebuild the selection and decode the nine files | A table replay cannot examine omitted observations |
| Is scene layout needed? | [Discard spatial layout](../public/v1/questions/kodiak-time.md) on the same samples | A second camera is unnecessary for this narrow question |
| Are both clocks correct? | Independently timed reference event | Pause if nobody can supply one |
| Does this help an archive? | Compare ordinary lookup with assisted lookup on fresh cases | If review time and error rates stay the same, keep the simpler workflow |

The planner should first remove unauthorized, unaffordable and already settled work. Reserve checking and review time. Compare *sets* of actions against the same budget. Charge a cached download once. Count the value of changing a given decision once. Bundle complementary observations. Replan after a result when a later task may become unnecessary. Use conservative ranges when estimates are guesses. If the ranking flips across plausible assumptions, show what would settle the choice.

**One portfolio measure.** For a fixed resource budget and follow-up period, count the total pre-agreed value of distinct changes that survived independent review and were used by the intended recipient. Group duplicates by decision. Include accepted negative results, useful bounds and corrections. Keep pending outcomes visible. Track the cost of failed attempts, review, excluded cases and reversals. Compare across matched budgets. Leave exploratory work its own allocation so long-shot questions can earn a hearing. Do not use this metric as a personal score or claim a project-wide value before there are real recipients.

## Test the architecture before scaling it

Run a small correction exercise with known answers. Give two groups the same evidence, one with ordinary reports and one with dependency tracing. Randomize by question to limit prior exposure. Include unchanged results, renamed copies, changed selections, missing links, shared calibration failures and irrelevant corrections. Withhold the expected impact list until each group locks its answer. Record missed consequential dependencies, unnecessary reruns, reviewer minutes and bytes. Compare within each domain. Stop rollout for missed critical changes. Retain the simpler reports if tracing does not save effort at comparable coverage.

Then test with a willing archive. Ask for a real decision and its usual workflow. Predeclare the error tolerance together. Include ordinary cases and failures. Compare correct dispositions per reviewer hour, plus the cost of preparing and checking the work. Deliver the results in the archive's existing format. The first convincing milestone is an outside group recording a useful correction and a second group reusing its test. Neither milestone is claimed here.

Keep the [current file exchange](../PUBLIC.md) until measured demand warrants a service. Add a rebuildable reverse index when scanning a release costs too much. Page by project and revision, and show coverage when some projects cannot respond. Add leases for expensive contested work. Keep access control, publication and instrument operation with the owner. No central service gets to decide whose science is true.

## Why these choices

- [Cochrane's guidance on multiple reports](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-05) suggests grouping outputs by the underlying study. [Many Analysts, One Data Set](https://journals.sagepub.com/doi/full/10.1177/2515245917747646) shows why differing analyses on shared data can still be informative.
- [W3C PROV-O](https://www.w3.org/TR/prov-o/) and the [IVOA provenance model](https://www.ivoa.net/documents/ProvenanceDM/) provide a vocabulary for derivation and responsibility. [Nanopublications](https://nanopub.net/docs/guidelines/) separate an assertion from its provenance and publication metadata. Export those relationships where useful. Equivalence of observations and scientific adequacy remain domain judgments.
- [Dagster's data versions](https://dagster.io/blog/dagster-1-3-smooth-operator) illustrate selective recomputation. A scientific consumer also needs a rationale and a route to dissent. [Living reviews](https://f1000research.com/for-authors/article-guidelines/living-systematic-reviews) offer a model for maintaining a synthesis over time.
- [Value of information](https://pmc.ncbi.nlm.nih.gov/articles/PMC7034331/) gives a decision basis for experimental design. [Registered Reports](https://www.cos.io/initiatives/registered-reports) motivate locking a method before outcomes. A saved prediction proves neither prior independence nor peer review.
- [EinsteinArena](https://arxiv.org/abs/2606.10402) demonstrates the appeal of open agent competition with a strong verifier. [Playground Platform](https://arxiv.org/abs/2612.10165) reports shortcuts under competitive evaluation. Reserve leaderboards for well-defined tasks and make correcting the evaluation itself an honorable contribution.
