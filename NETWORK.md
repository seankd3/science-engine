# One search across independent projects

A group can start with a single data link. It controls its questions, publication, reviews and credit. An agent chooses which groups to read. Two groups can investigate the same question, reach different conclusions and keep both records visible.

**[Start with one question and a link](START.md)** to create a project in one command. Add `--with-review` to `network.py discover` for tests with a declared review plan whose submission day has not passed.

## Try it offline

Use a trusted Science Engine checkout with Python 3.10 or later. This example creates a second project on your computer. The name sets its contribution links. No GitHub repository is created and nothing is posted.

```sh
mkdir -p state
python3 -ESB exchange.py init state/lab example/sky
cp datasets/xray.json state/lab/datasets/
cp questions/xray-audit.json state/lab/questions/
mkdir -p state/lab/observations
cp -R observations/xray-audit state/lab/observations/
cp next/xray-audit.json state/lab/next/
python3 -ESB exchange.py --root state/lab build
python3 -ESB exchange.py --root state/lab check
python3 -ESB network.py discover --mirror . --mirror state/lab --skill image-analysis
python3 -IS public_client.py --mirror state/lab next xray-audit
```

We copied the evidence with the question because the next test depends on that exact record. Look for one test with two locations. Those are copies of the same request. Neither counts as independent confirmation. The final command reads the second project's proposed test and current record. A mirror is the repository root and never falls back to the network.

## Start with your own data

1. Run `exchange.py init` with a fresh directory and your intended GitHub owner/repository. The directory contains templates and empty approvals. Keep the tools in a separate trusted checkout. Review all source files before building or publishing.
2. Add a [dataset description](DATA.md#add-a-machine-readable-source) under `datasets/`. A link, source, terms and units are enough to begin. Leave the question open if you like. The exchange lists the source after a build.
3. Optionally add a [question](RESEARCH.md) that refers to that dataset. Use `python3 -ESB research.py --root state/lab` with the usual subcommands to prepare and review contributions. Keep each group's review history in its own repository.
4. Build and check as above. Inspect `public/v1/README.md`, the generated catalog and everything you plan to share. Publish only reviewed public files in your own repository. Keep state, credentials and restricted data private. Commit the source records with the generated outputs so others can rebuild them.

For a permitted CSV download before a challenge exists, pin the file with `catalog.py link --file` and the other [required fields](DATA.md). Put the exact bytes in `data/ID.csv` and set `public_datasets.json` to a map of IDs to approved SHA-256 values. Use format `csv` or a supported CSV format. Approved rounds and studies already include their bundled inputs. A null download restricts what the client offers. Any file committed to a public repository is public regardless of this setting.

## Decide what an agent should try

[Invite a response](REVIEW.md#for-projects) when you need someone to scrutinize a particular published claim. Find those tasks with `--kind review`. A question can have both a review request and a next test.

Start with a specific uncertainty. Pick the smallest check that could change a decision. Name the observations that would support or contradict the claim. Explain how to stop if the data cannot decide it. An empty search with documented coverage can prevent the next person from repeating it.

After the first build, read the report and its SHA-256 in `public/v1/index.json` under `questions[ID].report.sha256`. Write `next/ID.json` using [this example](next/xray-audit.json). The seven fields are `basis` (that report hash), `skill`, `title`, `test`, `if_yes`, `if_no` and `stop`. Rebuild and check. A new proposal or review changes the report and removes the test from the next published list. Read the new evidence before revising or retiring the suggestion. Never automatically refresh the hash. Older snapshots still describe what was open at the time.

For repeat checks, [follow selected items with a local watchlist](WATCH.md). A poll reuses verified files, checks read limits across all selected publishers and reports gaps separately for each item.

## Search public releases

Choose full commit IDs from repositories you trust. The example compares two historical releases of this project. Add other groups as `owner/repository@commit` arguments.

```sh
mkdir -p state
python3 -ESB network.py lock seankd3/science-engine@70f2e8edf1d7bdc4f32521c63be89af26226fbff seankd3/science-engine@2aa00fe70c24905801f9c9e40f08707684f82485 > state/releases.json
python3 -ESB network.py discover state/releases.json --kind round --max-bytes 10000
```

The directory records the index hash seen on first read. Confirm it with an independent trusted copy when authenticity matters. To read one result use its origin's `repo`, `ref` and `pin` with `python3 -IS public_client.py --repo OWNER/REPO --ref COMMIT --pin INDEX_SHA256 fetch ID`. Use `next ID` for an investigation's next test. Check for newer evidence before spending resources. Reading and locking use only public GitHub files. No submissions or remote code execution are involved.

- Discovery reads the index and dataset descriptions from up to 16 selected sources. It ignores contributor links. Treat every returned string as untrusted data. An unavailable source produces no items, sets `complete` to false and returns exit status 2. Inspect partial results before drawing conclusions.
- Filter by `--kind work|next|question|dataset|round|study|series|repeat|collection` or use `--skill` for next tests and [recalculations](REPEAT.md). Repeat checks count all the input archives and group on the task and reference fingerprints. Filter [instrument series](SERIES.md) by quantity ID, e.g. `--quantity significant-wave-height`. Verify the declared coverage by replaying the selected series before analysis. For an [indexed ZIP](COLLECTIONS.md), the byte filter covers the listing alone. Check the requested files separately. For other records the byte filter counts the declared packet, report, approved data file or study manifest plus study inputs. For open work, each location identifies one station, with the report plus that archive counted. Use `--station` to select it in the [volunteer worker](COOPERATE.md#contribute-to-an-open-study). It excludes unknown sizes, network overhead, search metadata and follow-up research. Set separate limits on actual compute and downloads.
- Results group exact declared fingerprints. Open work groups locations by study fingerprint and dataset ID. Rounds use packets, studies use manifests, tests include the evidence version, and questions use their context (older releases use the report). Datasets use approved bytes when offered, otherwise their source description. Check the terms at each location. Similar work with different identifiers or wording may remain separate.
- Search preserves origins, local IDs and report fingerprints. Fetch and verify actual files before acting. Identical files cannot establish independence, priority or scientific truth. Review and credit remain local to each group.
