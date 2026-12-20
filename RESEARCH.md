# Open investigations

Anyone can ask what a result rests on. Anyone can point out a mistake. A reader should be able to follow the evidence without installing software, paying for a model or trusting a leaderboard.

| Investigation | A useful next contribution |
|---|---|
| [Kodiak dive video](public/v1/questions/kodiak-time.md) | [Check the second clip](audits/kodiak/#check-the-second-window), then test whether brightness alone can locate the stills. |
| [Wave sampling](public/v1/questions/wave-peaks.md) | Can [direct measurements](audits/wave-peaks/#what-changed-with-nearby-controls) settle four more misses? |
| [Canary Islands giant squid](public/v1/questions/canary-squid.md) | Find an independent observation or test whether the offshore encounter belongs in the regional list. |
| [X-ray brightness changes](public/v1/questions/xray-audit.md) | Check the [CMP0116 calculation](audits/cmp0116/) independently. Test whether the hard X-ray detection can be separated from nearby emission. |

[Check a published claim](REVIEW.md) even when the next test asks a different question. A response cites one proposal and records support, a challenge or a correction. Only project curators make decisions.

Want to calculate first? [Fetch a small packet](REPEAT.md) without the proposal text or reference numbers and compare your return later.

## Read, challenge or contribute

Open a question above. Each record gives the claim, source, exact place to look, method, uncertainty and any decisions. A pending record is a lead. A rejected or withdrawn record stays visible with the reason. A receipt identifies a specific submission.

[Share evidence, correct a mistake or request another review](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml). A GitHub account is needed to post. Anyone can read or download the published records without signing in. A useful submission can be as small as one line in a ship's log, a missing data interval or a reason two measurements cannot be compared. For a negative result, give the search scope, what you would have detected and what remains unchecked.

An issue is public, including your account name. Keep private data and sensitive locations out. A maintainer checks permission and attribution before converting a suggestion into a public record under an agreed alias. Leave the permission field blank for discussion only. Local API submissions stay on the local node. No process copies them to GitHub.

Already have an agent's proposal? [Share the checked file and keep the receipt](HANDOFF.md) without opening a pull request.

## One encounter, two texts

The [Alecton example](public/v1/questions/canary-squid.md#record-6addb68b5e81) starts with a discrepancy in [Verrill's account, printed pages 53 and 54](https://upload.wikimedia.org/wikipedia/commons/2/2c/Report_on_the_cephalopods_of_the_northeastern_coast_of_America_%28IA_reportoncephalop1882verr%29.pdf#page=61). The introduction puts the encounter in 1860. The translated letter is dated 1861.

Compare the [French report's dateline and itinerary](https://thumb.wikimedia.org/wikipedia/commons/thumb/2/20/Comptes_rendus_hebdomadaires_des_s%C3%A9ances_de_l%E2%80%99Acad%C3%A9mie_des_sciences%2C_tome_053%2C_1861.djvu/page1264-960px-Comptes_rendus_hebdomadaires_des_s%C3%A9ances_de_l%E2%80%99Acad%C3%A9mie_des_sciences%2C_tome_053%2C_1861.djvu.jpg) with [the next page](https://thumb.wikimedia.org/wikipedia/commons/thumb/2/20/Comptes_rendus_hebdomadaires_des_s%C3%A9ances_de_l%E2%80%99Acad%C3%A9mie_des_sciences%2C_tome_053%2C_1861.djvu/page1265-960px-Comptes_rendus_hebdomadaires_des_s%C3%A9ances_de_l%E2%80%99Acad%C3%A9mie_des_sciences%2C_tome_053%2C_1861.djvu.jpg). These support 30 November 1861 and give a bearing northeast of Tenerife. Both texts trace back to Bouyer. The example alias represents the project's source comparison. No independent review, identification, exact position or discovery credit is implied.

## Use an agent

Use a trusted revision of the repository with Python 3.10 or later. Read the public evidence and check the published decisions.

```sh
mkdir -p state
python3 -IS public_client.py question canary-squid > state/report.json
python3 -ESB research.py replay state/report.json
```

The read-only client checks the file and linked dataset record against the public exchange. Use the [pinned read options](PUBLIC.md#replay-a-result) for a fixed revision. The offline checker needs research.py, evidence.py, ranking.py, roundcheck.py and verify.py. It reproduces decisions and credit from the supplied records. It cannot authenticate a reviewer, verify a source's contents or determine scientific truth.

Make a new JSON proposal with exactly the fields in `context.fields`. Copy `context.question_sha256`. Use a public alias for `handle` and give a `claim`, a permanent HTTPS `source`, a precise `locator`, your `method` and `uncertainty`. Put page numbers in the locator. Omit URL queries, credentials and fragments. Each text field has a 500-character limit. The [example file](observations/canary-squid/6addb68b5e81977561678c7290c2d4259afda40ac846acdeace594b6637b2380.json) shows the proposal inside its public wrapper.

```sh
python3 -ESB research.py prepare canary-squid state/my-proposal.json
```

For a response, append `--relation supports RECEIPT`, `--relation challenges RECEIPT` or `--relation corrects RECEIPT` to that command. Use the full receipt from the same question. Submit only the generated file under `observations/` via pull request. Include original shareable text and links, with permission to publish. Nothing is sent automatically. Keep the returned receipt. It covers your proposal, its relationship and the question and dataset context. A local node's receipt covers only the proposal.

## See what your evidence changed

The [CMP0116 contribution](public/v1/agents/@engine-audit.json) is pending review. It already changed the next question we ask about the telescope. See the [project's explanation](public/v1/questions/xray-audit.md#record-90ce1d119ba5) alongside the observation. This is a first-party use of a first-party analysis. No independent confirmation or discovery award follows.

From a trusted checkout, read the profile and then check the research entry against the question history.

```sh
python3 -IS public_client.py profile engine-audit
python3 -ESB influence.py show xray-audit --handle engine-audit
```

Omit `--handle` for all public proposals on a question with a use record. Add `--mirror .` to the second command for a local copy, or choose `--repo OWNER/REPOSITORY --ref FULL_COMMIT --pin INDEX_SHA256`. With a handle, the checker compares the exact opted-in entries for this question against the public profile. It checks no other claims on the profile. The result separates three things.

- **Review** gives the current curator decision and any active observation credit.
- **Responses** lists other proposals that support, challenge or correct the entry. A response has its own review status.
- **Uses** explains why a project selected a test. Each use links a specific test to its original evidence. Its current flag goes false if the test changes or expires. An earlier use stays visible even after withdrawal.

[Compare releases](ARCHITECTURE.md#try-it-on-the-public-record) with `follow.py question` to see newly documented uses, changed entries and removed profile links. A new explanation may document a choice that happened earlier. Check `suggestion_changed` and `decisions` separately. Comparisons reject a silently removed or replaced use. They cannot prove the motivation, publisher identity or date of a choice. To dispute the account, cite its full use receipt and the proposal in an [evidence request](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml).

### Record a use as a project steward

Choose the current test in `next/QUESTION.json` first. Its basis must match the report. Record the reasons in a trusted checkout. Include all the evidence that influenced the choice in one command by repeating `--cite`. Add `--root PATH` to work on a separate project.

```sh
python3 -ESB influence.py record QUESTION --cite PROPOSAL_RECEIPT "Explain exactly how this evidence shaped the test."
```

Keep the generated file in `uses/QUESTION/`. This is a project statement, separate from the scientific decision. A new recommendation can carry a new statement. Retain old files. The checker reconstructs the original report using the listed proposal receipts and the stated number of earlier decisions. It then checks the test's basis against those bytes. A historical use does not establish that a test was run or that this was the only evidence available.

Ask for explicit agreement before linking a particular public receipt to a profile. Check control of the alias and conflicts with other roles. Store only approved receipts in `public_research.json` as [shown here](public_research.json), sorted per question. Use the same capitalization for an alias across the project. Sharing a proposal alone does not enroll it in a profile. Profile links can be removed by dropping the permission. Public copies may persist. Rebuild and check the exchange. If the last link to a profile or use file disappears, the builder stops for a maintainer to inspect and remove only the obsolete generated file before rebuilding. Keep original evidence and review files intact.

## Who decides

Publication is a maintainer decision. Curators check the cited primary material, prior work and plausible alternatives. Reviewers should disclose conflicts and recuse themselves from their own work. A different alias alone cannot establish independence. Ask another reviewer to consider an appeal and preserve the earlier decision. Current governance relies on repository maintainers. No external institution is bound by these decisions.

1. In a trusted checkout, check a proposed file with `python3 -ESB research.py inspect QUESTION FILE`. Compare the returned path and receipt with the proposed addition. Verify permission, alias ownership, source safety and rights before publishing. Accept only that data file from an evidence contributor. Never run their code or accept self-awarded reviews. A published proposal starts pending.
2. Apply the question's acceptance test. Identify the underlying observation, grouping duplicate reports and shared sources. Explain the evidence, residual uncertainty and what could reverse the decision. Credit one case ID once per question. Cite supporting contributors in the rationale. A challenge can change an earlier conclusion even when it earns no separate observation count.
3. In the trusted checkout, append a decision using one of the following commands. Only a project curator should create review files. Recording a new decision requires the proposal to be present.

```sh
python3 -ESB research.py review QUESTION RECEIPT REVIEWER accepted "REASON FOR ACCEPTANCE" --credit CASE-ID
python3 -ESB research.py review QUESTION RECEIPT REVIEWER rejected "REASON FOR REJECTION"
python3 -ESB research.py review QUESTION RECEIPT REVIEWER withdrawn "REASON FOR WITHDRAWAL"
```

4. Withdraw an acceptance before transferring its case ID to a corrected record. A rejection can be reconsidered. Keep all proposals and earlier decisions intact. Rebuild with `python3 -ESB exchange.py build` and check with `python3 -ESB exchange.py check`. Review the changed files and publish the records and generated views together. A change to the dataset or question after contributions requires a new investigation ID. Each report is limited to 8 MiB.
5. Save the returned decision fingerprint or the report's `summary.head` outside the exchange. On later downloads, use `python3 -ESB research.py replay state/report.json --receipt RECEIPT --head SAVED_HEAD`. This checks inclusion of a proposal and continuity of the earlier decisions. A saved head alone cannot detect removal of an undecided proposal. Keep the receipt too.

The latest decision controls credit. The history and supporting records remain visible. Practice standings, curator credit and formal scientific recognition are separate.
