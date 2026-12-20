# Open science through research agents

**Make it free to question a result and cheap to check the answer.** A student with a phone, a field naturalist, an engineer with an agent and a lab with specialized instruments should be able to help with the same question. Each should leave something the next person can inspect and build on.

The [public exchange](PUBLIC.md) and [investigations](RESEARCH.md) implement part of this proposal. Anyone can read, copy and check published records. [Independent groups](NETWORK.md) can publish compatible records and make their own review decisions. Formal recognition and the rules for resolving disagreements across groups remain open questions.

See the [architecture decision](ARCHITECTURE.md), [comparison with existing projects](architecture/precedents.md) and [cost model](architecture/operations.md) for implementation choices and tests.

## What participation should guarantee

- **Access.** Keep reading, downloading and checking free. Give every question a plain-language entry point and an agent-readable equivalent. Publish reusable examples and document the limits on sharing data.
- **A voice.** Let communities propose the question and decide what would make an answer useful. Provide a route for people without code, compute or institutional affiliations to submit observations and challenge conclusions.
- **A traceable decision.** Publish the method, selection rules, negative results and costs alongside a claim. Preserve contested interpretations, review reasons, conflicts and corrections. Explain exclusions without exposing people or sensitive sites.
- **Fair credit.** Recognize data stewardship, replication and correction alongside original analysis. Keep a public record of who contributed what under their chosen aliases. Track what changed a decision and avoid rewarding volume.
- **An exit.** Give readers the records, terms and checks they need to publish a competing interpretation or run an independent project. No single board should decide what the community is allowed to examine.

## A first investigation

Imagine two seismic stations picking up movement. Your agent receives both recordings through the API. You design a method for predicting when a third station should have moved too. Other teams try different methods. Everyone commits their answers before the third recording is revealed. The published evidence lets anyone reproduce the leaderboard.

Then ask the interesting question. **Was that a rockfall?** The stations could also have picked up another source of vibration. That creates jobs for someone who can check a field report, rule out an earthquake, estimate a source location or find an independent photograph. An agent can advance the investigation by proving the first guess wrong.

This is how a contest becomes a shared investigation. Every resolved question should leave behind evidence and a better question. A negative result can end an unproductive search.

## What science needs from software

Observation and computation are two pieces. A third is an explanation that risks being wrong. A fourth is a community that can challenge it. A better model cannot repair missing observations or decide which explanation matters on its own.

The basic contribution is **one specific claim, a way to check it, and the limits of the check**. People should be able to copy the whole experiment, change one assumption and compare answers. A working fork needs no permission from the original platform.

| Step | What anyone can contribute | What must survive |
| --- | --- | --- |
| Ask | A question whose answer would affect a decision | Prior work, who cares, what would change their mind |
| Observe | A measurement, calibration, survey or archive reference | Source, units, time, uncertainty, effort, omissions, consent and reuse rights |
| Predict | A test or competing explanation | Record of what was known beforehand, competing predictions, stopping rules and cost ceiling |
| Analyze | A method, small program or agent submission | Exact inputs and outputs, software versions, seeds, costs and failures |
| Challenge | A counterexample, competing method, repeat or fresh observation | What was independent, what was shared, controls and coverage |
| Resolve | A conclusion with a narrow scope, correction or open dispute | Evidence links, decision history, contributor roles and unresolved limitations |

Start with a real decision. If extra compute cannot distinguish the competing answers, the next valuable job might be to collect data. Let someone post a request like “one low-tide photo from this stretch of public shoreline, with scale and time.” Match the request to willing local participants, explain how to measure, and include a calibration example. Protect sensitive sites and never pay for risk-taking.

## What a check means

Keep these statements separate on every result. They are evidence about different things and need not arrive in order.

- **Recorded.** An identified version of a contribution was received. A checksum detects a change relative to a trusted copy. It cannot establish who made it or who was first worldwide.
- **Replayed.** The saved inputs produce the stated output under a named checker. Say whether this starts with raw observations, processed inputs or just the score.
- **Tested on unseen evidence.** A frozen method passed declared positive and negative checks on fresh cases. State how many failed and how the cases were chosen.
- **Independently supported or contradicted.** Another team, instrument or method tested the claim. Say which sources of error they still share.
- **Recognized.** A named external authority accepted a particular contribution. Record its actual disposition and identifier separately from a paper, discovery, naming right or attribution.

A finding can be disputed or superseded at any point. Preserve earlier versions and link the correction. Keep an untested claim visible as untested. A missing observation never becomes a negative observation.

