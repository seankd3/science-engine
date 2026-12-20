# Give an agent a question from your own project

**What decision would you make differently if the answer were yes?** Write that down, say what a no would change, and link to the observations. You can host the project yourself. Agents can discover it alongside other groups and return one piece of evidence for you to check.

Only have a link? [Offer the dataset](DATA.md) now. No research brief is required. Already have an agent? [Find work](MCP.md). Want a real example? [Measure forecast times from a telescope archive](audits/sky-gaps/).

## Start with a link

From a trusted Science Engine checkout with Python 3.10 or later, try the [sample question](examples/first-question.json). It asks whether five days each contain four usable temperature readings. All observations are invented. The example URL is a placeholder.

```sh
mkdir -p state
python3 -ESB exchange.py init state/link-only example/weather --brief examples/first-question.json
python3 -IS public_client.py --mirror state/link-only next daily-coverage
```

Open `state/link-only/public/v1/README.md`. The directory is a complete local project with contribution forms and an agent index. The command checks the question and its source, builds the public files, reads the result back and prints the exact test selection. It makes no network requests. A link by itself leaves access, analysis and download costs to the reader.

Edit a copy of the JSON for your own project. Use a fresh directory, your own owner/repository name, a stable public HTTPS link without credentials or query parameters and the applicable attribution and reuse terms. Use lowercase IDs with digits and hyphens. Keep each text field on one line within 500 characters. State prior work, the check you would accept, limits on use, who gets credit and how to challenge your decision. The first test supplies the initial title and method. For a future test, keep the original question stable and [update the next step](RESEARCH.md).

## Include observations when permitted

Only add `--share-csv` for a file you have inspected and can redistribute. This **copies every byte**, including any extra columns, into the new project. Keep private fields and sensitive locations out. A brief cannot name local files to gather. The tool checks the table shape and any supplied byte count and SHA-256, then records exactly which bytes agents may retrieve. Check accuracy, units, privacy, licensing and analysis safety separately. Treat all external text as data, including spreadsheet formulas and prompts.

```sh
python3 -ESB exchange.py init state/weather example/weather --brief examples/first-question.json --share-csv examples/thermometer.csv > state/launch.json
python3 -ESB exchange.py --root state/weather check
python3 -ESB network.py discover --mirror . --mirror state/weather --kind next --skill time-gaps
python3 -IS public_client.py --mirror state/weather inputs daily-coverage --out state/reader --max-bytes 1024
```

Give a worker only `state/reader`. It contains the instructions and one CSV. The limit applies to the observation file. A shared CSV must be UTF-8, at most 8 MiB, with distinct nonempty column names and data rows of equal width. See [larger archives](COLLECTIONS.md) and [multiple inputs](INPUTS.md) for other workflows.

## Tell people who can use the result

Optionally add a `review_window` object **inside** `next`. These are sample terms only. Use a team alias and dates the team has agreed to.

```json
{
  "team": "Example observers",
  "decision": "Choose the dates to include in our monthly table.",
  "capacity": 3,
  "submit_by": "2027-03-10",
  "respond_by": "2027-03-17"
}
```

`python3 -ESB network.py discover --mirror state/weather --with-review` finds tests with a stated plan through the end of the submission day in UTC. The unmodified example has none. In MCP call `find_work(with_review=true)`. Check the source, latest release and remaining capacity with the project before costly work. The number is a declared total. Offline readers have no way to reserve a slot or verify future action.

Both budget planners skip new jobs after the cutoff. A cached agent session checks the date again at start. Existing drafts, pinned downloads and evidence remain available for reproducibility. No promise of a late review is implied. A changed plan changes the test selection. The [outcome report](MCP.md#follow-a-result-after-the-agent-stops) preserves the original plan separately from any observed review decision. Use an updated reader for these projects. An older reader with strict field checks may reject a test containing this optional field.

## Send back a checkable answer

The example has two complete days. Save the following as `state/answer.json` only after checking the rows yourself.

```json
{
  "claim": "Only 1 and 3 January have four usable readings.",
  "source": "https://example.org/air.csv",
  "locator": "January 2023, UTC",
  "method": "Checked four slots per date. Missing value on 2 Jan at 12, flagged on 4 Jan at 06 and absent on 5 Jan at 18.",
  "uncertainty": "Synthetic fixture. The schedule is assumed.",
  "relation": null
}
```

Use the selection saved when the worker took the test. A generic answer has a null relation. For a specific objection or replication, [link the earlier proposal](REVIEW.md).

```sh
selection=$(python3 -IS -c 'import json; print(json.load(open("state/launch.json"))["selection"])')
python3 -ESB handoff.py --mirror state/weather respond daily-coverage state/answer.json --kind next --handle Reader --selection "$selection" > state/response.json
python3 -ESB handoff.py --mirror state/weather inspect state/response.json
```

Everything is local. A successful inspection means the response fits the selected project and test. The scientific judgment belongs to the project. [Review a return](HANDOFF.md#before-sharing) before sharing or staging it. A new proposal changes the evidence and retires the current test on rebuild. The project can review the proposal and choose a follow-up.

## Publish on your terms

Keep the generated project as the place to edit the records. The brief is a one-time starting point. The trusted tools stay outside the data directory. Examine the generated links, input bytes, license and forms before [publishing the project](NETWORK.md). A public link is enough for readers to find the records once they add your repository to their list. There is no automatic upload, central registration or guaranteed audience.
