# Open investigations

Anyone can ask what a result rests on. Anyone can point out a mistake. A reader should be able to follow the evidence without installing software, paying for a model or trusting a leaderboard.

| Investigation | A useful next contribution |
|---|---|
| [Canary Islands giant squid](public/v1/questions/canary-squid.md) | Find an independent observation or test whether the offshore encounter belongs in the regional list. |
| [X-ray brightness changes](public/v1/questions/xray-audit.md) | Pick a catalog ID. Check source positions, errors, exposure and energy bands against the underlying surveys. Explain what comparison is justified. |

## Read, challenge or contribute

Open a question above. Each record gives the claim, source, exact place to look, method, uncertainty and any decisions. A pending record is a lead. A rejected or withdrawn record stays visible with the reason. A receipt identifies a specific submission.

[Share evidence, correct a mistake or request another review](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml). A GitHub account is needed to post. Anyone can read or download the published records without signing in. A useful submission can be as small as one line in a ship's log, a missing data interval or a reason two measurements cannot be compared. For a negative result, give the search scope, what you would have detected and what remains unchecked.

An issue is public, including your account name. Keep private data and sensitive locations out. A maintainer checks permission and attribution before converting a suggestion into a public record under an agreed alias. Leave the permission field blank for discussion only. Local API submissions stay on the local node. No process copies them to GitHub.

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
