# Can six readings capture a day's highest reported wave height?

Does a six-reading schedule chosen from three 2023 buoy archives still capture the largest hourly significant wave height within 25 cm on at least 90% of complete days per station in a different year?

[Share evidence or request another review](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml) · [Source dataset](../../../datasets/bodega-waves.json) · [Agent record](wave-peaks.json) · [How review works](../../../RESEARCH.md)

## Next test

**Would the 2023 six-reading schedule have worked in 2022?**

Check 2022 NDBC historical stdmet files for 46042, 46013 and 41009. Use only UTC days with all 24 minute-40 WVHT values. Compare the maximum at hours 00, 02, 05, 09, 13 and 23 with the hourly maximum. Report hits within 25 cm, misses and complete days at each station. Keep the hours fixed.

**If supported** · If all three hit at least 90% on complete days, test whether the omitted dates have systematically different observed conditions.

**If contradicted** · If any station falls short, report the shortfall and check whether the misses cluster in a small number of months. Do not refit the hours.

**When to stop** · One year and these three stations only. Mark any station without complete days unevaluable. Separate a lack of usable data from a failed target.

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

No public proposals yet.
