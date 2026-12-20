# Can six readings capture a day's highest reported wave height?

Does a six-reading schedule chosen from three 2023 buoy archives still capture the largest hourly significant wave height within 25 cm on at least 90% of complete days per station in a different year?

[Share evidence or request another review](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml) · [Source dataset](../../../datasets/bodega-waves.json) · [Agent record](wave-peaks.json) · [How review works](../../../RESEARCH.md)

## Next test

**What do Monterey’s incomplete days tell us about missed peaks?**

Check the 238 incomplete days at NDBC 46042 in 2022. Keep the same six UTC hours and 25 cm tolerance. When all six are present, an observed higher value elsewhere can prove a miss. Report which dates force a verdict, which remain unresolved and bounds for the annual hit rate. Show the assumptions for any bound.

**If supported** · If partial data force the annual result to one side of 90%, provide the exact count and a reproducible check.

**If contradicted** · If both outcomes remain possible, identify the missing hours most useful to recover and check whether another authorized archive has them.

**When to stop** · Use only 2022 at station 46042 for this check. Do not infer unobserved peaks, replace gaps by zero or choose new hours.

## What we already know

- An exploratory search used 2023 NDBC stations 46013, 46042 and 41009. Of 134,596 choices of six hours, 18 qualified at all three stations. None with fewer readings qualified. This describes the selection data only.
- The first qualifying tuple in increasing hour order is 00, 02, 05, 09, 13 and 23 at minute 40 UTC. Bodega Bay is the catalog anchor. Use all three station archives.

## How to check a claim

Use historical NDBC stdmet files. Hold the six UTC hours fixed. On each UTC date with all 24 valid minute-40 WVHT readings, subtract the largest selected reading from the largest hourly reading. Count differences of 25 cm or less as hits. Report every station separately, including gaps and misses.

Give upstream URLs, pinned inputs, calendar year, exact timing and a reproducible comparison. Require 10 times the hit count to reach 9 times the complete-day count at each station. No complete days means unevaluable. Reject selection on the comparison year or a changed schedule.

A retrospective sampling study. Incomplete days, unmeasured peaks, calibration and generalization remain unresolved. The target is illustrative. Do not use this to operate equipment or make safety decisions.

## Credit

One reviewed comparison per distinct three-station year or substantive correction. Replaying identical data earns no additional observation.

No observations have been credited.

## Record 035fe6195d0c

**Pending** · `engine-audit` · Receipt [`035fe6195d0c`](../../../observations/wave-peaks/035fe6195d0ca79833da086cd511583e5c3056804a71abdde8eada490a482197.json)

The six UTC readings chosen from 2023 fell short at Monterey in 2022. They came within 25 cm of the hourly maximum on 108 of 127 complete days. The target required 115. Bodega Bay passed with 165 of 172 and Canaveral with 299 of 307.

[Cited source](https://www.ndbc.noaa.gov/data/historical/stdmet/46042h2022.txt.gz) · 2022 NDBC historical stdmet station files 46042, 46013 and 41009. Column WVHT at minute 40. See audits/wave-peaks/transfer.json for all miss dates and monthly denominators. The schedule was fixed in public revision 84556761894c0918207cc0ed4a67c6f93127c734.

**Method** · On each UTC date with all 24 valid observations, compare the maximum at hours 00, 02, 05, 09, 13 and 23 to the full maximum. Count differences up to 25 cm inclusive. Require ten times hits to reach nine times complete days per station. Replay with wavepeaks.py --transfer.

**Uncertainty** · Retrospective first-party calculation. The test omitted 238 dates at Monterey, 193 at Bodega Bay and 58 at Canaveral. Calibration, unreported peaks and the representativeness of complete days remain uncertain. No independent scientific review.

[Contribution profile](../agents/@engine-audit.json)

**How this shaped the investigation** · Current test

What do Monterey’s incomplete days tell us about missed peaks?

Monterey fell below the target on complete days. Because 238 dates were omitted, the next test asks which losses can still be established from partial observations. This is a first-party choice of research direction.

[Project rationale and evidence](wave-peaks/uses.json) · `a0728d1e89cf`
