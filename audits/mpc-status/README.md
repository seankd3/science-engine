# What did the Minor Planet Center decide?

**An independent body has now ruled on two AstroOS tracks.** Every track in the [AstroOS table](../../datasets/astroos.json) was sent to the [Minor Planet Center](https://minorplanetcenter.net/) (MPC), which decides for itself whether observations are new, already known or invalid. On 20 December 2026 we asked its public lookup about all 124 tracks.

| MPC status | Tracks | Observations | What it means here |
|---|---:|---:|---|
| Waiting in the processing queue | 122 | 1,399 | No decision yet. Waiting is not rejection. |
| Near-duplicate | 1 (AHT0120) | 9 | The MPC already held matching measurements. AHT0120 is not a new discovery. |
| Deleted | 1 (CF15A) | 9 | Filed under station code 568, which the MPC has retired for this telescope. |

[Every track and observation ID](snapshot.json) · [Open question and next test](../../public/v1/questions/mpc-outcomes.md) · [Notice on the data file](../../ADVISORIES.md)

## Why this matters

Until now, every check in Science Engine was run by the project that made the claim. This one comes from outside. The MPC's ruling changes what anyone should do with the table: AHT0120 and CF15A can't support a discovery claim, and no other track can yet either. That change now travels with the file. Anyone who follows the AstroOS fingerprint got one new notice, with no change to the positions, clocks or scores.

The two decisions are processing outcomes, not peer review. The lookup hides designations, so it doesn't say which object AHT0120 is or who measured it first. None of the other 123 tracks comes within days or degrees of it, so those earlier measurements came from outside this table.

## Who used it

The AstroOS release itself changed. Its [README and draft papers](https://github.com/seankd3/astro-discoveries/pull/2) had said all 124 tracks were accepted by the MPC. On 20 December 2026 they were corrected to say that 124 were submitted, 122 are waiting, one is a near-duplicate and one was deleted. The submitted files and data rows stayed exactly as filed. This is the claim's owner acting on the finding, not an independent group.

## Check it yourself

Run from a trusted checkout with Python 3.10 or later. It sends only the public track aliases, 25 at a time, and keeps identifiers and status codes.

```sh
python3 -ISB audits/mpc-status/wamo.py --out state/mpc-now.json --against audits/mpc-status/snapshot.json
```

`changed` lists every track whose status moved since our snapshot. The script keeps only the 1 to 4 December 2026 filings that produced the table and checks one MPC observation per CSV row. Later filings of the same track are left out. An unknown status code, a missing track or a count mismatch stops the run instead of guessing.

This is read-only. Never submit or resubmit observations from this question, and never contact the MPC on the project's behalf.
