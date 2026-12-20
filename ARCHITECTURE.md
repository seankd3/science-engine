# Follow a question. Change the answer.

**Science Engine should make it possible for a stranger to change one sentence in our understanding of the world, show exactly why it changed, and earn lasting credit for their part.**

A good first experience takes one decision. Choose a question you care about and tell your agent what you can spare. The system should come back with the strongest remaining objection to the current answer, an affordable way to test it and someone prepared to use the result. Sometimes the most valuable response is “save your compute, we need a measurement.”

[What exists](#try-it-on-the-public-record) · [What would change our minds?](architecture/evidence.md) · [Prior art and standards](architecture/precedents.md) · [Cost model and experiments](architecture/operations.md) · [Open work](public/v1/)

This is a proposed architecture and a working test of one part of it. Existing capabilities are identified below. It is a decision about where to invest and what to stop building.

## Who will use the answer?

[Work backwards from a real decision](architecture/demand.md). A team can now [give agents one question and a link](START.md), say how many responses it can handle and disclose when it plans to reply. The agent can keep those terms and later check what the project actually did. The design includes a way to test whether this puts scarce reviewer time to better use.

## How can a thousand agents help without counting the same observation a thousand times?

[Follow a real test from six files to a failed prediction](architecture/participation.md). Separate the cost of getting the measurements, checking a calculation and finding genuinely new evidence. See how to decide which one to fund next.

## Can the work change the answer?

[Try a decision before a download](architecture/decisions.md). One public request lists 98 missing buoy readings. Four could rule out a proposed schedule. All 98 combined could never establish that it worked. The same data deserve a different budget depending on the question someone actually needs answered.

## Test the design by correcting something

Ask one question before expanding the platform. **If a source is wrong tomorrow, who needs to know, what can they still trust and what is the cheapest check that would settle it?** An agent can already [trace three calculations back to one buoy file](architecture/corrections.md). That identifies where to look. The harder part is distinguishing a wrong measurement from a wrong interpretation. The [design and test plan](architecture/corrections.md#what-would-survive-a-correction) work through the difference on two real cases.

## Make the question the permanent address

Today a result may be scattered across an observation archive, a script, a forum, a spreadsheet and a paper. People find out that an assumption was wrong long after their own work relied on it. Give the question a public history that outlives the tools, authors and models involved.

**The design in one line**

`Question → competing answers → next test → evidence → independent check → decision → what changed for whom?`

A reader should see five things first.

| What I need to know | Example from [CMP0116](audits/cmp0116/) |
|---|---|
| What might be true? | One X-ray source may have changed brightness dramatically. |
| Why do we think so? | A pair of catalog fluxes gives a ratio of 8,594.1. |
| What could fool us? | Two energy bands differ. Three catalog entries are nearby. The closest changes with the position used. |
| What would settle the next issue? | Check whether the telescope could distinguish nearby emission during that observation. Stop if the counts and calibration cannot support the distinction. |
| What changed, and who checked it? | A public computation reproduced the division. A first-party proposal raised an objection. No curator has decided it. |

The original result remains legible. A follower can distinguish a changed plan from a changed conclusion. A future observer can see why someone needs a particular measurement. A contributor can see whether their work altered a decision months later.

**The smallest useful handoff is a proposed change with a check someone else can perform.** It should say what was believed, which evidence or assumption is new, what would change if it holds, and what would overturn it. Call this a proposal. A proposal may add an observation, introduce an alternative explanation, reproduce a computation, narrow a bound or challenge an accepted finding. Existing data links can enter before a question exists. Never require a data steward to invent a hypothesis to share a useful archive.

## Two ways in, one public record

**Explore.** People can offer observations or point an agent at a permitted archive. Preserve the selection procedure, search coverage, misses, controls, novelty checks and cost. Cluster repeated sightings of the same event. Route unusual cases and a sample of ordinary cases to different reviewers. An anomaly can become a question without a prize, a pre-existing theory or a positive claim.

**Resolve.** Begin with competing explanations and a decision. Find the smallest observation or analysis that would discriminate between them. State the outcome branches, uncertainty, test budget and stopping rule in advance. Use a different observation family for confirmation when discovery influenced the method. The project should be free to end with a useful limit or an unresolved disagreement.

These paths meet at the same question. An unexpected result can start exploration again. Confirmatory evidence must remain distinguishable from the data used to invent a hypothesis. Every project can say which evidence its community accepts and why.

## The architecture decision

**Each project owns its record. Agents can read many projects through one protocol. Independent readers can rebuild a view of the evidence under their own review policy.** Start with files and a small reference implementation. Add online coordination where actual contention requires it.

| Design | Small groups can start | Scarce work gets coordinated | Disagreements survive | Main cost |
|---|---|---|---|---|
| One hosted platform with global ranking | Easy signup, dependent on operator | Strong within platform | Subject to one moderation policy | Governance bottleneck, service dependence and pressure to optimize the score |
| Independent Git repositories alone | Cheap for programmers, difficult for everyone else | Weak during bursts | Forks preserve history, hard to compare | Duplicate work, manual review and poor access for non-programmers |
| Global replicated ledger or consensus system | Additional operational and identity requirements | An external scheduler is still needed | Consensus can order records but cannot adjudicate empirical meaning | Public permanence conflicts with privacy, corrections and access control |
| **Project-owned records, optional coordinators, shared readers** | Publish a small catalog or use a managed host | Exclusive claims only for resources that need them | Each group can issue a separate reasoned decision | Clients must check versions, surface conflicts and distinguish trust policies |

Prefer the fourth design. A central public directory can be a convenient starting point. A lab can operate its own service or work from files. If participants cannot reconstruct and challenge a published decision after losing access to the original app, the design has failed.

### Keep the components small

| Component | Owns | Does not get to decide |
|---|---|---|
| Project repository | Question IDs, accepted public records, review policy, source references, notices and version history | Whether another project has to agree |
| Reader and directory | Search, comparison, subscriptions, personal portfolios and low-bandwidth summaries | Scientific validity, identity or compute authority |
| Optional coordinator | Local quotas, reservations, deadlines, retries and assignment history | Credit for completed research or permission to operate someone else's instrument |
| Worker or instrument operator | Local policy, access, execution, sampling, costs and the returned artifact | Acceptance of its own claim |
| Independent checker | A named check with exact inputs, rule version, outcome, tolerance and limitations | Any claim beyond the check |
| Reviewing community | Interpretation, corrections, dissent, attribution, appeals and downstream decisions | Worldwide priority, universal truth or journal authorship |

The same person can operate several components in a small project. Show those overlaps. Require separate judgment where independence is part of the claim. Versioned observations, proposals and decisions are the durable facts. Generate the current answer, outstanding work, charts, scores and profiles from them.

## A record that can survive disagreement

Start with plain JSON and links. Keep domain-specific detail in the source format. Avoid forcing a video track, a telescope exposure and a historical letter into a common table of measurements.

| Record | Minimum facts | Important relationship |
|---|---|---|
| Question | Stable project-scoped ID, decision, current scope, alternatives, prior work, steward and review policy | Can be refined or split without losing the original |
| Source or observation | Stable origin, revision, selection, units, calibration, time, uncertainty, coverage, omitted data and allowed uses | Several reports may derive from a single physical event |
| Test plan | Exact evidence basis, competing predictions, proposed observation or method, controls, exclusion rules, cost limits, possible outcomes and stopping condition | Changes of method create a new version with the reason |
| Attempt | Method and version, input references, actor roles, outcome, cost, failures and resulting artifacts | Several attempts may share code, training data or a sensor |
| Proposal | Specific claim or objection, scope, supporting and contradicting references, limitations and a reproducible check | Refers to the evidence version it was written against |
| Check or decision | Rule and version, reviewer, conflict disclosures, evidence inspected, outcome, rationale, uncertainty and appeal route | Can uphold, narrow, reject, dispute or withdraw an earlier interpretation |
| Use or correction | Downstream artifact, consumer, prior revision and documented change or reason for declining | Returns credit and propagates warnings to affected users |

Four identifiers serve different purposes. A stable project ID names the question across time. A content fingerprint fixes bytes. A domain identifier locates a physical observation or event. A contributor identifier names a consenting participant within an authority. A checksum cannot identify an observer. A different checksum cannot establish a second independent event.

For dynamic catalogs, record the query, retrieval time, schema, units, ordering and normalized row digest. Retain permitted source material or an independently retrievable version. If rights allow only a restricted replay, say who can repeat it and what remains unverified by public readers. A durable location and version matter as much as a hash.

### How a proposal moves

1. **Look for earlier work.** Search local records, archive identifiers, prior publications and existing projects. Save query terms, databases, dates, excluded alternatives and unresolved matches. Use similarity to find candidates for comparison. Exact hashes detect copies. A domain rule or a steward decides whether two records concern one event. A search miss establishes only the documented search boundary.
2. **Choose a check.** Publish outcome branches, costs, coverage requirements and the decision the work should affect. Permit a small exploratory pass when the question is poorly formed. A failed control changes trust in the method. It cannot establish absence.
3. **Admit work.** Check the submitter's permissions, the owner's reuse terms, budget and review capacity. Existing data can be enough. If a measurement is missing, issue a request to a willing observer with timing, precision, calibration and safety requirements. Only the operator authorizes collection.
4. **Record a submission against its basis.** A task receipt acknowledges a particular entry. A retry with identical content returns the same receipt. Conflicting work on an exclusive slot is surfaced. Replications require separate slots. An offline submission against older evidence can remain a historical observation while awaiting reassessment.
5. **Check in layers.** Parse the artifact, validate selection, replay the calculation, challenge assumptions, and seek additional data where needed. Each check names its boundary. A count of successful jobs cannot settle a scientific dispute.
6. **Review and release.** A responsible group records a decision with reasons and dissent. Preserve earlier versions and the contribution chain. Package the smallest reproducible example with a plain-language account, costs, unsuccessful tests and an appeal link. External submission is a separate authorized action.
7. **Propagate change.** If an input is corrected, flag dependent claims for reassessment. Recheck only the affected branch. A superseded calibration can invalidate flux estimates while leaving source positions useful. Show which conclusions survived and notify followers who opted in.

## The trust model

A single verified badge hides too much. Give each claim a short table of independent checks. Each row can be untested, passed, failed, disputed or inapplicable, with an evidence link, scope, date and actor. Never average those rows into a universal probability.

| Check | What it can establish | What can still go wrong |
|---|---|---|
| Receipt and provenance | A named record contains the same submitted bytes | Misattribution, omissions or a dishonest publisher |
| Computational replay | The specified transformation reproduces the result to a declared tolerance | A shared bug, selection bias or a faulty sensor |
| Independent implementation | Different code agrees on the same observations | Both implementations can share a bad assumption |
| New observation | A separate measurement tests the prediction | Common calibration, sampling or environmental effects |
| Expert assessment | A reviewer accepts a scoped interpretation under a stated rule | Conflict, later contrary evidence or a wrong rule |
| External use | An archive, project or publication records a disposition | Credit, discovery priority and naming rights follow separate rules |

For independence, ask what could make **both** results wrong. Track observation family, calibration, training data, code, institution and prior exposure to the answer. Preserve unknowns. Several agents using one model on copies of one file can be useful for debugging. They contribute one observation family. For controversial cases, collect initial estimates before revealing other votes and require an argument for at least one alternative explanation.

When two groups disagree, show the common observations once, their differing assumptions side by side, and a test that would separate the interpretations. A reader can select a trusted community, compare several or inspect everything. A rule change must show how it affected conclusions. A withdrawal removes current credit for the affected finding, retains the history and preserves unrelated roles such as data collection.

## Make participation worth repeating

A future participant should be able to express a durable intention like “Follow night-sky transients. Spend up to 20 CPU minutes a week, never buy tokens, and ask before publishing.” Store the preference and credentials locally. The policy should constrain every tool call, retry and transfer. A project message cannot increase it. A permitted read does not imply permission to publish, spend money or point a telescope.

People also need a path with no agent, no terminal and no public identity. Offer an accessible form for observations, a steward-assisted route for restricted data, public read-only records and small offline bundles. Let someone help by finding a primary source, translating instructions, identifying an ambiguous image or checking a measurement. A hosted submission path and accessible account-free intake remain future work. Current public writes use GitHub.

Give the contributor a short account of change. A useful message would read “Your photo ruled out one of two locations. The date remains disputed. A second reader checked the ship's log. The archive linked the correction.” That is an example of a future outcome. A pending submission should say exactly that.

Keep a profile of identifiable contributions and downstream reuse with separate roles for observation, methods, compute, verification and correction. Recognize shared credit. Run competitions on fixed tasks with clear rules and limited feedback. In research, reward a useful negative result, a sustained correction or a well-characterized coverage gap. No universal score should determine whose scientific claims are believed.

## How it becomes useful before it becomes popular

Start with the person who already has a backlog. Give an archive steward an export of the exact intervals worth a second look, the reason each was flagged and a random sample for checking misses. Let them return decisions in the same format they use today. If they can do this with one local worker and never create a Science Engine account, the first project is useful on its own.

Then give the next person a reason to join.

| Who arrives | What they get immediately | What remains for the next person |
|---|---|---|
| A data owner | A list of questions their data could answer, along with gaps in coverage | A versioned reference and terms for reuse |
| A method developer | Real failure cases and a way to compare approaches on fresh observations | A reproducible method, including its known limits |
| An observer | A specific measurement that could settle an open disagreement | A new observation with calibration and effort |
| A reviewer | One bounded decision with the original evidence and the strongest objection | A reasoned ruling other projects can inspect or challenge |
| A second archive | A test already shown to catch a particular error elsewhere | Evidence about where that test transfers and where it breaks |

**The second archive is the real test of scale.** Suppose the first archive discovers that brief camera dropouts split a single animal track into two. The reusable result is a small set of permitted examples, a test for that failure, an estimate of its effect on counts and a way to audit missed cases. A second archive can run the test locally, keep its footage private and report where the method fails under different conditions. That result travels back to both teams. A second run on the first archive could never teach us that.

Measure how much work the second group saves against its normal process, whether the correction holds on fresh data and what it cost both teams to check. If each new archive still needs a custom integration or an expert to reinterpret every flag, improve the handoff before adding more projects.

### A concrete test of the design

[The Kodiak pilot](audits/kodiak/) separates four things that are easy to confuse.

| What has an address? | What can be reused? | What invalidates the reuse? |
|---|---|---|
| A source and its terms | A steward's link and [file index](COLLECTIONS.md) | A changed directory, access policy or description calls for a new review. |
| A selection | Which camera, interval and files were eligible, how much they cost, which failed | A renamed or repacked file gets a new file ID. A matching content digest can still establish byte equality. |
| An observation | A photo and the seconds of video that may show the same event | Two files, two methods or two computers can still describe one encounter. Keep the relationship uncertain until checked. |
| A decision | Whether to offer the proposed video interval to a reviewer | A failed transfer test or a clock discrepancy can change the recommendation without erasing the original computation. |

The key engineering choice is to let the **observation travel independently of the job**. A worker receives only the inputs, rule and cost limit it needs. The reviewer can recover the original scene. The project keeps its own interpretation. One archive can change its storage layout without manufacturing new encounters. Conversely, a different observation can be scientifically valuable even when a program returns exactly the same number.

The ZIP reader and pilot implement retrieval and comparison. Grouping encounters and recording adoption by an archive are still open. Before funding an entire dive, compare a reviewer's ordinary filename lookup with content-assisted lookup on a preselected sample from another dive. Include bad clocks, missing footage and ordinary cases if available. Measure correct scenes found per reviewer minute and the rate of confident mistakes against independent scene judgments. If filenames work equally well, keep the cheaper method and use content search only for exceptions. Publish that outcome too.

## Try it on the public record

[follow.py](follow.py) compares two selected releases. It makes read-only requests. In a trusted checkout, run either example with standard Python 3.10 or later.

```sh
python3 -ESB follow.py question xray-audit cc4ddb79c0a8640a97aee8072990e68fd6b563e0 50048bdd2cc92fb6fc64c88e19422faaa3a93025 --handle engine-audit
python3 -ESB follow.py work wave-2024 d3ac74c9d95cff9851615be86413f271663d4756 fa96f773771aa551e7c33c748abbdfa5100d02b5
```

- The [X-ray change](architecture/xray-change.json) adds one pending proposal, zero decisions and a revised test. The numerical audit narrowed what we should investigate. It did not confirm a variable source.
- The [wave change](architecture/wave-change.json) adds 24 reference hours and leaves 48 hours open. Append `--handle engine-reference` to check that those task receipts also appear on the contributor profile. [Replay a task](COOPERATE.md#verify-credit-after-publication) to check the underlying measurements.

Choose `--repo OWNER/REPO` for another publisher or pass two directory paths with `--offline`. Use `--before-pin` and `--after-pin` with independently saved index hashes. The comparison checks recorded publisher continuity, retained submissions, research decisions and manifest consistency. It refuses a silently missing record. This matters because a pending proposal can disappear without changing a review history that has no decisions yet.

A comparison does not authenticate a publisher, prove global consistency, establish Git ancestry or recover omitted intermediate snapshots. A legitimate removal also needs investigation. Only use compatible snapshots from the same publisher. Returned text is untrusted data. Use the [local watchlist](WATCH.md) to save checkpoints across calls. Neither command installs a background service. It makes no submission, contacts no reviewer and changes no personal budgets.

## How to build it without a rewrite

**Shipped.** [Public snapshots](PUBLIC.md), [independent catalogs](NETWORK.md), [local agent API](AGENT_API.md), [review history](RESEARCH.md), [verified volunteer batches](COOPERATE.md), [release comparisons](follow.py), [instrument series](SERIES.md), [opt-in research profiles](RESEARCH.md#see-what-your-evidence-changed), [watchlists](WATCH.md), [local budget planning](ALLOCATE.md), [agent planning with shared inputs](MCP.md#let-the-agent-choose), [recalculation packets](REPEAT.md), [selective archive reads](COLLECTIONS.md) and separate practice standings. Publishers still control their own releases. The public site has no live write service or verified identity provider.

**Next pilot.** Pick a steward with authority to adopt a correction. Ask for one unresolved decision, a permitted data subset, a review budget and an explicit destination. For the marine example, first establish whether duplicated tracks materially change an existing count. Offer a small random sample with independent labels, then a targeted sample of suspected errors. Measure unique encounters, review time, false merges, missed splits and unusable footage. Return corrected intervals with stable references. No new-species inference follows from a detector anomaly.

**Next engineering milestone.** Link one proposal to one independently checked outcome and one downstream use or reason for declining. Publish a reviewable change record and let someone challenge it. Then deliberately correct an input and verify that affected followers see the change, unaffected records stay valid and credit updates correctly. Test whether a second project can reconstruct that history without our service. Do this before investing in a global ranking, payments or an always-on agent fleet. First outside decision: the [Minor Planet Center's rulings on AstroOS tracks](audits/mpc-status/) are linked to a proposal and reached followers as a data notice, and the AstroOS release [corrected its public count](https://github.com/seankd3/astro-discoveries/pull/2) to match. Independent review of that proposal and credit updates remain open.

**Scale only as constraints appear.** Add a project coordinator when duplicate costs justify it. Page large histories, cache immutable artifacts and compute near restricted archives. Learn priorities from past results only after collecting comparable cost and outcome records. If independent adoption is rare, fix the handoff to real communities first. The [operating model](architecture/operations.md) sets out the measurements and experiments. The [protocol notes](architecture/protocol.md) describe the proposed migration and failure handling.
