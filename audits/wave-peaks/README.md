# How many readings preserve the daily peak?

**Six readings met the target in 2023. The same schedule fell short at Monterey in 2022.** We tested every choice of four, five and six UTC hours in the 2023 archives, then applied the first qualifying schedule unchanged to 2022. The target was to come within 25 cm of the largest hourly **significant wave height** on at least 90% of complete days at **each** station.

[Investigate the incomplete days](../../public/v1/questions/wave-peaks.md) · [Analysis plan](plan.json) · [Exact counts](result.json) · [Bring your own sensor](../../SERIES.md)

## What the measurements mean

The [NDBC measurement description](https://www.ndbc.noaa.gov/faq/measdes.shtml) defines WVHT for a sampling period. The largest report of the day cannot tell us the height of the largest individual wave. Our reference uses exactly 24 reports at minute 40 UTC. The first report is at 00:40 and the last at 23:40. We do not interpolate or replace missing data with zeros.

We used [Monterey 46042](../../datasets/monterey-waves.json), [Bodega Bay 46013](../../datasets/bodega-waves.json) and [Canaveral 41009](../../datasets/canaveral-waves.json). Each station uses its own set of complete UTC dates. Every schedule at that station uses the same dates. The 25 cm and 90% thresholds illustrate a choice about sampling cost. They have no operational significance.

| 2023 station | Complete days / 365 | No row at minute 40 | Row without WVHT | Best equally spaced four, hits | Best common four, hits | First qualifying six, hits |
|---|---:|---:|---:|---:|---:|---:|
| Monterey | 224 | 902 | 164 | 184 / 224 | 190 / 224 | 202 / 224 |
| Bodega Bay | 259 | 12 | 418 | 197 / 259 | 222 / 259 | 236 / 259 |
| Canaveral | 334 | 20 | 63 | 305 / 334 | 297 / 334 | 319 / 334 |

The middle two gap columns count hourly slots. The highest equally spaced score in each row can use a different start hour. The other two columns each use one schedule across all stations.

## What changed when we moved the hours

We first tested four readings spaced six hours apart at each of the six possible start offsets. None met the target at all stations. We then asked a more flexible question using the same data. Could a different set of four hours do it? We ranked combinations by the lowest station hit rate, breaking ties by total hits and then earlier hours. The best common four were **01, 05, 09 and 23**. Monterey still missed the target by 12 days.

| Fixed measurements per day | Schedules tested | Qualified at all three stations |
|---|---:|---:|
| 4 | 10,626 | 0 |
| 5 | 42,504 | 0 |
| 6 | 134,596 | 18 |

Any smaller successful set could be extended to four hours without losing a hit. This is why testing from four establishes the lower bound here. For each station, the checker records the days when each hour is within tolerance. A schedule succeeds on a day if any selected hour succeeds. Tests of the same day share observations. The counts describe this sample only.

The first qualifying six in lexicographic order are **00:40, 02:40, 05:40, 09:40, 13:40 and 23:40 UTC**. The choice was made after exploring the 2023 data. A different year could give a different answer. Missing days can bias this comparison even within 2023.

## Fixed test for another year

Before evaluating 2022 we selected the same stations, same six times and same criterion. Use the [historical files](https://www.ndbc.noaa.gov/historical_data.shtml) for 46042, 46013 and 41009. Keep 25 cm inclusive. Compare ten times the number of hits with nine times the number of complete days without rounding. Report every station. With no complete days the station is unevaluable. Do not adjust the schedule after seeing the results. This is a retrospective test on public records, with no claim of a blind or prospective evaluation.

## What happened in 2022

We [published the schedule and comparison rule](https://github.com/seankd3/science-engine/blob/84556761894c0918207cc0ed4a67c6f93127c734/public/v1/questions/wave-peaks.md) before downloading the three 2022 files for this test. We checked file availability beforehand. The fixed schedule **fell short** under the stated rule.

| Station and source | Hits / complete days | Within 25 cm | Days excluded | Largest shortfall on a complete day |
|---|---:|---:|---:|---:|
| [Monterey 46042](../../datasets/monterey-2022.json) | 108 / 127 | 85.04% | 238 | 76 cm |
| [Bodega Bay 46013](../../datasets/bodega-2022.json) | 165 / 172 | 95.93% | 193 | 65 cm |
| [Canaveral 41009](../../datasets/canaveral-2022.json) | 299 / 307 | 97.39% | 58 | 128 cm |

Monterey needed 115 hits. Its 19 misses occurred in ten months. January and December together contained seven misses in 24 complete days. The other months accounted for twelve in 103. These are exploratory counts with uneven coverage. They cannot establish a seasonal effect. Pooling stations would hide the shortfall at Monterey.

At Monterey, 8,329 of 8,760 hourly slots were usable, yet only 127 days had all 24 readings. At Bodega Bay, January, February, March and December had no complete day. The follow-up below keeps the schedule fixed and uses the available readings on omitted dates.

[Station summaries, monthly denominators and dates of every miss](transfer.json) · [2022 archive fingerprints](../../public_datasets.json) · [Replay the calculation](../../wavepeaks.py)

## Which missing observations matter?

**We could settle 42 of the 238 incomplete Monterey dates without estimating any missing height.** This follow-up asks what would happen if we had measurements at all 24 reference times on all 365 days. It uses the [test specified before this analysis](https://github.com/seankd3/science-engine/blob/fefa095db09a13f5a3d7e345fd95f3e66ed42a8e/next/wave-peaks.json). The complete-day result above stands.

| 2022 at 46042 | Hits for sure | Misses for sure | Unresolved |
|---|---:|---:|---:|
| 127 complete dates | 108 | 19 | 0 |
| 238 incomplete dates | 28 | 14 | 196 |
| All 365 dates | 136 | 33 | 196 |

The all-date total could range from **136 to 332 hits out of 365**. Reaching 90% requires 329. At least 193 of the 196 unresolved dates would need to be hits. Just four more proven misses would rule that out. No probability of success follows from those bounds.

- **January 6, hit.** The known scheduled peak was 243 cm. The largest reading outside the schedule was 254 cm. The only gap was at 13:40, a scheduled hour. A larger value there could only improve the comparison.
- **January 14, miss.** All six scheduled readings were available, with a maximum of 344 cm. A reading outside the schedule reached 377 cm. The missing 01:40 reading cannot undo this 33 cm difference.
- **January 2, unresolved.** The only gap was at 03:40, outside the schedule. The scheduled peak was 189 cm. A value up to 214 cm there would mean a hit. Anything higher would mean a miss.

The [daily evidence](bounds.json) gives observed maxima in centimetres, missing UTC hours and a verdict for every date. The bounds allow each missing value to vary independently, without a model of sea conditions or a limit on hour-to-hour change. To check the implementation, [another calculation](../../test_bounds.py) reads the raw text in decimal metres and tests two hypothetical extremes. They give opposite answers on every unresolved date. The extremes are mathematical checks only. Neither is used as an observation.

### What to look for in another archive

Of 133 dates missing exactly one hour, 35 are already settled. On the remaining **98 dates**, one valid reading would settle the date. Four gaps are in the schedule, 94 outside it. [See every UTC timestamp and threshold in metres](../monterey/targets.csv) or [let an agent check a local log](../../SERIES.md#match-missing-readings).

We tested the method by hiding one hour on each of the 127 complete dates, repeating for every clock hour. Of 3,048 cases, 944 kept the same classification whatever the missing value. The matcher requested the other 2,104 readings. When given the withheld values, it reproduced every original classification. The 98 actual requests remained unresolved in every run. These repeated cases test the algorithm on the same days. They provide no new measurements.

[Counts for each hidden hour](../monterey/recovery.json) · [Reproduce from the archived text](../monterey/recover.py) with `python3 -ESB -m audits.monterey.recover`.

We checked the [NOAA NDBC NetCDF archive](https://dods.ndbc.noaa.gov/thredds/catalog/data/stdmet/46042/catalog.html?dataset=data%2Fstdmet%2F46042%2F46042h2022.nc) against the [text archive](https://www.ndbc.noaa.gov/data/historical/stdmet/46042h2022.txt.gz) at all 8,760 requested timestamps. Both contain 8,329 valid heights, 428 missing values and three absent timestamps. **Zero gaps recovered.** Both encode the same observations. This agreement cannot establish independent confirmation or exclude other sources. Readings at other minutes and estimates derived from other quantities do not satisfy the test.

Optional replay with SciPy installed, from the repository root. The [comparison](check_copy.py) checks the file digests before parsing and compares reported heights at centimetre precision.

```sh
mkdir -p state
curl -fsSL --max-filesize 3000000 https://dods.ndbc.noaa.gov/thredds/fileServer/data/stdmet/46042/46042h2022.nc -o state/46042h2022.nc
python3 audits/wave-peaks/check_copy.py state/46042h2022.nc
```

## Did one-gap dates have larger observed peaks?

**No. Their observed peaks averaged 1.51 cm lower. Leaving out a single month could reverse the sign.**

We used the [previously published comparison](https://github.com/seankd3/science-engine/blob/76fb9fe36b1e0a4319e0f9cba3dc11f965e3733c/next/wave-peaks.json). Each of the 133 Monterey dates missing one reading had at least one complete date in the same month. We included all 35 with an already settled schedule verdict. On each complete date we hid the hour missing from the date under study. We subtracted the mean of those 23-hour control maxima from that date's observed maximum.

[Daily calculations and exact fractions](gaps.json) · [Check the seven numbers](../../REPEAT.md) · [Station observations](../../datasets/monterey-2022.json)

| Month | Complete | One gap | Multiple gaps | Mean difference within month (cm) | Overall difference without month (cm) |
|---|---:|---:|---:|---:|---:|
| 2022-01 | 14 | 13 | 4 | -21.43 | +0.65 |
| 2022-02 | 10 | 11 | 7 | -20.87 | +0.23 |
| 2022-03 | 12 | 9 | 10 | -44.18 | +1.59 |
| 2022-04 | 9 | 11 | 10 | -6.52 | -1.06 |
| 2022-05 | 10 | 16 | 5 | -36.58 | +3.28 |
| 2022-06 | 14 | 6 | 10 | +15.33 | -2.31 |
| 2022-07 | 8 | 16 | 7 | +41.65 | -7.41 |
| 2022-08 | 6 | 14 | 11 | +23.19 | -4.42 |
| 2022-09 | 13 | 7 | 10 | +15.41 | -2.45 |
| 2022-10 | 13 | 10 | 8 | +9.72 | -2.42 |
| 2022-11 | 8 | 11 | 11 | +23.97 | -3.81 |
| 2022-12 | 10 | 9 | 12 | -21.11 | -0.09 |

All 127 complete dates served as controls. No one-gap date was unmatched. The 105 dates with multiple gaps are outside this comparison. The overall mean weights each matched date equally, giving exactly −1,097,183 / 726,180 cm. Omitting January, February, March or May individually changes its sign. The range shows sensitivity to the choice of months. It gives no confidence level. Controls are reused and neighboring dates can share sea conditions.

This first-party analysis cannot tell us the missing heights, why they were missing or how the schedule would perform across all dates. A [second implementation](../../test_gaps.py) checks the calculation on the same source rows. The [follow-up](#what-changed-with-nearby-controls) separates changes in the eligible sample from changes in the comparison group.

```sh
python3 -ESB wavepeaks.py --gaps
python3 -ESB series.py read monterey-2022 --mirror . --gaps
```

## What changed with nearby controls?

**The negative difference did not persist.** Restricting the sample made the difference more negative. Switching to nearby controls on those same dates reversed its sign.

| Gap dates included | Complete controls | Mean difference in observed peak |
|---|---|---:|
| All 133 | Same month | −1.51 cm |
| 114 with neighbors on both sides | Same month | −4.27 cm |
| Those same 114 | Nearest complete day before and after | +0.41 cm |

We followed the [previously published test](https://github.com/seankd3/science-engine/blob/b57c7f97c7bd992cd71d57e685259c804f42bfc6/next/wave-peaks.json). The two neighbors had to fall within seven calendar days, inclusive, in 2022. They could cross a month boundary. We masked the hour missing on the gap day in every comparison. Each gap date had equal weight.

Eight dates lacked a qualifying earlier day and eleven lacked a later day. The 228 control positions used 97 distinct dates. August 23 alone appeared ten times. The exact means on the eligible dates were −279841/65520 and +31/76 cm. The specified additional deletion check was conditional on a negative nearby mean. That condition did not hold.

[Every date and pair](nearby.json) · [Recalculate from raw text](../../test_outcomes.py) · [Trace the project run](../../MCP.md#follow-a-result-after-the-agent-stops)

```sh
python3 -ESB nearby.py
python3 -ESB outcomes.py audits/wave-peaks/9acdd1a3b669cb8c74cd2b140142d93f6aab4f8011a2ada022a6626a2e9e1746.json --mirror seankd3/science-engine=.
```

The report comes from a first-party replay using the fixed test and the same NOAA data. Its illustrative forecast covers one proposed decision. The agent staged the question and ran the archive audit in two jobs. After planning, the reader charged one 613,602-byte file. These counters exclude discovery, development and external human or model costs. A separate implementation rebuilt the pairs and averages from the raw hourly rows. No independent collection or scientific acceptance follows.

**Decision.** Stop varying the matching window. The data still support between 136 and 332 hits over 365 days. Four additional definite misses would reduce the upper bound below 329. The [next test](../../public/v1/questions/wave-peaks.md) needs a new source of original observations at the requested timestamps. Until one appears, leave the question open.

[What if we delete controls even with a positive mean?](../review-checks.md#one-reused-control-day-can-change-the-sign) A separate exploratory check reports every deletion and leaves the original condition intact.

## Reproduce both years

Run these commands in a trusted checkout using standard Python 3.10 or later. They work offline.

```sh
python3 -ESB series.py read bodega-waves --mirror . --peaks 24 6 --tolerance-ticks 25
python3 -ESB wavepeaks.py
python3 -ESB wavepeaks.py --transfer
python3 -ESB wavepeaks.py --bounds
```

The first replays one station. The [second](../../wavepeaks.py) checks the recorded series, recomputes the schedules and fails if the [saved output](result.json) differs. The third checks the baseline fingerprint and applies the six hours unchanged to 2022. The fourth replays the Monterey gaps and checks every date against the saved bounds. The [tests](../../test_series.py) use a separate table reader and decimal arithmetic to check the dates and the evenly spaced results.

Credit NOAA/NWS National Data Buoy Center. See the [source terms, coverage and calibration limits](../../DATA.md#multi-station-comparison). This unofficial analysis has no NOAA endorsement. It concerns historical sampling only. No equipment was controlled.
