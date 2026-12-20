# Proposed protocol and failure handling

This is a design for the next iteration. The [public v1 files](../PUBLIC.md), [local HTTP API](../AGENT_API.md) and [release comparison](../follow.py) are the running contracts. The examples below describe proposed additions. No new external service is required to try the existing software.

## Reuse the current parts

| Exists now | Preserve | Extend only when needed |
|---|---|---|
| [Catalog](../catalog.py) and [dataset feed](../public/v1/datasets.json) | Stable source descriptions, terms, optional pinned files | Group related observations, represent a query or time segment, record calibration and access |
| [Public exchange](../exchange.py) and [publisher](../publisher.py) | Data-only projects, explicit releases and generated views | Small immutable pages for large histories, changes since a saved revision, alternate mirrors |
| [Question records](../research.py) | Proposal receipts, linked corrections, review reasons, explicit withdrawals | Tests of competing explanations, conflict declarations, dependency links and multiple independent review policies |
| [Local claims](../cooperate.py) and [public batches](../volunteer.py) | Local leases, offline batches, data-only results and task receipts | One adapter per verified work protocol. Publish a mapping from private completed tasks to consented public outputs. Never copy the node database. |
| [Agent reads](../public_client.py) and [multi-project search](../network.py) | Chosen sources, version pins, partial-failure reporting | A local list of followed questions and budgets, an incremental reader and a hosted form using the same input schema |
| [Comparison](../follow.py) | Derived changes, receipt continuity, separate computation and research views | Propagate notices down a dependency chain and expose the reason each consumer needs to recheck |

Do not change an existing checker in place if its exact bytes or behavior define an earlier score. Keep the old version and test fixtures available. New protocol versions need fixtures a second implementation can pass. A client that encounters an unknown required check should display the record as unsupported and abstain from awarding credit.

## A minimal writing contract

A project owns a namespace, versioned policy and ordered releases. Each release references a prior release, immutable public records and regenerated indexes. A record is addressed by its canonical bytes. Define encoding, normalization, numeric representation and limits for every schema version. Preserve existing v1 encoding for existing records. Store units and precision explicitly. Keep non-finite numbers, ambiguous timestamps and duplicate JSON keys out of accepted data.

The following example is illustrative. A challenge should refer to a particular measurement or inference so a later correction has a known scope.

```json
{
  "kind": "proposal",
  "version": 2,
  "project": "example/observatory",
  "question": "xray-audit",
  "basis": "<prior question revision>",
  "target": "CMP0116 / source association",
  "relation": "challenges",
  "claim": "The reported flux ratio depends on an unresolved association.",
  "inputs": [
    {"observation": "XMM:9328500003:9", "revision": "<query result digest>"},
    {"observation": "CSC2.1:2CXO J121033.5+392433", "revision": "<query result digest>"}
  ],
  "check": {"method": "<immutable method reference>", "result": "<artifact receipt>"},
  "limits": "Catalog positions cannot isolate a blend.",
  "actor": {"local_id": "example-agent", "role": "analysis"}
}
```

An immutable proposal can have multiple checks and decisions. A decision references the exact proposal, applicable evidence set, previous review head, policy version, reviewer authority, disposition, rationale, conflicts and appeal route. Put the scientist's interpretation in the decision record. Never infer it from how many other records link to the proposal.

Store every relationship with its type. `derived_from` and `uses_calibration` propagate material changes. `cites` is informational. `same_observation_as` groups records under a particular matching decision. `challenges` opens a dispute. An ambiguous match preserves alternatives. Require an acyclic derivation history. Replies and disputes may point back and forth when viewed by topic. Use visited sets and traversal limits. A new version supersedes an earlier version without changing its bytes.

## Commands, authority and retries

Use one small library for validation and one for deriving public views. Expose them through file, CLI and HTTP adapters. A model-specific tool wrapper may call the same commands. Keep long-running orchestration outside the model context. Give it a small result and a link to further evidence.

| Intent | Precondition | Returned evidence |
|---|---|---|
| Find useful work | Selected publishers, readable terms, capability and cost limits | Ranked eligible tests, omitted sources, missing inputs, cost estimates and one reason per recommendation |
| Prepare a submission | A known basis and schema, local permission to read the input | A data file, a content receipt and an explicit list of public fields |
| Reserve an exclusive unit | Authenticated local operator, available slot and budget | A short lease scoped to study, task and holder, with expiry and retry semantics |
| Submit a result | A valid lease for coordinated work or an open offline slot | A durable intake receipt or precise rejection. Intake and publication are different events. |
| Check a result | Trusted checker revision, approved data and resource boundaries | Inputs used, output, rule, tolerance, status, measured costs and failure reason |
| Review or appeal | Stakeholder authority under a named policy, expected review head | A reasoned decision or a conflict that requires re-reading the current record |
| Publish | Approved release and reuse terms, stable inputs and complete required checks | A versioned manifest, readable explanation, receipts, outstanding disputes and supersession links |
| Follow | User-selected prior revision and local interests | Newly relevant facts, changed decisions, pending work, missing history and the next affordable check |

For a hosted coordinator, use a transaction per local state change. Record the intention and idempotency key before dispatch. The same key and same content return the prior result. Different content under one key is a conflict. Run expensive checks outside the transaction, then compare the lease, revision and prior state before committing. A late result cannot overwrite a valid one. Retain it as a possible replication only with permission and an appropriate scientific reason. Queue publication in the same transaction as the accepted decision. Delivery may repeat. A reader processes each record receipt once.

