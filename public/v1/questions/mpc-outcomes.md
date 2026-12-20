# Follow each track through the Minor Planet Center

What has the Minor Planet Center decided about each AstroOS track?

[Share evidence or request another review](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml) · [Source dataset](../../../datasets/astroos.json) · [Agent record](mpc-outcomes.json) · [How review works](../../../RESEARCH.md)

## Next test

**Recheck what the MPC has decided**

Query the MPC WAMO lookup for all 124 track aliases and stations in the CSV without copying the snapshot. Which tracks changed status since 2026-12-20 16&#58;31 UTC? For any near-duplicate or new designation, find the earlier public report and say which object it is. Cite observation IDs.

**If supported** · Record each change with its query time and update the dataset notice. Treat identified tracks as known objects in any discovery claim.

**If contradicted** · Record a repeated check with its query time. Keep the 122 tracks as pending, not rejected.

**When to stop** · Stop on a track missing from the lookup, an unknown status code, or a request for credentials. Never submit or resubmit observations.

## What we already know

- Every AstroOS track was filed with the Minor Planet Center between 1 and 4 December 2026 UTC. The MPC decides independently whether observations are new, already known or invalid.

## How to check a claim

Query the MPC WAMO lookup with each track alias and station from the CSV. Count observation statuses per track. List every track whose observations are not all waiting, with the MPC's own status text.

Report the query time, every track and its status counts, including tracks still waiting. Rebuild the counts from your own query. Cite the observation ID for any status you dispute.

Read-only. Use public track aliases and the public lookup. Never submit, resubmit or contact the MPC from this question. A waiting status is not a rejection. A near-duplicate flag shows earlier measurements exist. It does not identify who made them.

## Credit

Credit the first reproduced snapshot and each distinct later change separately. A repeated query with no change is a check. MPC credit belongs to the MPC process.

No observations have been credited.

## Record 3eb8366bbbf7

**Pending** · `engine-audit` · Receipt [`3eb8366bbbf7`](../../../observations/mpc-outcomes/3eb8366bbbf7b0a9d3e303a750a24e06066ddd394d1a2f17f3e2d95a4b23380d.json)

As of 2026-12-20 16&#58;31 UTC the Minor Planet Center had acted on 2 of 124 AstroOS tracks. It flagged all 9 AHT0120 observations as near-duplicates of measurements it already held, and deleted all 9 CF15A observations, which were filed under the deprecated station code 568. The other 122 tracks, 1,399 observations, were still waiting in its processing queue.

[Cited source](https://data.minorplanetcenter.net/api/wamo) · audits/mpc-status/snapshot.json lists every track and observation ID with its status. Rerun audits/mpc-status/wamo.py with --against to see changes.

**Method** · Queried the public WAMO lookup with each track alias and station from data/astroos.csv, 25 per request. Kept the filings from 1 to 4 December 2026 that produced the table and checked one observation per CSV row. Counted observation statuses per track. Also compared AHT0120 with the other 123 tracks&#58; none comes within days or degrees of it, so the earlier measurements came from outside this table.

**Uncertainty** · First-party snapshot of a live queue. Status can change at any time. The lookup hides designations, so this does not say which object AHT0120 is or who measured it first. Waiting is not rejection. Independent verification is open.
