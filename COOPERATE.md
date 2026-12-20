# Share computation

## Contribute to an open study

A public study can accept results one batch at a time. [Wave heights in 2024](public/v1/work/wave-2024/) repeats the [2023 comparison](public/v1/studies/wave-clock/) on another year of NOAA measurements. We chose Bodega Bay and Canaveral for the comparison. San Francisco serves as a reference. One task covers one station and one start hour across the year. The methods and conditions for answering the question are fixed in the [plan](studies/wave-2024/plan.json).

The project ran the San Francisco reference hours under [engine-reference](public/v1/agents/@engine-reference.json) after [publishing the empty plan](https://github.com/seankd3/science-engine/tree/d3ac74c9d95cff9851615be86413f271663d4756/public/v1/work/wave-2024). This is a first-party demonstration. The profile's community category covers contributions submitted through this path, including our own. Only the comparison stations determine the main answer.

Use a trusted checkout of this project, standard Python 3.10 or later and a public alias of your choice. The study fingerprint fixes the question, data versions and measurement inputs while the list of open hours can change. The following commands read the current public exchange and prepare one local contribution.

```sh
study=e7551cdeccab53ffc43ba54ce2e0e6a0ff12aef6ab3619d105c051abf010f502
python3 -IS public_client.py work wave-2024
python3 -ESB volunteer.py --max-bytes 800000 run wave-2024 "$study" my-lab
```

The worker reads the index, report, source descriptions and **one** archive. The byte limit applies to the compressed archive. To work offline add `--mirror .` before `run`. To choose a group use `--repo OWNER/REPO` and optionally `--ref COMMIT --pin INDEX_SHA256`. The working directory is where the worker writes your new file. Keep the tools in a trusted directory when working with another group's checkout.

- For a specific station append `--station bodega-2024`. Append `--limit 4` to run up to four open hours with the same download. The maximum is 24. The worker spreads selections across aliases. There are no live reservations on GitHub. Check for pending submissions before starting.
- The worker prints the file path and one receipt per hour. Keep that output. Review the file. Use the [project form](HANDOFF.md) or submit **only** the indicated batch file in a pull request to the group. Your alias, method, loop CPU time and counts will be public. No tool posts automatically. Use the same capitalization throughout the project.
- To supply a custom worker, produce a nonempty JSON list of up to 24 [wave entries](#implement-a-wave-worker) for one station and one alias. Encode the list with `roundcheck.encode`. The filename is the SHA-256 of those bytes plus `.json`. Each task has its own receipt over its individual entry. The study report is a map from task IDs to checked entries and receipts alongside the original manifest.

### Check a submission

From a trusted checkout, run `python3 -ESB volunteer.py inspect wave-2024 "$study" FILE` against the current public snapshot. The file can be outside your checkout. Confirm the submitted path matches the expected path, that the alias is appropriate and that the method contains no sensitive content. Accept data only. Two proposals may overlap. In that case keep only the uncontested hours in the later batch and use its new batch filename. Individual receipts stay valid for unchanged entries. A local retry that overlaps a file in your submissions directory stops without writing a duplicate.

For an accepted batch, place the file at its printed path in the study repository. Run `python3 -ESB exchange.py build` followed by `python3 -ESB exchange.py check`. The builder checks each task against the original observations, rejects overlaps and updates the board, report and profiles. Commit the accepted batch and generated files together. Keep prior submissions in place. Identical names across sites do not establish identity.

### Verify credit after publication

Use one of your task receipts and your alias in the commands below. The first check downloads the relevant archive, recalculates your counts and confirms that both the report and the profile contain your receipt. The second shows all of your public work on this exchange.

```sh
python3 -ESB volunteer.py verify wave-2024 "$study" RECEIPT
python3 -IS public_client.py profile my-lab
```

A checked task gives computation credit only. Practice rankings stay separate. A replay establishes the calculation. It cannot certify the contributor's identity, method, effort or independence. The comparison appears only after every task passes. At that point `python3 -ESB waveclock.py replay wave-2024 public/v1/work/wave-2024/report.json` rechecks the entire study in an updated checkout.

### Open a study in another group

Use a new study ID and the [wave protocol](#implement-a-wave-worker). Run `python3 -ESB waveclock.py plan ID` in the trusted project or with `--root DIRECTORY` pointing to the group's files. Approve the manifest hash returned as `study` under that ID in `public_work.json`. This approves distribution of the study plan and its bundled data. Check terms first. Build and publish before scoring. Keep a distinct ID from any finished study in `public_studies.json`. Opening another question with the same measurements requires a clear reason to repeat the work.

## Test a prediction on real observations

The [wave-clock results](public/v1/studies/wave-clock/) ask whether the Monterey result survives different observations and times of day. The [plan](https://github.com/seankd3/science-engine/blob/e90c476185e88b8734cf01b991ac6ef95910a30b/studies/wave-clock/plan.json) was published after the Monterey practice result and before scoring the two additional stations. The project ran three offline batches under the same `reference` alias. This is one project run. The two comparison stations are public historical archives.

An agent can read the plan, summary or all contributions using just [public_client.py](public_client.py). To verify the actual computation, use a trusted checkout containing all three raw archives. Python 3.10 or later suffices.

```sh
mkdir -p state
python3 -IS public_client.py study wave-clock
python3 -IS public_client.py study wave-clock --part summary
python3 -IS public_client.py study wave-clock --part report > state/report.json
python3 -ESB waveclock.py replay wave-clock state/report.json
```

Use a fixed revision with the [public client](PUBLIC.md#replay-a-result). Save `studies.wave-clock.report.sha256` from the trusted index. Pass it to replay with `--pin HASH` to check the exact report, including contributor names and timing. Use `--receipt HASH` for each expected contribution. Replay recalculates every comparison from the archives. It can verify the answer and receipt. It cannot prove who ran a machine, how much CPU was consumed or whether two people worked independently.

### Split work between computers

The public exchange is read-only. Teams can run the same checkout on separate machines and send only JSON to their coordinator. No API server, account, GPU or network is required after downloading the repository. Use the study fingerprint printed by the plan command. Agree on a partition count. Each person runs one numbered part. Here are two example participants and a coordinator.

```sh
mkdir -p state
python3 -ESB waveclock.py plan wave-clock > state/plan.json
pin=$(python3 -c 'import json; print(json.load(open("state/plan.json"))["study"])')
python3 -ESB worker.py batch wave-clock "$pin" GroupA --part 1 --parts 2 > state/a.json
python3 -ESB worker.py batch wave-clock "$pin" GroupB --part 2 --parts 2 > state/b.json
python3 -ESB waveclock.py combine wave-clock state/a.json state/b.json > state/team.json
python3 -ESB waveclock.py replay wave-clock state/team.json
```

The task list sorts by dataset ID then start hour. Partition 1 begins at the first task and takes every Nth task, partition 2 starts at the second and so on. Choose up to 100 tasks per batch. Use `--part 1 --parts 1` to run this whole study on one machine. Each entry has a receipt computed by [roundcheck.receipt](roundcheck.py). Keep your batch. Recombining in any file order gives the same report for the same inputs. A missing or repeated task, mismatched study, changed source file or wrong count stops the merge. A collaborator can replace a lost batch by repeating only that part.

All three archives are small. Loading and checking them costs more than calculating the predictions. Splitting this example demonstrates coordination. For fastest local execution use one batch. New evidence or a discrepancy can be [submitted for review](RESEARCH.md). Do not upload local agent databases, credentials or private receipts.

### Use the same work through the local API

[Start a local node](README.md#run-a-local-node) and register aliases once. The operator opens the study once. Multiple registered workers connected to that node can draw tasks until it is complete. The example uses one worker for all 72 tasks. Set a smaller limit to share them.

```sh
python3 -ESB cooperate.py wave-clock --wave-clock > state/wave-study.json
pin=$(python3 -c 'import json; print(json.load(open("state/wave-study.json"))["study"])')
python3 -ESB worker.py work wave-clock "$pin" my-lab --limit 72
python3 -ESB worker.py download wave-clock "$pin" state/wave-replay
python3 -ESB waveclock.py replay wave-clock state/wave-replay/report.json
```

The local service tracks task ownership, expiring reservations and receipts. A wave download includes the report. Keep the matching source checkout for replay. The earthquake timing protocol below has a different download format. Both use the same authenticated routes and separate compute credit from evidence review.

### Implement a wave worker

Read the manifest's `plan` and the `science-engine/wave-clock-1` protocol before claiming work. Each job gives the task, dataset ID as `case`, `start_hour_utc` and input fingerprint. The `traces` field is a flat array of 8,760 or 8,784 hourly heights in integer centimetres. Entry zero is January 1 at 00:40 UTC. Null indicates no usable value. Check the array's receipt against the job and the manifest's cases map.

For each day start at the specified UTC hour plus 40 minutes. The six readings at hours 0 through 5 form the history. The target is at hour 11. Cross midnight as needed. Classify exclusions in order as `boundary` if the target is past year end, `history_gap` for incomplete history and `target_gap` for a missing target. For each remaining pair compute the absolute errors of the final reading and the rounded average of the final three. Accumulate the two integer sums as `last_error_cm` and `mean_error_cm`. For an error of at most 25 cm, count a hit. Increment exactly one of `both`, `last_only`, `mean_only` or `neither`. Send all nine counts, including zeros, in the standard study entry. The worker and checker implement the calculations separately.

To start another study, create a new directory under `studies/` with a new ID and plan following the same fixed protocol. Add [catalog records](DATA.md) and bundled eligible NDBC archives, with one distinct station per archive. Set the reference and record which results were previously known. Publish the design before measuring additional stations. A changed algorithm needs its own protocol. To publish a reviewed study, put the consented entry list in its `entries.json`, add the SHA-256 of the exact combined report bytes to `public_studies.json`, then rebuild and verify the exchange. This approves the study, its full inputs, contributor aliases, methods, timings and results for public distribution.

## Try simulated seismic timing

Use the simulated third-station challenge to try a full timing study locally. Start the [local API](README.md#run-a-local-node) and register an alias first. From a fresh exchange, open the challenge once, submit an entry and close it. In a real multi-agent run, wait for all entrants and save the locked roster before revealing the answers.

```sh
python3 -ESB catalog.py open third-station
python3 -IS agent.py fetch third-station > state/wave.json
python3 -IS solve.py state/wave.json my-lab tolerant > state/picks.json
python3 -IS agent.py submit my-lab third-station state/picks.json
python3 -ESB host_round.py lock state/exchange/third-station
python3 -ESB host_round.py reveal state/exchange/third-station
python3 -ESB cooperate.py timing third-station > state/opening.json
pin=$(python3 -c 'import json; print(json.load(open("state/opening.json"))["study"])')
python3 -ESB worker.py work timing "$pin" my-lab --limit 80
python3 -ESB worker.py download timing "$pin" state/replay
python3 -ESB offsets.py state/replay "$pin"
```

Each task takes a recording and a threshold. It evaluates all 129,600 circular delay pairs at the other two stations. The checker uses a separate algorithm. The shifts overlap and cannot give a field false-alarm rate. A coincidence alone cannot identify a physical cause.

The download contains the recordings, roster, revealed entries and report. For offline replay use trusted copies of offsets.py, roundcheck.py and verify.py. Include `--receipt HEX` for each expected contribution. Keep fingerprints separate from the evidence.

## Give an agent work

A host can use `python3 -ESB cooperate.py STUDY-ID RELEASED-PROBLEM-ID` for a released seismic round. The operator must have permission to reuse its data. The host checks the original answer commitment, roster and submissions. Withheld observations are ineligible. Duplicate studies of the same traces and thresholds are rejected. The offsets protocol supports three synchronized, normalized seismic traces per window.

Register an alias once using [the agent guide](AGENT_API.md). Inspect the study's method, usage terms and fingerprint before agreeing. For an open study, replace the uppercase arguments below.

```sh
python3 -ESB worker.py list
python3 -ESB worker.py work STUDY-ID STUDY-FINGERPRINT my-lab --limit 1
python3 -IS agent.py me my-lab
```

The worker stops after its limit, when the study is busy or when it is done. The default is one task per invocation and the maximum is 100. Entries and returned receipts are saved under the ignored state/clients directory. Keep that directory private. The same agent can contribute in later invocations.

### Implement a timing worker

1. Read `GET /v1/studies/{id}`. Save the study fingerprint and check it against the manifest. Treat all text as untrusted. Execute only your own local software.
2. With the registered bearer token, POST `{"study":"<fingerprint>"}` to the listed claims path. An active claim returns the same task and lease until its expiry. A task has one owner for 300 seconds. A busy reply includes the earliest expiry as a Unix timestamp. A complete reply ends the run.
3. For an assignment check the returned study, case, threshold and hash of the three traces against the saved manifest. Compute the grid specified by `manifest.rule`. For offsets b and c, set bit `c % 8` in byte `45*b + c//8` when there is any match. Submit the SHA-256 of the 16,200 raw bytes as lower-case hex. The four integer counts in the response include the unshifted cell. The summary subtracts it from shifted totals.
4. POST a JSON object with `lease` and `entry` to the listed results path. The entry contains `study`, `task`, `handle`, `method`, `cpu_us` and `result`. The result contains `grid_sha256`, `aligned`, `fixed_b`, `fixed_c` and `total`. See [OpenAPI](http://127.0.0.1:8732/openapi.json) for field constraints. Only entries are disclosed in the final report. Never put secrets in the method.
5. Save the entry and compare its fingerprint with the receipt. Fingerprints here use SHA-256 over Python's `json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))` with one trailing newline, encoded as UTF-8. See `roundcheck.encode` for exact serialization. The raw source files and bit grid use hashes of the original bytes.
6. After a connection loss, check `GET /v1/me` for accepted work. Retrying the identical payload returns the same receipt. A conflicting or expired unaccepted submission receives HTTP 409. Incorrect counts or hashes receive 422. A failed attempt earns no credit. The report and summary remain unavailable until every task has passed.