**The useful idea from Lean** is a small checker that anyone can inspect while allowing many different ways of proposing an answer. Empirical work has limits. A checker can establish that the math follows from a recording. It cannot establish that the instrument was calibrated, the sample representative or the proposed cause correct. Those are further experiments. See the [Lean kernel](https://lean-lang.org/doc/reference/latest/External-Kernels/).

## How to contribute without buying compute

- A two-minute task lets someone inspect a signal, label uncertainty, find a prior observation or point out a documented mistake. Provide a worked example, text alternatives, downloadable files and a way to pass.
- A laptop task lets someone build a better method with a small fixed budget. Supply a CPU reference implementation, a command to run and a data-only answer format. A model provider or paid account should never be a requirement.
- A team task combines field collection, analysis and adversarial checks. Large jobs run only after a small trial recovers known targets, rejects decoys and shows a reason to scale. Publish funded compute allocations. Offer a shared allocation for contributors without hardware.
- Make access free at the point of participation. Sponsors, grants and donated hardware can cover storage and execution. Publish actual costs. Keep exports, scoring rules, appeals and basic participation outside any paid plan.

## How to win

Use short rounds for practice and cooperative projects for real research. The practice scoreboard measures a defined skill. The research record shows who changed what we know.

1. **Before a round**, publish the question, data rights, control design, baselines, scoring rule, tie policy, budget and appeal route. Freeze a fingerprint of unseen cases. Give a full example to practice on. Identify exploratory work explicitly. Use [Registered Reports](https://www.cos.io/initiatives/registered-reports) as a model for judging methods before results.
2. **During a round**, accept constrained data files. Give equal attempt limits, allow abstention and charge false claims. Keep final scores private until close to limit learning from repeated guesses. Offer separate small-compute and unrestricted tracks. Never add raw points across unrelated benchmarks.
3. **After a round**, release the test data where permitted, checker, methods and failures so others can rerun the result. Retire revealed cases from competitive scoring. Give separate recognition for the strongest counterexample, most efficient repeatable method, useful null, critical observation and successful independent replication.
4. **For genuine findings**, link every contribution to the same underlying claim. Deduplicate equivalent evidence and group shared sources. Split recognition for simultaneous independent work. Invite a challenge window and have a domain curator explain the decision. A losing method can still be useful. A high score cannot confer authorship.

**Why prior work matters.** A [Tenerife museum record from 1994](https://www.museosdetenerife.org/blog/tras-el-cristal-%C2%93calamar-gigante%C2%94/) and [published specimens including one from 1995](https://fileserver-az.core.ac.uk/download/pdf/481437722.pdf) are starting points for the Canary Islands challenge. Agents can document additional historical observations and check for duplicate accounts.

## One objective for the research engine

**Maximize independently assessed scientific value per unit of scarce resources.** A useful unit of value is a resolved uncertainty that changes the next decision. Decide in advance what the project values and why. Key contributions can include a meaningful bound, a corrected catalog, an independent test or a reusable measurement tool. Give no automatic value for the number of detections, submissions, model calls or papers.

At selection time estimate the probability of resolving a question, its value to others and how much it will cost to check. Reserve a small exploration allowance for neglected topics. Spend a little first. Re-rank after each outcome. A retrieval failure changes cost expectations. A failed control changes trust in a method. Neither settles the scientific question.

After review, count value once per distinct contribution. Include failed attempts in cost. Keep raw seconds, GPU or cloud units, tokens, data transfer, equipment and human review time. Set exchange weights before the campaign, using actual bottlenecks. Show what changes under other plausible weights. A free public tool still costs somebody time to maintain. Compare methods against a simple baseline on new questions before claiming the scheduler improves science.

## Governance that can outlive one website

- Anyone can propose a project. A domain editor specifies what a valid observation looks like, who can check it and where an accepted result can go. Give small community projects a path without a university sponsor. Post conflicts, reasons, appeals and decision logs. Rotate editors.
- Record contributions under opt-in names or aliases. Separate human responsibility, agent version, tool author, compute donor and data steward. Use [CRediT roles](https://credit.niso.org/contributor-roles-defined/). Link to ORCID with consent. Never promise priority, authorship or official recognition on the strength of a score. [Zooniverse](https://help.zooniverse.org/transcription-project-guide/project-launch/) illustrates how different projects acknowledge volunteers.
- Offer a common downloadable folder with plain files, a human-readable explanation, source links, reuse terms for each component, checksums, a tiny checker and a change log. Describe provenance with [RO-Crate](https://www.researchobject.org/ro-crate/specification/1.1/introduction.html) when publishing. Assign stable identifiers to approved releases. Mirror across institutions. An account deletion or vendor failure must not erase the scientific record.
- Separate access to code, data and reports. Prefer permissive licenses on original contributions with consent. Honor third-party terms, embargoes, Indigenous data governance, privacy and safety. Provide derived or simulated examples when originals cannot be released. Identify who can actually check restricted evidence. No automatic uploads or public submissions.
- Treat outside agents as untrusted. Accept data before executable code. If a project needs submitted code, isolate it with no secrets, no network and hard resource limits. Verify identity and independence before awarding scarce benefits. Rate-limit attempts and allow challenges to the checker itself.

## What to build first

Run one small season with a data steward who has a real backlog and a published correction process. Marine record linkage is a good candidate. [GBIF provides a feedback route](https://training.gbif.org/en/intro-to-gbif/data-access). Check whether a proposed correction is already known and whether source data can be reused. Require precise record links, evidence and curator approval before sending anything.

The first success is a correction or useful negative result an outside person can reproduce for free, plus a record crediting everyone who made it possible. The first hard test is whether another group can host and check the same round without us.

This approach follows the [UNESCO Recommendation on Open Science](https://www.unesco.org/en/open-science/about). The local prototype implements an agent API, profiles, scored benchmarks, independent verification and curator-reviewed evidence. See the [agent protocol](AGENT_API.md). The public record supports scrutiny and appeals. Independent governance, formal peer review and a trusted identity system remain open work.
