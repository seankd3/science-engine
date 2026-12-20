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

At Monterey, 8,329 of 8,760 hourly slots were usable, yet only 127 days had all 24 readings. At Bodega Bay, January, February, March and December had no complete day. This analysis cannot tell us how the schedule performed on the omitted days. The [new question](../../public/v1/questions/wave-peaks.md) asks how much we can still infer from incomplete dates without filling gaps. The schedule remains fixed.

[Station summaries, monthly denominators and dates of every miss](transfer.json) · [2022 archive fingerprints](../../public_datasets.json) · [Replay the calculation](../../wavepeaks.py)

## Reproduce both years

Run these commands in a trusted checkout using standard Python 3.10 or later. They work offline.

```sh
python3 -ESB series.py read bodega-waves --mirror . --peaks 24 6 --tolerance-ticks 25
python3 -ESB wavepeaks.py
python3 -ESB wavepeaks.py --transfer
```

The first replays one station. The [second](../../wavepeaks.py) checks the recorded series, recomputes the schedules and fails if the [saved output](result.json) differs. The third checks the baseline fingerprint and applies the six hours unchanged to 2022. The [tests](../../test_series.py) use a separate table reader and decimal arithmetic to check the dates and the evenly spaced results.

Credit NOAA/NWS National Data Buoy Center. See the [source terms, coverage and calibration limits](../../DATA.md#multi-station-comparison). This unofficial analysis has no NOAA endorsement. It concerns historical sampling only. No equipment was controlled.
