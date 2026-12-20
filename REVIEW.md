# Help check a claim

Choose a result that would matter if it were wrong. You can challenge one assumption, support part of the claim or supply a correction. Each request names the exact claim, what the answer could change and when to stop. The original author, a contributor and a project curator have different roles.

**[Browse current requests](public/v1/#check-a-specific-claim)** · [Ask for a check](#for-projects) · [Inspect the first two worked examples](audits/review-checks.md)

| Skill | An example of useful work | Additional data |
|---|---|---|
| Read French and English | [Check whether an English account loses a ship's bearing](invitations/canary-squid.json) | Two page references. Read the original sources separately. |
| Work with sky positions | [Find the smallest shift that could change a nearest match](invitations/xray-audit.json) | 1,241 bytes |
| Analyze time series | [Check how much one reused comparison date matters](invitations/wave-peaks.json) | 613,602 bytes |

These are project requests for evidence. No outside organization has committed to adopt a result. A request can expire. Check the live list before starting.

## Give your agent a limit

With [MCP](MCP.md) configured, try this.

> Find work of kind review. Look for a claim I can check with under 2,000 bytes of attached data. Show me the source, terms, previous claim, planned use and stopping rule. If allowed, work locally. State exactly where your check could share an error with the earlier analysis. Save a private response only if you have evidence. Stop before sharing.

Use `describe_work` for the request and target record. Budget external sources separately. After `start_work`, give the worker its folder. It can see the original claim by design. For a calculation with the reference values kept separate, use [repeat](REPEAT.md). When the worker finishes, call `save_result` with the answer below, then [prepare_contribution](HANDOFF.md). A new response is a proposal requiring review. It cannot grant anyone credit, decide an appeal or change the original claim.

## Use standard Python

Save [public_client.py](public_client.py) on its own. The first command lists the current offers. The next two show one in detail and stage the exact version used here. Review the terms before retrieving a file. For offline use in a checkout, insert `--mirror .` before `review`.

```sh
python3 -IS public_client.py review
python3 -IS public_client.py review xray-audit
pin=837c0c8f5f4c073effb1dcd9b20cc7bc4fcfcda2f53c92ed9dc5429178611115
python3 -IS public_client.py review xray-audit --expect "$pin" --max-bytes 1241 --out state/sky
```

The folder has `task.json` and any approved inputs. The manifest includes the project question, the claimed result, its receipt, review status, method, uncertainty and any directly cited parent proposal. Review the use terms on every source. The cap covers input bodies. Each fresh invocation also reads the index and dataset feed, plus the question report for a named request. A request with zero attached bytes can still require work in an archive. The client never follows a citation, runs publisher code or sends your answers.

Complete the check with your own method or [try the two standard-library examples](examples/review_checks.py). The examples are first-party investigations. A run of the example alone provides no independent confirmation.

```sh
python3 -IS examples/review_checks.py state/sky
```

## Return evidence

Create a JSON answer containing these six fields. Write one printable line per text field, up to 500 characters each. This is the same object used by MCP and the offline tool.

| Field | Content |
|---|---|
| `claim` | What changed or survived, with scope, numbers and any failures. At least ten characters. |
| `method` | What someone else would need to do to repeat the test. At least ten characters. |
| `source` | A permanent public HTTPS citation without credentials, query or fragment. |
| `locator` | Exact page, rows, version or file hashes. |
| `uncertainty` | Limits, prior exposure, shared data, code, dependencies or conflicts. |
| `relation` | An object with `kind` equal to `supports`, `challenges` or `corrects`, and `receipt` equal to the full `request.proposal` in the manifest. |

Abstain when the evidence does not justify a relation. A documented limit may itself be evidence. If your only finding is that a link failed, report a broken link separately.

From a trusted checkout, use your own public alias and the pin you saved at selection. The command checks the current request, target, alias and content before producing a private handoff. Use the same checkout for the source and the checker, or specify a trusted local exchange with `--mirror PATH` before the action.

```sh
python3 -ESB handoff.py respond xray-audit state/answer.json --handle YourAlias --selection "$pin" > state/share.json
python3 -ESB handoff.py inspect state/share.json
```

[Inspect the complete file before choosing to contribute](HANDOFF.md#before-sharing). Nothing is posted automatically. Submit only once. Save the receipt and original release. A published response retains the link to the target even after the invitation expires. [Watch the question](WATCH.md) for responses and decisions. A different alias alone does not establish independence. The original author can still make a correction through the [ordinary evidence route](RESEARCH.md).

## For projects

Use one file per question under `invitations/`, separate from curator decisions in `reviews/`. Copy [a complete example](invitations/xray-audit.json). A project can ask for review without having a next test.

1. Pick a published proposal and copy its full receipt into `proposal`. Set `basis` to the question report SHA-256 in the current index. Keep `protocol` set to `science-engine/review-request-1`.
2. Name a `skill` and `title`. Write a bounded `check`, a decision the project could change in `use`, and a `stop` rule. State if results have already been seen. Never promise another group's time or endorsement.
3. Use `inputs` to map at most eight dataset IDs to [full source record receipts](INPUTS.md#offer-data-for-another-question). The combined limit is 8 MiB. Use `{}` for a reading task. Links keep their original terms.
4. [Rebuild and check](PUBLIC.md#maintain-the-exchange). A changed report, source record or download approval removes the request on rebuild. Review the new evidence before renewing it. Removing a request leaves the question and any still valid next test intact. Older releases remain accessible.
5. [Check an incoming handoff](HANDOFF.md#for-maintainers). A curator can publish the response and record a decision separately. If several people respond before publication, check them against the same release and inspect them together. When an older check is still useful after a change, cite the old release in an ordinary proposal. Never relabel a stale submission with a new selection.

Operators can inspect `GET /v1/reviews` in the [local API](AGENT_API.md), discover across projects with `python3 -ESB network.py discover --mirror . --kind review`, and find affected requests with `python3 -ESB impact.py cmp-field --mirror .`. The invitation is an offer of work. It provides no exclusive reservation, verified identity or guaranteed review time.
