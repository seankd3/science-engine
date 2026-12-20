# Measure the shortest next-night forecast

Does the next-night practice test ever give a forecast lead shorter than twelve hours?

[Share evidence or request another review](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml) · [Source dataset](../../../datasets/astroos.json) · [Agent record](sky-gaps.json) · [How review works](../../../RESEARCH.md)

## Next test

**Independently check the forecast times**

Rebuild the elapsed times from the CSV without copying the published table. Check the full split against the practice packet. Does any forecast span less than 12 hours? Identify shared target times at the same station and report how many distinct station and target time pairs occur among the short cases. Cite any disagreement by case.

**If supported** · Retain a warning about short forecasts and publish results by elapsed time in future comparisons. Check for repeated observation times before counting independent examples.

**If contradicted** · Reopen the first-party analysis and identify which time, grouping or exclusion caused the discrepancy before revising any benchmark.

**When to stop** · Stop on invalid or duplicate clocks, mixed stations within a case or disagreement with the frozen packet.

## What we already know

- The practice split uses UTC dates. A date boundary alone does not establish elapsed time or local observing nights.

## How to check a claim

Group by case. Require one station and unique UTC times per case. Sort by time. Exclude cases with fewer than three UTC dates. For each remaining case subtract the last time before the final UTC date from the first time on that date. Give counts, exclusions, min, median, max, and counts and IDs strictly under 6, 12 &#40;primary&#41; and 18 hours. Ignore coordinates.

Reconstruct all eligible cases from the source. Match every history time and target time to the frozen practice packet. Document exclusions and report all three cutoffs, including zeros.

Use the published clocks only. This checks lead time, not object identity, orbit quality or discovery. Keep scores and the original split unchanged.

## Credit

Credit the first verified reconstruction and distinct corrections separately. Repeating the same table is a check.

No observations have been credited.

## Record f63eeb63a74a

**Pending** · `engine-audit` · Receipt [`f63eeb63a74a`](../../../observations/sky-gaps/f63eeb63a74a432d09f8dcbeea6a3288197869bb1889eb0550a983a4d3789854.json)

Seven of 123 eligible forecasts &#40;AHT0031 to AHT0037&#41; cross a UTC date boundary in under 26 minutes. The shortest spans 865.516 seconds. A forecast on the next UTC date can be much closer than a day.

[Cited source](https://github.com/seankd3/science-engine/blob/685012e459dcced67829bd8111683a924cd9e76e/data/astroos.csv) · AstroOS time and station columns, especially AHT0031 through AHT0037. See audits/sky-gaps/result.json for all durations.

**Method** · Sorted each case by UTC, checked one station and unique times, and excluded AHT0002 with two dates. Compared the final prior time to the first time on the final UTC date. All history and target clocks matched the frozen practice packet. The same seven leads fell under 6, 12 and 18 hours.

**Uncertainty** · First-party audit of published times. Six short cases share a target time at one station. No inference about independent observing nights or object identity. Independent verification is open.

**How this shaped the investigation** · Current test

Independently check the forecast times

The first audit found several short forecasts with the same target time. We clarified the public benchmark description and requested a separate reconstruction that counts distinct station and time pairs before drawing conclusions about independent examples.

[Project rationale and evidence](sky-gaps/uses.json) · `ef3048ed608b`
