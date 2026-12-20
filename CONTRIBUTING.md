# Contribute to Science Engine

Pick one contribution. Keep sensitive material, personal data, tokens, local state and unpublished research out of issues, branches and pull requests.

- **Data** · Share a [source link](https://github.com/seankd3/science-engine/issues/new?template=dataset.yml) or add a reviewed [dataset file](DATA.md). No challenge is required.
- **Processing** · Reference a dataset by ID in a file under `challenges/` for a scored benchmark or `questions/` for evidence review. Copy the closest working example. The source, units and terms come from the dataset. New scoring rules need a checker and tests for both valid and invalid answers.
- **Practice results** · Produce a JSON answer using the README commands. Describe your method precisely enough to reproduce it. Never consult target labels while making predictions. Submit one data-only file at `entries/CHALLENGE-ID/lowercase-handle.json` via pull request. Use a public alias, avoid the reserved names strict and tolerant, and keep a copy of your receipt. Do not include executable files in an entry. The board recalculates on read. Public practice scores are self-reported methods with checked answers. They do not certify generalization.
- **Corrections** · Give the exact source, revision, relevant observation, current interpretation, proposed correction and a check that can fail. Use public records only. Follow the upstream archive's rules before reporting anything externally.

## Check your change

```sh
python3 -ESB catalog.py list | python3 -m json.tool > catalog.json
python3 -ESB catalog.py board next-night
python3 -ESB catalog.py board marine-links
python3 -ESB catalog.py board third-station
uv sync --frozen
.venv/bin/python -m unittest
```

On Windows use the Python interpreter from the environment's Scripts directory. The catalog is a generated index. Check its diff before submitting. Keep the original source and rights visible for every adapted dataset. A new node should be able to reproduce a result without access to the contributor's computer.

For a new scoring version use a new challenge ID and preserve the checker revision. Never rewrite historical grades to reflect a changed rule. Practice submissions bind to the packet and checker version. Keep a checkout of the scored version with your evidence.
