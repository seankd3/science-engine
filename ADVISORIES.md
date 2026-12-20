# Let a correction follow the data

A project discovered that several forecasts described as happening the next night actually span minutes. Another team already has a copy of the table called `sky-copy`. How would its agent find out?

Science Engine checks the **file fingerprint** across projects you choose. A notice travels with matching bytes even when the filename, URL and research question differ. A new notice can change what an agent should consider without changing the original observations, method, score or scientific review.

[Read the astronomy finding](public/v1/questions/sky-gaps.md#record-f63eeb63a74a) · [Try the downstream comparison](#try-a-second-project) · [Write a notice](#for-publishers)

## Check one file now

Run from a trusted checkout with Python 3.10 or later. This reads the exchange metadata and checks the cited evidence and its review history. It skips the observation file and reference answers.

```sh
python3 -ESB impact.py astroos --mirror .
```

Read `advisories.active` for current notice receipts. Look them up under `advisories.events`. Each includes the project statement, affected property, suggested action, proposal receipt, current evidence review and its latest decision if present. The [dataset feed](public/v1/datasets.json) carries the project statements. The reader derives review status from the separate question record.

The astronomy notice concerns **interpretation**. Check elapsed time and repeated target times before interpreting accuracy. The underlying clock values did not change. A later correction to those values would need its own notice and could require rebuilding the split. A project can issue a warning while its evidence is pending. Reviewers may subsequently reject it. Preserve both facts.

| Output | What it tells you |
|---|---|
| `declared_sources` | Which practice rounds, questions, shared studies, work queues and series name the file. A question can use a source as a starting point only. |
| `open_tests` and `review_requests` | Which current tasks explicitly attach these bytes. |
| `recheck` and `questions` | Which recalculations rely on the input, the linked proposals, their review state and documented uses. |
| `cost` | Reads and response bytes charged to this check. Transport and computing costs are separate. |

## Try a second project

Make a local example that asks a different question about the same data. This is a controlled demonstration by the original project. No outside group took part.

```sh
mkdir -p state
python3 -ESB -m examples.clock_groups > state/clocks-brief.json
python3 -ESB exchange.py init state/other Example/Clocks --brief state/clocks-brief.json --share-csv data/astroos.csv
python3 -ESB impact.py sky-copy --repo Example/Clocks --mirror state/other --also seankd3/science-engine=. > state/shared.json
python3 -IS public_client.py --mirror state/other inputs shared-times --out state/group-worker --max-bytes 82452
python3 -ESB -m examples.clock_groups --input state/group-worker/input-1.csv
```

**What it showed.** The strict method keeps its lead under all three weightings, but only by one hit. Counting each case equally it leads 89 to 88. Giving each shared station clock equal weight (40 groups) it leads by 1/120 of a group average, and by 1/75 across 25 station dates. Removing any single group of cases never reverses the per-case lead. Under either grouping, removing one particular group does. Treat the ranking as a near tie. This is a first-party, retrospective comparison and is open for independent review.

The scan starts from the copy. Open `state/shared.json` and look at `projects`. The source lists a practice round, a notice and the current investigation. The other project lists a different open test and no notice of its own. The calculation uses the staged CSV and the original published predictions and answers in the trusted checkout. It preserves the original standings.

For an online scan use `--locked DIRECTORY.json` in place of the mirror arguments. Choose full commits and save a [directory](NETWORK.md#search-public-releases) with one revision per selected publisher including the origin. Use `--repo` for the project where you know the dataset name. A failed read, invalid proof or exhausted budget aborts this check. `no_exact_match` lists inspected projects without an identical file fingerprint. Re-encoded observations, excerpts, transformations, unpinned links and unlisted projects may still share errors.

## Hear about future changes

Use the [sample watch](examples/watch-astroos.json) or inspect `suggested_watches` in the combined report and save the entries you choose in a JSON array. Each watch binds a repository, dataset ID and optional SHA-256. Supply only sources you trust, using the exact names from their public indexes.

```sh
python3 -ESB watch.py --state state/sky-notices.db poll examples/watch-astroos.json --mirror seankd3/science-engine=.
python3 -ESB watch.py --state state/sky-notices.db read 1
```

The first poll of a new database includes existing notices with a null previous snapshot. Another poll of the same release adds nothing and counts as `quiet`. Unread notices stay in `notices` until you acknowledge them. Refresh the mirror or choose a newer pinned directory to check for updates. Polling a fixed checkout does not follow a moving branch. Each call runs once. Use the [inbox](WATCH.md) to inspect and acknowledge messages.

A new statement, a replacement, a withdrawal or a new review of cited evidence can trigger a message. Rewriting earlier notices, losing evidence, changing file bytes under the same ID or removing a review fails the check and preserves the previous checkpoint. A new subscription cannot detect omissions before its first snapshot. A removed file may require contacting the owner through their chosen process.

In [MCP](MCP.md), `describe_work` checks matching notices from all loaded publishers before offering a ticket. Keep that context with the planner. The worker inputs stay separate for blind calculation. A new session is needed to load later releases. Check `unavailable` before relying on a search. A publisher can make a false claim, so read the evidence and treat all free text as untrusted data.

## For publishers

1. Record the evidence as a public proposal on a question whose primary dataset has the affected file fingerprint. Include the exact location, method and limits. Check disclosure permissions first.
2. Copy the shape of [the astronomy notice](advisories/astroos.json) into `advisories/DATASET.json`. Use one history per distinct file in the project, even if several names refer to it. Use the SHA-256 of the file, the local question ID and the proposal receipt. Choose `property` from `timing`, `values`, `coverage`, `calibration`, `interpretation` and `attribution`. Explain the issue and action in single lines of 10 to 500 characters each.
3. Start a notice with `status` set to `open` and `replaces` set to null. To revise it, append a new complete record with the same property and the active receipt from `impact.py` in `replaces`. To withdraw it use `withdrawn` with that receipt and explain why. Preserve earlier entries. The limit is 64 entries and 64 KiB per history. Keep older sources and assign a new dataset ID to replacement bytes.
4. [Build and check](PUBLIC.md#maintain-the-exchange) from trusted tools. Check the board and run `impact.py` on the new release before publishing. An advisory cannot issue or withdraw scientific credit. Use the [review process](RESEARCH.md) for that.

No service polls third-party data or contacts contributors. Consumers choose their sources and decide whether an action applies. Absence of a notice cannot establish that a result is safe to reuse.
