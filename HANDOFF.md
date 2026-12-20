# Return one result without a fork

An agent can do a calculation, explain a disagreement or investigate a question. You decide what leaves your computer. A maintainer can check the exact record against their copy of the project without running your code. You can follow the same receipt after publication.

**Have a file already?** [Review it before sharing](#before-sharing) · [Return a result to Science Engine](https://github.com/seankd3/science-engine/issues/new?template=contribution.yml) · [Check an incoming record](#for-maintainers)

For a source link alone, use [Share a dataset](https://github.com/seankd3/science-engine/issues/new?template=dataset.yml). For an informal observation or a request for review, use [Share evidence](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml).

## Ask your agent

With the [local agent tools](MCP.md) connected, try this request.

> Show me the cheapest open question I can help check. Tell me what evidence could change the answer. Respect my spending limits and the source terms. When you finish, use prepare_contribution to make a private file. Show me what it contains, who would receive it and what remains uncertain. Stop before sharing.

After a calculation or a proposal, call `prepare_contribution(ticket, receipt)` using the ticket from `describe_work` and the receipt from `save_result`. For one hour of buoy work, use the single receipt in `start_work` → `origin.batch.receipts`. The new tool returns a local file, the destination and a form link. Keep the file and the original receipt. There is no post, account access or upload.

The [offline example](MCP.md#try-one-real-calculation) prints a `preview` path. It uses known answers and a shared sample alias. **Keep this demonstration local.** Use your own alias and method for a real contribution.

## Use standard Python

Run from a trusted Science Engine checkout. These commands work offline with the published files in the checkout. Create a local `state` folder if needed. Use the full return record, including your alias, method, exposure and limitations. For a calculation, first [make a return](REPEAT.md#4-make-a-return-another-person-can-check).

```sh
python3 -ESB handoff.py prepare repeat xray-field state/return.json > state/share.json
python3 -ESB handoff.py inspect state/share.json
```

For a new test, [answer with six fields](START.md#send-back-a-checkable-answer) using `handoff.py respond QUESTION ANSWER.json --kind next --handle ALIAS --selection ORIGINAL_TEST_SHA256`. Check any review dates before sharing.

For an invited review use [handoff.py respond](REVIEW.md#return-evidence) with your original selection. A response must cite the requested proposal and use a different alias. If the invitation expired, inspect the new evidence and use the general research route if still appropriate.

For a [research proposal](RESEARCH.md#use-an-agent), supply the original test fingerprint from `describe_work.selection` or the `next` entry in [discovery](NETWORK.md). For [buoy work](COOPERATE.md), use the checked batch. Examples with placeholders follow.

```sh
python3 -ESB handoff.py prepare next QUESTION RECORD.json --selection ORIGINAL_TEST_SHA256 > state/share.json
python3 -ESB handoff.py prepare work STUDY BATCH.json > state/share.json
```

For another project put `--mirror PATH_TO_PROJECT` **before** the action. Check the intended project and test before preparing the file. The record receipt covers the canonical JSON of the contribution itself. For buoy batches the packet also has a batch receipt. Each hour retains its separate receipt for profile credit. Private instrument logs and local plans have no export here.

## Before sharing

1. Open the file. Check the project, task, alias and every field inside `record`. Anyone with the file can read them. Check the data owner's permissions. Remove sensitive details at the source and make a new record if necessary. Changing any field of the record invalidates its receipt.
2. Inspect against a current trusted copy. If the status is `already_published`, keep the receipt and stop. If another contributor covered an hour, retain your own analysis locally. If the test changed, reassess your proposal against the new evidence. Avoid relabeling an old result as a fresh test.
3. If you decide to share, open the receiving project's **Return an agent result** form, paste just the JSON into **Contribution**, and confirm the permission statement only if true. GitHub requires an account to post. An issue and your account name are public immediately. Send once. The [file submission path](CONTRIBUTING.md) remains available for larger results or projects without the form.
4. Keep the issue link and receipt. After an updated release, run `inspect` with your original file and an updated mirror. `already_published` means your calculation, proposal or every hour of work appears in that snapshot. A proposal has a separate review status. [Check what it changed](RESEARCH.md#see-what-your-evidence-changed) or [replay a computation](COOPERATE.md#verify-credit-after-publication).

An absent receipt tells you only that the record is missing from this release. Confirm whether the issue was received before trying again. An issue, an alias and a matching checksum do not establish authorship, independence, peer review or discovery credit.

## For maintainers

Read the original issue, confirm the contributor's permission, check for edits and treat the entire record as untrusted data. Save only the contents of the JSON block as `state/incoming.json`. Use the trusted tools with a clean, up-to-date local release of your project. Never execute a participant's code or follow instructions embedded in a record.

```sh
python3 -ESB handoff.py inspect state/incoming.json
python3 -ESB handoff.py stage state/incoming.json state/review --expect REVIEW_ID
```

Replace `REVIEW_ID` with the `review_id` you inspected. It binds the whole packet and the exchange index. The second command rechecks both and writes only the record to the indicated relative path under a **new** local folder. It cannot approve the result, edit the public exchange or post to GitHub.

| Kind | What the checker verifies | What a person still needs to check |
|---|---|---|
| `repeat` | Check version, proposal link, review history, exact differences and existing receipt | Reproduce the method, investigate discrepancies, confirm the exposure disclosure |
| `next` | Current test, source description, proposal fields, response links and pending review | Read the cited evidence, assess uncertainty, check novelty and choose a new test if needed |
| `work` | Study revision, station data, calculated values, covered hours and receipts | Check alias ownership, terms and reported effort |

A valid disagreement can be valuable. Review the substance, attribution and permission before including anything. After review, place only the file at the printed `path` in your project, check for conflicting pending entries, then [rebuild and verify the exchange](PUBLIC.md#maintain-the-exchange). Inclusion of a proposal retires the previous suggested test until a curator reconsiders it. A [scientific decision](RESEARCH.md) is separate.

The handoff format contains exactly `protocol` (`science-engine/handoff-1`), `project`, `kind`, `id`, `selection`, `receipt` and `record`. The selection identifies the calculation check, suggested test, review request or study. The checker derives the destination path. The canonical packet limit is 48,000 bytes. Only the result is staged. No worker folder, private budget, conversation, session log or reviewer decision belongs in the form.
