# What would change our minds?

A useful question page should tell someone what they could contribute in ten minutes and what that contribution could change. The hardest part is recognizing when ten thousand successful jobs leave exactly the same uncertainty.

The first test of this design is [Monterey](../audits/wave-peaks/). A buoy archive can support several analyses. The same observations occur in two file formats. Two implementations can agree on every date while one month changes the sign of the result. Those facts lead to three different engineering choices.

| Decision | What the reader needs to know | Monterey |
|---|---|---|
| Should I fetch it? | Am I permitted to use it and do I already have these bytes? | Reuse the checked 613,602-byte archive within the session. |
| Should I compute it? | Has this exact check on this selection been done? Which error would another attempt detect? | The bounds and the comparison against other dates ask different questions. A separate implementation can catch a programming mistake. |
| Should I believe it? | Which observation, choice or shared error could explain all these results? | The text and NetCDF archives have the same gaps. Another export leaves the missing heights unknown. |

**Organize the network around questions. Schedule work around shared inputs. Judge evidence by which explanations it can rule out.** A single job ID, total score or citation count cannot do all three.

## What to store once

Keep one project-owned history. Generate several views over it. A lab can publish a small file, a host can index millions of files and a reader can dispute that host's interpretation. No host needs access to every raw observation.

| Record | Stable identity and version | What a change means |
|---|---|---|
| Source | Steward, origin and version, terms, optional byte digest | A mirror can save a transfer. The terms still apply to each use. |
| Observation | Instrument or witness, target, phenomenon time, procedure, calibration and selection | A recalibration creates a new interpretation of the same event. Preserve both. |
| Test | Question, evidence basis, alternatives, rule, exclusions, stopping condition and output contract | A changed rule creates a new test. Keep the earlier result retrievable. |
| Attempt | Exact inputs, method, execution, disclosures, costs and output | Retry delivery by its receipt. A distinct attempt can reuse the same inputs. Preserve failures and nulls. |
| Judgment | Claim, scope, supporting and conflicting attempts, review policy, reviewer and rationale | A different community can disagree. Publish both reasons and the evidence each considered. |
| Use | Decision owner, prior and revised action, cited contribution and review date | A new use gives the contributor credit. It adds no new observation by itself. |

These are logical relationships. Keep them in the current files wherever possible. [Public v1](../PUBLIC.md) has references, tests, receipts and review histories. Explicit event lineage, cross-project dependency notices and downstream adoption records remain design work. Introduce the first new relationship only when an actual consumer can demonstrate what would break without it.

### How to handle shared evidence

An observer can assert that two records represent the same event, partially overlap, use the same calibration or come from distinct collections. Require a locator, the part of each record affected, a reason, an author and an evidence version. Keep unknown overlap explicit. A match on coordinates or time is a lead. It is insufficient for automatic merging. Overlap is not transitive. Two clips can both overlap a long dive while showing completely different animals.

Index links in both directions. On a correction, walk direct dependents first. Follow an edge only where its selection overlaps the changed scope. When scope is unknown, flag possible impact. Deduplicate visits by record version. Mark affected conclusions for reassessment and leave previous judgments readable. A source withdrawal blocks future retrieval under that permission. Public history should retain only the minimum notice an owner may lawfully and ethically disclose.

For example, changing one complete Monterey reading calls for a check of its day's maximum and every comparison using that control. A changed maximum may affect all one-gap dates in that month, the annual mean and the other eleven leave-one-month-out results. The statistic that excluded that month is unaffected if date membership stays fixed. A corrected clock that changes month membership requires a wider check. This is why a source-file dependency alone is too coarse and a dependency on the reported maximum alone is too narrow.

### What one agent should receive

1. **Before choosing**, give it a question, the assumption under pressure, who can review a result, the smallest useful test and explicit stop conditions. Include “needs an observation” as a valid outcome.
2. **Before spending**, resolve access terms, source versions, declared prior exposure, known shared inputs, review availability and incremental cost. Hide reference results from workers attempting a fresh check. Disclosure still matters when results are public.
3. **After the attempt**, return a small data artifact and a precise check. Keep the raw input with its owner where appropriate. Publish only authorized records. A private result should say who could inspect it and what an outside reader cannot verify.
4. **After review**, tell the contributor what changed, what failed to settle and who used the result. A correction can earn credit even when the original work belonged to the same person. Preserve disputes and withdrawals on the same profile.

The [local tools](../MCP.md) already handle discovery, inspection, bounded staging and local drafts. Human decisions, public sharing and authority over an instrument remain separate. An agent may suggest a measurement. Its task description grants no permission to operate a sensor.

## A small, falsifiable test of cost

