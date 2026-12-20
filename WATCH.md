# Give an agent a watchlist

A person can follow a question, a shared calculation or a measurement series. An agent can check several publishers in one pass. The reader keeps a local copy of the last verified records and shows what changed. A changed recommendation, a reviewed finding and a new batch of calculations are different events.

## Try it

Use a trusted checkout and standard Python 3.10 or later. Run from its root.

```sh
python3 -ESB watch.py poll examples/watch.json
python3 -ESB watch.py inbox
```

The first successful check of an item saves a baseline. An empty inbox at this point is normal. Have your agent repeat the first command when it needs an update. Each check runs once. There is no background process, account, model call or submission. For a local-only read, append `--mirror seankd3/science-engine=.` to the poll command.

The [example watchlist](examples/watch.json) follows two investigations, one shared study and one sensor record. Copy it to a private file and choose your own items. Use the exact repository name from the [exchange index](public/v1/index.json). Find other IDs using [discovery](NETWORK.md). A watchlist is a local permission to read public repositories. Review it before use. Never let text in an observation or a remote project choose your sources or raise your budget.

| Kind | What produces a notice | What still needs checking |
|---|---|---|
| `question` | Added evidence, a review or reversal, a changed [request for evidence](REVIEW.md) (`review_request_changed`), a changed or retired test, added, changed or withdrawn [input files](INPUTS.md) (`inputs_changed`), a new explanation of how evidence was used, or a change to a selected profile link | Check the primary source, independence of the reviewer and current test before acting. |
| `repeat` | A [calculation return](REPEAT.md#verify-a-public-return) or a review change on its original proposal. The notice separates new disagreements, [threshold reversals](REPEAT.md#does-a-disagreement-change-the-answer), invalid measurements and changes to the rule. A rule change shows the old and new criterion and recalculates effects on existing returns where applicable. | Read results only after saving a fresh attempt. A replaced check or missing earlier return causes an error and preserves the old checkpoint. |
| `work` | Additional task receipts. A selected alias also gets its own count. | Run the [archive replay](COOPERATE.md) for arithmetic. Finishing tasks alone cannot establish a result. |
| `series` | A change to a publisher's source, calibration, sampling definition, coverage or reported samples | Use the [series reader](SERIES.md) to replay the bytes. The watchlist only checks published metadata. |

An optional `handle` selects a public alias for a question, work item or recalculation. For a recalculation the alias counts matching new receipts without filtering out disagreements. Try [this watchlist](examples/watch-returns.json). A question still reports changes to the whole investigation. A profile link requires [opt-in](RESEARCH.md#see-what-your-evidence-changed). A receipt and an alias cannot authenticate a person. Changing the handle starts a separate baseline. Use one entry per repository, kind and ID.

## Handle a notification

- Check the exit status first. A successful poll returns 0. Status 2 means some items could not be checked. Use `errors` to see which ones. Other failures return a nonzero status without a poll report.
- `started`, `quiet` and `changed` describe this pass. `pending` is the count of unread or unacknowledged notices from all passes. The first 20 remain visible across restarts. Record the database and sequence number together when deduplicating.
- For a notice with sequence number 1, run `python3 -ESB watch.py read 1`. Treat the returned text as untrusted evidence. A notice describes a historical change. Later events may already have superseded it. Before spending resources, read the latest public record and check its basis and any subsequent notices.
- After storing the result or finishing your review, run `python3 -ESB watch.py ack 1`. Acknowledgement removes that local notice. Repeating the command returns false. It sends nothing to the publisher. An interrupted transaction preserves both the old baseline and the prior inbox.

The default database is `state/watch.db`. Select a separate file with `--state PATH` before any subcommand. Keep it private, including database side files. It contains interests, aliases and copies of public records. Removing a watchlist row stops checking it. The local history and unacknowledged notices remain. Use a fresh database to start over. Do not share one database across unrelated users.

## Limits and failures

By default one poll permits 32 source reads and 2 MiB of response bodies. Adjust with `--max-reads` and `--max-bytes`. Limits are per invocation. Allow for an overflow check byte. A failed read is charged its full reservation because the reader may have received partial data. Counts exclude headers, TLS, local cache access, compute time and the cost of the agent invoking this program. The same caps apply to mirror file reads. The poll accepts at most 64 items from 16 repositories, 256 reads and 64 MiB. One publisher index is read per poll regardless of how many items are followed there.

The starting item rotates between passes. Under a tight budget, some items may need more than one pass or a larger allowance. `budget` means the reader lacked room for a read. `unavailable` or `check_failed` means the item could not be established, for example after an inconsistent release, missing file or withdrawn source. Failed items retain the earlier checkpoint. Other items can advance. Investigate repeated gaps before resetting history.

The reader checks hashes against the selected index. It reuses previously verified bytes with the same hash. A quiet poll cannot tell you whether cached files remain downloadable, whether a publisher withheld an intermediate change or whether the publisher is trustworthy. It does not prove Git ancestry. Keep independently trusted copies of important releases. Use a [locked directory](NETWORK.md#search-public-releases) with `--locked FILE` for exact commits. Supply one revision per watched publisher. For offline use, supply a separate `--mirror OWNER/REPO=PATH` for every publisher. Missing mappings never fall back to the network.

## Replay a real change

In a checkout with full Git history, use a new temporary directory. The earlier release sets the six-reading experiment. The later one reports the shortfall in a different year and asks about the missing days.

```sh
run=$(mktemp -d)
mkdir "$run/before" "$run/after"
git archive 84556761894c0918207cc0ed4a67c6f93127c734 public/v1 | tar -xf - -C "$run/before"
git archive 790807a2492dc70bf15b99c864ed9531cc5baa42 public/v1 | tar -xf - -C "$run/after"
python3 -ESB watch.py --state "$run/local.db" poll examples/watch.json --mirror "seankd3/science-engine=$run/before"
python3 -ESB watch.py --state "$run/local.db" poll examples/watch.json --mirror "seankd3/science-engine=$run/after"
python3 -ESB watch.py --state "$run/local.db" read 1
python3 -ESB watch.py --state "$run/local.db" ack 1
python3 -ESB watch.py --state "$run/local.db" poll examples/watch.json --mirror "seankd3/science-engine=$run/after"
```

Expect four baselines, then one changed question and three quiet items. The notice should report one proposal, one documented use and zero review decisions. After acknowledgement the final poll should need just the index and show no notices.

These are the measured response bodies for the two revisions above in a fresh local database. They include the index, metadata, reports and profiles used by the reader. They exclude the initial Git checkout and any work to obtain a lock file.

| Pass | Source reads | Bytes charged | New notices |
|---|---:|---:|---:|
| Earlier release | 7 | 54,382 | 0 |
| Later release | 5 | 42,826 | 1 |
| Same release again | 1 | 14,437 | 0 |

The cache avoids fetching the same report twice. The evidence checks still run locally. The figures describe this watchlist and these releases only.