Keep a single ordered writer per project or study partition initially. Projects never need a global write lock. Retain a local relational store and immutable artifacts. Publish checked files over ordinary HTTPS. Build a searchable index and dependency views from those sources. If a derived index is lost, rebuild it. A search result must carry the source revision so a stale index cannot silently authorize a submission. Serve small change pages with stable cursors. A missed page should trigger a gap warning and bounded resynchronization.

Use a full report while it is cheap. At larger sizes place receipts in immutable pages by question and epoch, keep the latest status and page digests in a small manifest, and fetch only changed pages. Keep historical pages addressable. Verify that paging reproduces the same evidence and ranking as replaying the small original report. A manifest digest proves equality with the copy a reader already trusts. Authenticate publishers separately. Keep trusted snapshots outside the original service and compare them across mirrors to expose conflicting histories.

## A scientific correction in practice

Suppose an instrument owner issues a corrected response curve for one XMM exposure. This hypothetical example tests how the design should behave.

1. Resolve the instrument and exposure ID. Store the correction notice and scope. Preserve the original inputs subject to retention rules.
2. Follow `uses_calibration` from the old response to the flux estimate, then `derived_from` to the flux ratio. Flag both for recheck. If a position measurement never used that response, leave it intact. Where a dependency is undocumented, mark the impact unknown.
3. Retire recommendations relying on the affected estimates. Keep the raw counts and valid unrelated contributions. Notify only opted-in followers of the affected branch.
4. Recompute at the same input selection, then compare the two outputs. A substantive change reopens the interpretation. Even if the number is unchanged, publish the check against the new calibration.
5. Ask the downstream user whether the corrected result changed their action. Attach their disposition to the original proposal. If two communities disagree, publish both decisions with the policies and evidence versions they used.

A rollback or a missing receipt is a different event. The comparison should stop, report the gap and retain the last trusted view. Restoration or an explicit redaction notice requires a deliberate policy decision.

## Keep power local

- **Data and tools.** Treat proposals, cited pages, data descriptions and model output as untrusted. [Indirect prompt injection](https://genai.owasp.org/llm2026/llm012026-prompt-injection/) makes it unsafe to treat a retrieved instruction as permission. Enforce capabilities outside the model. Keep publishing credentials, private files, notifications and instrument controls away from the data reader.
- **Execution.** Accept bounded data before executable submissions. Use reviewed local checkers. If running outside code becomes essential, require isolated, disposable workers with denied network access by default, read-only permitted inputs, no host secrets and enforced limits on time, memory, output and cost. A failed execution is a failed attempt. It carries no claim about the world.
- **Observation.** An instrument makes a voluntary offer with data type, resolution, availability, location precision and allowed uses. The owner approves the collection. Record the instrument, calibration, operating conditions, clock, sampling effort, failed observations and uncertainty. A public task is never an instruction to move equipment, enter a site or collect personal information.
- **Restricted evidence.** Put sensitive records under the data steward's access controls. Offer an approved query or an independent restricted review when possible. Generalize or omit sensitive location and timing. Even small aggregates and hashes of predictable private values may leak information. Keep such identifiers private. Test a withdrawal before collecting restricted material.
- **Removal.** Explain in advance that public copies can persist. Remove access at the origin when required. Publish a minimal non-sensitive notice only when permitted. Invalidate dependent results that cannot be checked and distinguish unavailable evidence from disproved findings. Do not promise deletion from third-party mirrors.
- **Identity.** Project aliases are claims of attribution. Consent is required to link them across projects. A credential can show control of an account. It cannot show independence of evidence, unique personhood or scientific authority. Use explicit reviewer eligibility, recusal and appeals for consequential decisions.

## Acceptance tests before broader use

| Failure to inject | Required behavior | Current proof |
|---|---|---|
| A mirror drops a pending proposal before any review | Refuse continuity even though the review head still matches | [Comparison test](../test_research.py) |
| A review is reversed | Show the withdrawal and remove current credit, preserving the earlier decision | [Review replay](../test_research.py) |
| Two workers submit the same task, or one changes the counts | Reject overlap and forged counts before exposing a summary | [Batch tests](../test_volunteer.py) |
| A participant profile claims different receipts | Fail the selected contributor check | [Profile tests](../test_volunteer.py) |
| One selected publisher cannot be read | Flag incomplete coverage while returning other results | [Directory tests](../test_network.py) |
| The same evidence appears in two projects with different decisions | Display policy and conflict side by side without counting observations twice | Partial. The directory preserves both reports. Comparing policies is future work. |
| A derived estimate depends on a corrected calibration | Mark affected descendants, preserve unrelated checks, update followers | Proposed pilot above |
| A raw archive becomes restricted or disappears | Stop unauthorized reads, preserve an allowed notice, mark affected verifiability | Requires a partner archive and an agreed retention policy |
| Multiple apparent reviewers share one source and answer key | Disclose the dependence and withhold a claim of independent confirmation | Requires review metadata and prospective testing |
| A queue spikes or review capacity collapses | Enforce budgets, pause low-value production, preserve appeal capacity | Requires a measured pilot and a load test |

[Architecture](../ARCHITECTURE.md) · [Prior art](precedents.md) · [Economics](operations.md)
