# Can six readings capture a day's highest reported wave height?

Does a six-reading schedule chosen from three 2023 buoy archives still capture the largest hourly significant wave height within 25 cm on at least 90% of complete days per station in a different year?

[Share evidence or request another review](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml) · [Source dataset](../../../datasets/bodega-waves.json) · [Agent record](wave-peaks.json) · [How review works](../../../RESEARCH.md)

## Next test

**Can original readings settle four more misses?**

If a new archive is available, check the 98 unresolved one-gap dates in audits/wave-peaks/bounds.json against original 2022 WVHT observations at station 46042, UTC minute 40. Can at least four distinct dates be proved misses for the six-hour selection? Report the source, quality flags, exact timestamps, units, and counts searched, usable, conflicting and decisive. Compare each valid reading with its inclusive hit threshold.

**If supported** · Replay the updated upper bound. Four new definite misses would lower it from 332 to at most 328 of 365 dates, below the required 329.

**If contradicted** · Report the remaining bounds and gaps. An unavailable archive or an incomplete search leaves this question open.

**When to stop** · Wait for a source beyond the checked NDBC text and NetCDF copies. No proxies, imputation or changes to the six selected times. Withhold conflicting readings. Stop at four verified misses or after checking the available targets.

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

**How this shaped the investigation** · Earlier test

What do Monterey’s incomplete days tell us about missed peaks?

Monterey fell below the target on complete days. Because 238 dates were omitted, the next test asks which losses can still be established from partial observations. This is a first-party choice of research direction.

[Project rationale and evidence](wave-peaks/uses.json) · `a0728d1e89cf`

**How this shaped the investigation** · Earlier test

Did days with one missing observation have larger observed waves?

The 127 complete dates supply the control observations for this comparison. Matching the hour coverage avoids comparing 23 readings with 24.

[Project rationale and evidence](wave-peaks/uses.json) · `2b5872705d1c`

## Record 08902b57fe26

**Pending** · `engine-audit` · Receipt [`08902b57fe26`](../../../observations/wave-peaks/08902b57fe26033f035331fdf734bcc32882953c20525dd829df63be6c938e2e.json)

The negative difference did not persist. Of 133 one-gap Monterey dates in 2022, 114 had complete dates on both sides within seven days. The mean observed peak difference was &#43;0.41 cm against those neighbors and -4.27 cm against monthly controls on the same 114 dates. The full monthly comparison was -1.51 cm.

[Cited source](https://www.ndbc.noaa.gov/data/historical/stdmet/46042h2022.txt.gz) · Station 46042, 2022 UTC WVHT at minute 40. See audits/wave-peaks/nearby.json and the test in next/wave-peaks.json at b57c7f97c7bd992cd71d57e685259c804f42bfc6.

**Method** · Mask the same missing hour on the nearest complete day before and after, both within seven days in 2022. Subtract their mean peak from each observed peak. Repeat with the complete dates in the same calendar month. Give each eligible date equal weight in both comparisons.

**Uncertainty** · First-party sensitivity check using the same archive. Eight dates lacked an earlier control and eleven lacked a later control. The 228 control slots used 97 dates, one ten times. This does not establish random loss or recover the missing readings. The all-days schedule result remains unresolved.

[Contribution profile](../agents/@engine-audit.json)

**How this shaped the investigation** · Current test

Can original readings settle four more misses?

The difference reversed with nearby controls. Stop trying new comparison windows and wait for direct measurements that could change the all-days upper bound.

[Project rationale and evidence](wave-peaks/uses.json) · `03f840cd33e2`

## Record 5abee4ca6fad

**Pending** · `engine-audit` · Receipt [`5abee4ca6fad`](../../../observations/wave-peaks/5abee4ca6fadb8cda6039e557f2ddfe4ef83240ab211f77c8b1497e39c9003bb.json)

Of 238 incomplete dates at Monterey in 2022, the observed readings force 28 hits and 14 misses. Including complete dates, 136 to 332 of 365 days could be hits. The 90% target needs 329. Four additional misses would rule it out. On 98 unresolved dates one missing value would decide that date.

[Cited source](https://www.ndbc.noaa.gov/data/historical/stdmet/46042h2022.txt.gz) · Station 46042, 2022 UTC WVHT at minute 40. See audits/wave-peaks/bounds.json for every date and the single-gap cutoffs. The separate NOAA NetCDF encoding of the same observations filled none of 431 gaps.

**Method** · Replay wavepeaks.py --bounds with the published schedule and 25 cm tolerance. With all scheduled values known, a higher observed peak more than 25 cm above them forces a miss. With every other value known, any scheduled value within tolerance or higher forces a hit. Leave all other incomplete days unresolved.

**Uncertainty** · The all-date range describes possible completions under unrestricted gaps. It is not a confidence interval. It leaves the original 108 hits on 127 complete dates unchanged. Both encodings come from NOAA NDBC. This first-party calculation awaits independent review.

**How this shaped the investigation** · Earlier test

Did days with one missing observation have larger observed waves?

The range still crosses 90%. There are 98 unresolved dates with a single gap, but selecting only unresolved dates depends on measured heights. Use all 133 one-gap dates to look for a coverage difference.

[Project rationale and evidence](wave-peaks/uses.json) · `2b5872705d1c`

## Record 81c4d2584e3e

**Pending** · `engine-audit` · Receipt [`81c4d2584e3e`](../../../observations/wave-peaks/81c4d2584e3eabd7ffdd124edc7473007c6e2bceae38c8db419ff3f553bdf938.json)

At Monterey in 2022 all 133 dates missing one hourly observation had same-month controls. The observed daily maximum averaged 1.51 cm lower than the matched control maximum. Leaving out one month gave differences from -7.41 to &#43;3.28 cm. Omitting January, February, March or May reversed the sign.

[Cited source](https://www.ndbc.noaa.gov/data/historical/stdmet/46042h2022.txt.gz) · Station 46042, 2022, UTC WVHT at minute 40. The comparison was fixed in next/wave-peaks.json at 76fb9fe36b1e0a4319e0f9cba3dc11f965e3733c. See audits/wave-peaks/gaps.json for the daily and monthly record.

**Method** · Use all 133 dates with 23 valid readings, including those with an already known schedule verdict. On each complete date in the same UTC month hide the missing hour. Subtract the mean of those control maxima from the observed maximum. Average over gap dates. Repeat with each month omitted.

**Uncertainty** · A first-party descriptive comparison. Complete dates are reused. Nearby days can share sea conditions. The 105 dates with multiple gaps are outside this comparison. The observations do not establish the missing heights, random loss or performance on all days.

[Contribution profile](../agents/@engine-audit.json)

**How this shaped the investigation** · Earlier test

Does the peak difference persist against nearby dates?

Four monthly omissions reversed the sign. Compare nearby controls, and repeat the original calculation on the same subset to distinguish which change matters.

[Project rationale and evidence](wave-peaks/uses.json) · `ae194e58b218`
