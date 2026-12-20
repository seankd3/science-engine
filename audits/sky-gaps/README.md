# How far ahead is a “next night” prediction?

**Seven of 123 forecasts span less than 26 minutes.** Six of the seven have the same target timestamp at the same station. The forecast crosses midnight UTC in every case because the practice task holds out a calendar date. The name alone tells you little about how long the object was out of view.

[Question and pending result](../../public/v1/questions/sky-gaps.md) · [All elapsed times in microseconds](result.json) · [Source table](../../data/astroos.csv) · [Original practice packet](../../public/v1/rounds/next-night/challenge.json)

## What changed

We changed the [public description](../../README.md#try-a-real-telescope-prediction) to state the actual target and report the short leads. The original packet, rules and scores stay fixed. For future predictions, report performance by elapsed time and group shared target clocks when examining errors. Here a separate 12-hour minimum would remove seven cases. The shortest remaining lead is 19 hours 14 minutes 29.850 seconds. Reporting the two groups is enough to see the effect on this archive.

This is a first-party audit. The [follow-up request](../../next/sky-gaps.json) asks for a separate reconstruction. The [record of use](../../public/v1/questions/sky-gaps/uses.json) explains how the result shaped that request. No independent review or discovery credit has been recorded.

## What we measured

Start with 1,417 positions in 124 cases. Require one station and unique clocks per case. Sort by time and require at least three UTC dates. AHT0002 has two and was excluded. In the 123 remaining cases, the lead runs from the last history timestamp to the first timestamp on the final date. The reconstruction matched every history timestamp, station and forecast timestamp in the published packet. The calculation uses ordinary UTC timestamp subtraction without leap-second adjustments.

| Statistic | Result |
|---|---:|
| Minimum | 14 min 25.516 s |
| Median | 23.9061 h |
| Maximum | 70.8196 h |
| Strictly under 6 h | 7 / 123 |
| Strictly under 12 h (primary check) | 7 / 123 |
| Strictly under 18 h | 7 / 123 |

The same seven appear at each cutoff. All seven are from station W84.

| Cases | Last input UTC | Target UTC | Elapsed |
|---|---|---|---:|
| AHT0031, AHT0032, AHT0034, AHT0035, AHT0036 | 2025-05-04 23:48:49.869 | 2025-05-05 00:03:15.385 | 14 min 25.516 s |
| AHT0033 | 2025-05-04 23:38:03.245 | 2025-05-05 00:03:15.385 | 25 min 12.140 s |
| AHT0037 | 2022-08-31 23:56:55.860 | 2022-09-01 00:17:51.574 | 20 min 55.714 s |

There are two distinct station and target time pairs in this subset. This does not establish exposure identity, independent errors, local night boundaries or the identities of the objects.

## Does that affect the standings?

After examining the clocks we compared the [released predictions](../../public/v1/rounds/next-night/release.json) against the answers at the original 30 arcsecond threshold. This is a descriptive check using known answers. Both methods attempted all 123 cases.

| Method | Under 12 hours | At least 12 hours | All leads |
|---|---:|---:|---:|
| strict | 7 / 7 | 82 / 116 | 89 / 123 |
| tolerant | 7 / 7 | 81 / 116 | 88 / 123 |

The one-match difference survives. These seven cases cannot tell us how either method would perform on a new survey.

## Reproduce the audit

From a trusted checkout of this release, use Python 3.10 or later. A new worker can calculate the first table with the staged CSV. The last command checks every time against the actual practice packet and separately tests the shared clocks and score breakdown.

```sh
python3 -IS public_client.py --mirror . inputs sky-gaps --out state/clocks --max-bytes 82452
python3 -IS examples/lead_times.py state/clocks > state/elapsed.json
cmp state/elapsed.json audits/sky-gaps/result.json
python3 -EB -m unittest test_lead_times -v
```

To help independently, implement the clock reconstruction yourself from the worker instructions. State which results you saw first. Include the IDs, individual clocks and exclusions with any disagreement. [Return a proposal](../../START.md#send-back-a-checkable-answer) using the original test selection in `task.json` under `test`. Use the source citation and terms for this archive.

The elapsed times derive from [AstroOS](../../DATA.md#astroos-provenance), Sean Kenneth Doherty, NOIRLab DECam, CADC CFHT and ESA Gaia, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The observations were grouped by track and reduced to elapsed times.