Open the Monterey sensor audit and the `monterey-gaps` and `monterey-matched` checks in one workspace. Each references 613,602 bytes. Three cold reads would total 1,840,806 archive bytes. The [regression test](../test_desk.py) starts the audit, then starts two different calculation packets with the remaining budget below the archive size. The reader must use 613,602 archive bytes total, stage distinct packets and refuse an unaffordable three-buoy task. This saves 1,227,204 input bytes. Metadata, local copies, compute, checking and review are additional costs.

```sh
python3 -ESB -m unittest test_desk.DeskTest.test_shared_archive_distinct_questions
```

This tests **execution in a shared session**. The [session planner](../MCP.md#let-the-agent-choose) now anticipates reuse through the final answer checks. The [standalone planner](../ALLOCATE.md) budgets cold reads for separately executable tasks. Keep that conservative estimate across different machines. Only condition a discount on verified access to a common cache. Do not send a worker that saw the audit to perform a supposedly blind comparison.

## Which test deserves the next hour?

Start with a fixed budget and a named person or project willing to use a result. Identify the decision they would make now. Ask what they would do after a positive, negative, inconclusive or failed check. Prefer the affordable set of tests with the greatest expected improvement in that decision. If every outcome implies the same action, release the resource unless the work serves an explicit exploration or audit budget.

- **Shared costs.** Count the union of input files per authorized workspace. Add the execution, validation, retry and review costs of each attempt. Reserve scarce review capacity before launching work.
- **Shared errors.** A thousand agents consulting the same catalog can all inherit one bad entry. Record common observations, reductions, training references and prior exposure. Prefer an orthogonal check when the dominant uncertainty is shared. Avoid claiming a numerical confidence gain without an error model.
- **Complementary tests.** Two stations might be needed to decide whether a result transfers. Either station alone could be worth less than a small unrelated test. Price the pair together. Conversely, two proposals fixing the same decision should not each receive the full value.
- **Unknowns.** Reserve a stated portion for neglected questions and a random audit of ordinary cases. Record selection probabilities and the unsuccessful denominator. Estimate performance on new observation families. If uncertainty about cost or value changes the choice, buy the cheapest useful information first.

These are proposed policy rules. The current small portfolio search accepts explicit bundles and sensitivity ranges. It does not infer scientific worth. [Value of information](https://pmc.ncbi.nlm.nih.gov/articles/PMC4471064/) provides a decision-based objective. [Chen and Krause](https://proceedings.mlr.press/v28/chen13b.html) analyze batching under specific assumptions about diminishing returns. Complementary measurements are a reason to test those assumptions before applying a greedy policy.

### How to tell whether a smarter agent actually helped

Use a prospective comparison. Choose a set of unresolved questions and name an independent recipient for each. Before routing any work, agree on the scope, outcome rubric, horizon and costs. Randomize whole related question groups so variants drawing on the same observation cannot leak across policies. Compare the current project priorities with a policy that asks which uncertainty is still shared. Give each the same budget, access and review time. Reviewers should be unaware of the routing policy when feasible.

**Primary measure** is total independently reviewed value used by the decision owners at that fixed budget and horizon. Count each decision once. Record a justified stop, a correction and a useful limit alongside positive findings. Separately report pending work, reversals, review time, attempted and rejected submissions, random-audit misses, contribution concentration and results by domain. Use sensitivity ranges for contested valuations. Do not treat pending work as negative scientific evidence. With too few independent groups, publish the cases and costs and leave the comparison unresolved.

Use the outcome history to update future estimates only after checking calibration against held-out groups. Retain a simple baseline and the ability to revert. If reviewers cannot absorb the queue, send agents to check, consolidate or abstain. If no one uses reviewed results, fix the choice of questions and the delivery path before scaling compute.

## Standards and prior work

- [W3C SOSA](https://www.w3.org/TR/vocab-ssn/) distinguishes the sensor, what it observed, the property and observation times. [QARTOD flags](https://cdn.ioos.noaa.gov/media/2020/07/QARTOD-Data-Flags-Manual_version1.2final.pdf) preserve quality distinctions. Keep original flags alongside any simplified grid. The thermometer CSV is a small local convention and cannot express the full flag system.
- [Data Quality Vocabulary](https://www.w3.org/TR/vocab-dqv/) allows different parties to characterize quality for different purposes. A time series might support checking recorded values while being inadequate to estimate extremes on all days.
- [PROV-DM](https://www.w3.org/TR/prov-dm/) and [Process Run Crate](https://www.researchobject.org/workflow-run-crate/profiles/process_run_crate/) offer ways to export derivations, inputs, software and results. An event relationship and a scientific judgment each need additional evidence.
- [National Academies](https://www.nationalacademies.org/read/25303/chapter/6) distinguish computational reproducibility and replication with new data. Give separate credit for a different implementation on the same data. [CRediT validation](https://credit.niso.org/contributor-roles/validation/) describes a contributor role. Discovery priority and authorship remain with the relevant community.

[Architecture](../ARCHITECTURE.md) · [Other systems and standards](precedents.md) · [Operating costs](operations.md)
