# Who will use the answer?

Imagine an archive has 100,000 hours of video and time to review 30 clips this month. A million detections would leave the archive with a second backlog. The most useful question might be *does the counter count the same animal twice when the camera drops frames?* A curator could decide to revise the count, retain it with an error bound, or withhold it until the next survey.

**Start at the decision and work backwards to the cheapest way someone else could show it is wrong.** Keep an exploration budget for the unexpected. An observer should also be able to contribute a useful archive without knowing who needs it yet.

[Start a project from one file](../START.md) · [Check the astronomy example](../audits/sky-gaps/) · [Full architecture](../ARCHITECTURE.md)

## What travels between groups

| What someone offers | What an agent can do today | What another person can check |
|---|---|---|
| A public source and its terms | Find the source, see who uses it and fetch explicitly shared bytes | Which release, measurement and terms were used |
| A test with consequences for yes and no | Read the stop rule, estimate costs and select work against local priorities | What would change, what had already been tried and which test the agent saw |
| A team prepared to consider responses | Filter on a submission date and see the stated review budget | What was offered, by whom and when a reply was planned |
| A method or a result | Return a small record with source, method and uncertainty | Recompute, challenge, or follow the exact contribution into a public decision |
| A correction | Trace shared sources and find results to revisit | Which inputs changed, which claims rely on them and who disagrees |

The [one-file brief](../examples/first-question.json) is a way to write existing records. It adds no competing truth store. The question keeps its identity when the next test changes. The evidence snapshot and the test both have fingerprints. Two projects can agree on bytes and disagree on their meaning. An agent can keep the original review plan in a private [outcome report](../MCP.md#follow-a-result-after-the-agent-stops) even after the public test expires.

## The scarce resource can change

Consider the hypothetical 30 reviews. Hold back 10 for a probability sample of the full footage, 5 for disputed and unusual cases, and use up to 15 on likely failures of the counting rule. These example allocations still need a sample size calculation. If a missed animal matters, sample intervals where the detector reported nothing. Log the inclusion probabilities. Look at complete encounters, group by dive and preserve repeated views. Use the random arm to estimate error with uncertainty. Use the targeted arm to find failure modes. Pooling the two without accounting for selection would bias the estimated error.

If the random checks are too few to bound an important error, record that limit. If footage quality dominates, ask for a better observation. If checks are easy but human attention is spent on duplicates, group them and show one disagreement per encounter. If experts are unavailable, preserve the backlog and steer new work to a different project. A deadline by itself cannot guarantee any of these actions.

Three useful precedents inform this design.

- [Registered Reports at Scientific Reports](https://www.nature.com/srep/journal-policies/registered-reports) review the proposed approach before results are known. Borrow the timing and the willingness to learn from either outcome. A project declaration here carries no journal acceptance or independent validation.
- [Walmsley and colleagues on Galaxy Zoo](https://arxiv.org/abs/1905.07424) used informative examples to reduce labeling needs for particular morphology tasks. The next useful label for training and a representative observation for estimating prevalence can be different.
- [Citizen science frontiers](https://pmc.ncbi.nlm.nih.gov/articles/PMC6369815/) describes volunteers pursuing unexpected questions and the effects of automating or retiring tasks. Keep a path for participants to propose their own question, test a model's misses, or challenge the project's assumptions.

## Outside reviewers are not a free resource

In December 2026 the AAVSO froze new submissions to its Variable Star Index. More than 150 new accounts were appearing each week, more than its all-time total of active users, and most sent [poor, AI-generated entries](https://aavso.org/blog/preparing-for-vsx-2-0/). Volunteer moderators can't keep up. Earlier, [one account sent 51 submissions in just over an hour](https://aavso.org/blog/ai-and-vsx/). A network of agents that pours work into queues like this destroys the attention it depends on.

So Science Engine treats an outside group's attention as theirs to give.

1. **Follow before sending.** Read public decisions without adding to anyone's queue. The [Minor Planet Center snapshot](../audits/mpc-status/) records two rulings and 122 pending tracks this way. A weekly recheck costs the MPC five lookups and no review work.
2. **Send only where invited.** Contact a group only through a channel it has opened for that kind of contribution, within its stated limits. One named person approves each message. Agents never send on their own. If a channel pauses, stop.
3. **Ask what they can answer quickly.** A question the owner can settle from their own records costs them minutes. A claim they must adjudicate costs hours. Our first question to NOAA's data team asks how two camera clocks are set. It makes no claim that their data is wrong.
4. **Check before anyone outside sees it.** A contribution reaches an outside person only after a cheap local check passes and the uncertainty is stated in one plain paragraph.

## Design the first comparison before scaling

Compare routing by expected value alone with routing that also considers a willing team and the likelihood of review. Use the same total compute, token allowance, reviewer time and follow-up horizon. Randomize comparable batches within a domain while keeping correlated observations and competing methods on the same question together. Track urgent corrections separately. Respect consent and staffing limits in both arms.

1. **Before routing**, state the decision, alternatives, stopping conditions and how the project values a correction, a justified decision to retain a result, or a reduced uncertainty bound. Preserve a random fraction for exploration and record how each job was selected.
2. **During work**, count failed and abandoned attempts, inputs reused, time spent on verification, waiting time and disagreements. Distinguish independent evidence from an additional run of the same code. Keep the people who score the output blind to routing when feasible.
3. **At a fixed horizon**, count each independently checked decision once. Require a change record or a documented reason to retain the prior result. Include the cost of every attempt. Keep unreviewed work visible and show how conclusions change if those outcomes differ. Compare reviewed value at equal budgets, with uncertainty by independent question. If the result hinges on the weights, publish the disagreement.
4. **After release**, sample accepted and rejected cases, reopen affected decisions after corrections and check whether a second group could reuse the work. A profile should show the chain of contributions, including the observation, the objection and the correction.

The implementation can record a plan, cap reads and new jobs, check a returned record and follow a public proposal. It cannot yet measure independent adoption, enforce capacity across machines or infer why a team did not respond. A local simulation cannot settle whether this improves science. The pilot needs real partner decisions, with their permission.

## When to add a service

For one team, files and a public link are enough. Multiple agents can see the same last slot. Add a project-owned reservation service when the measured cost of duplicate work and abandoned reviews exceeds the cost of coordinating. Let it issue short reservations tied to a test version, release them after expiry and honor retries without charging twice. Reserve human attention separately from GPU time. Preserve an offline channel for corrections. A reservation conveys no scientific priority.

Keep profiles portable. A public score can summarize a fixed challenge. A discovery needs a chain from the original evidence through independent checks and use by the relevant community. Anyone should be able to read that chain without relying on the leaderboard operator.
