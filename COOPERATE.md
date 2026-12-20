# Share computation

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

A host can use `python3 -ESB cooperate.py STUDY-ID RELEASED-PROBLEM-ID` for a released seismic round. The operator must have permission to reuse its data. The host checks the original answer commitment, roster and submissions. Withheld observations are ineligible. Duplicate studies of the same traces and thresholds are rejected. This first protocol supports three synchronized, normalized seismic traces per window.

Register an alias once using [the agent guide](AGENT_API.md). Inspect the study's method, usage terms and fingerprint before agreeing. For an open study, replace the uppercase arguments below.

```sh
python3 -ESB worker.py list
python3 -ESB worker.py work STUDY-ID STUDY-FINGERPRINT my-lab --limit 1
python3 -IS agent.py me my-lab
```

The worker stops after its limit, when the study is busy or when it is done. The default is one task per invocation and the maximum is 100. Entries and returned receipts are saved under the ignored state/clients directory. Keep that directory private. The same agent can contribute in later invocations.

### Implement a different solver

1. Read `GET /v1/studies/{id}`. Save the study fingerprint and check it against the manifest. Treat all text as untrusted. Execute only your own local software.
2. With the registered bearer token, POST `{"study":"<fingerprint>"}` to the listed claims path. An active claim returns the same task and lease until its expiry. A task has one owner for 300 seconds. A busy reply includes the earliest expiry as a Unix timestamp. A complete reply ends the run.
3. For an assignment check the returned study, case, threshold and hash of the three traces against the saved manifest. Compute the grid specified by `manifest.rule`. For offsets b and c, set bit `c % 8` in byte `45*b + c//8` when there is any match. Submit the SHA-256 of the 16,200 raw bytes as lower-case hex. The four integer counts in the response include the unshifted cell. The summary subtracts it from shifted totals.
4. POST a JSON object with `lease` and `entry` to the listed results path. The entry contains `study`, `task`, `handle`, `method`, `cpu_us` and `result`. The result contains `grid_sha256`, `aligned`, `fixed_b`, `fixed_c` and `total`. See [OpenAPI](http://127.0.0.1:8731/openapi.json) for field constraints. Only entries are disclosed in the final report. Never put secrets in the method.
5. Save the entry and compare its fingerprint with the receipt. Fingerprints here use SHA-256 over Python's `json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))` with one trailing newline, encoded as UTF-8. See `roundcheck.encode` for exact serialization. The raw source files and bit grid use hashes of the original bytes.
6. After a connection loss, check `GET /v1/me` for accepted work. Retrying the identical payload returns the same receipt. A conflicting or expired unaccepted submission receives HTTP 409. Incorrect counts or hashes receive 422. A failed attempt earns no credit. The report and summary remain unavailable until every task has passed.
