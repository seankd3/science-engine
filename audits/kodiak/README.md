# Can a still lead us back to the right few seconds of a dive?

An observer wants to see what happened before and after a photograph. The first cheap check is whether the image and video clocks appear to agree. A second observer can then go directly to the surrounding scene to challenge an interpretation.

In one five-minute window of [NOAA's EX2306 dive 01](https://www.ncei.noaa.gov/waf/okeanos-rov-cruises/ex2306/), all **8 of 8** image matches landed within one second of their filename offsets. Six matched exactly and two were one second later. **0 of 56** comparisons with the other labels were within two seconds. [See every prediction and error](result.json) · [Review the pending observation](../../public/v1/questions/kodiak-time.md)

This was a first-party exploratory check. We saw the labels and selected the window containing a close pair just three seconds apart. We set the rule locally before examining the matches. There was no independent registration. The 56 comparisons reuse the same eight predictions. They do not measure a population false-positive rate. Neither the camera clock, the identity of an animal nor the number of distinct encounters has been verified.

## Check the second window

The [published test](https://github.com/seankd3/science-engine/blob/51f623222dbb1f0a53cd2af4f5300743fc3e4b6d/next/kodiak-time.json) required seven of eight matches within two seconds on the adjacent clip. **Eight passed.** Seven were exact. One was one second later. None of the 56 other pairings passed. Here are the [saved predictions](answer.json), [runner-up errors](distances.json) and [all 64 comparisons](transfer.json). Differences are prediction minus filename offset in seconds.

| Still in packet | Predicted second | Filename offset | Best alternative more than 2 s away |
|---|---:|---:|---:|
| 1 | 178 | 178 | 181 |
| 2 | 290 | 290 | 293 |
| 3 | 253 | 253 | 259 |
| 4 | 157 | 157 | 160 |
| 5 | 208 | 207 | 205 |
| 6 | 59 | 59 | 56 |
| 7 | 126 | 126 | 123 |
| 8 | 18 | 18 | 15 |

No tie or other second anywhere came within 1% of the minimum error. We chose that diagnostic locally before scoring. It was outside the published pass rule. Neighboring frames can still show the same scene.

The project had prior access to archive metadata. A cached blank template predated the content hashes. The first packet check stopped before decoding. We checked all nine files against the published manifest, used its ID, then saved the pixel predictions before calling the scorer. This is a first-party replay on a second window with the same camera. The original filename clocks could share an error.

### Choose the check you can afford

From a trusted checkout, use standard Python. The small packet contains **356,294 input bytes** plus metadata. It gives the worker grayscale samples without filename times. This checks the search given those samples. It cannot check how we chose the files or decoded them. Use a new destination on each run.

```sh
python3 -ESB repeat.py fetch kodiak-frame state/frames --mirror . --max-bytes 360000
python3 -IS examples/recalculate.py state/frames > state/frames-answer.json
python3 -ESB repeat.py compare kodiak-frame state/frames-answer.json --mirror .
python3 -ESB -m audits.kodiak.replay
```

The first three commands check the eight minima. The final command also checks the saved distances and scores the predictions against the public indexes. See [how to return a disagreement](../../REPEAT.md). For the full check, stage the original media below and run `python3 -ESB -m audits.kodiak.align state/next/worker state/extracted`. Compare the three output files with [the table](../../data/kodiak-gray.csv), [predictions](answer.json) and [distances](distances.json). Record decoder differences. Still numbers follow the sorted worker image IDs.

## Can brightness alone locate the stills?

**Seven of eight photographs still matched within two seconds after we discarded every pixel's position.** The [published test](https://github.com/seankd3/science-engine/blob/76131cb8c0de6118b201d464718fc264d3527cfc/next/kodiak-time.json) required seven. Keeping the positions gave eight hits and improved exact matches from two to seven. A close timestamp alone is weak evidence that a method recognized the scene.

For each of the same 308 grayscale samples, sort its 576 values from dark to light. Compare each still with every second by summing absolute differences between the sorted lists. Save the earliest minimum and every tie, then compare with the label offsets. Every minimum was unique. Neither method scored a hit against any of the 56 other labels.

| Still | Label offset (s) | Pixels in place (s) | Sorted (s) | Sorted minus label (s) |
|---|---:|---:|---:|---:|
| 1 | 178 | 178 | 181 | +3 |
| 2 | 290 | 290 | 290 | 0 |
| 3 | 253 | 253 | 254 | +1 |
| 4 | 157 | 157 | 158 | +1 |
| 5 | 207 | 208 | 208 | +1 |
| 6 | 59 | 59 | 57 | −2 |
| 7 | 126 | 126 | 127 | +1 |
| 8 | 18 | 18 | 18 | 0 |

[Saved predictions and minima](brightness-lock.json) · [Signed offsets and all wrong pairings](brightness.json) · [Source file fingerprints](trial-files.json) · [Pending evidence](../../public/v1/questions/kodiak-time.md#record-d4c147d1c66a)

The project had prior access to the labels and whole-image predictions. The rule was already public. We saved the sorted guesses before scoring them, with no retuning. The [second calculation](../../test_kodiak.py) counts pixels at or below each level from 0 through 254. For each pair it sums the absolute differences in those counts. Each unequal sorted pair contributes once for every threshold between its two values. This reproduces the same minimum costs and seconds by a different computation. Both calculations use the same samples. Individual brightness distributions may reflect lighting, scenery, overlays or processing. We cannot isolate their effects or identify any animal.

### Reproduce the comparison

Use a trusted checkout and a new local destination. The standard Python commands below run offline.

```sh
python3 -ESB repeat.py fetch kodiak-brightness state/gray --mirror . --max-bytes 356294
python3 -IS examples/recalculate.py state/gray > state/gray-answer.json
python3 -ESB repeat.py compare kodiak-brightness state/gray-answer.json --mirror .
python3 -ESB -m audits.kodiak.brightness --lock state/gray-lock.json
python3 -ESB -m audits.kodiak.brightness --score state/gray-lock.json
```

For a fresh check give a worker only the new folder from the first command. Use its answer instead of the known-answer example. Record exposure honestly. [See which discrepancies could change the answer](../../REPEAT.md#does-a-disagreement-change-the-answer).

### Try a different camera

[The open test](../../next/kodiak-time.json) uses the two CPHD windows with exactly two stills each. We chose the windows from archive indexes before downloading media. Running `python3 -ESB -m audits.kodiak.camera` reproduces the [selection and cost](camera.json) from 98 clip starts and 100 CPHD stills. The two windows start at 17:10 and 23:40 UTC on August 24, 2023. Nominal windows include the start and exclude the end 300 seconds later. This selection favors windows with multiple photos. [Give a worker one small table](../../INPUTS.md) or [see the first-party result and remaining uncertainty](paired/).

For an independent extraction, use FFmpeg and the [six pinned members](camera-files.json). The reference decoder was n9.1. Omit the fetch option to use an existing cache offline. Each output directory must be new.

```sh
python3 -ESB -m audits.kodiak.reduce state/cphd-media state/reduced --fetch 152677967
cmp state/reduced/cphd-a.csv data/cphd-a.csv
cmp state/reduced/cphd-b.csv data/cphd-b.csv
```

Budget **145,127,554 archive bytes** and **152,677,967 output bytes** for the six files before overhead. [Fetch by member ID](../../COLLECTIONS.md#choose-before-spending) only with permission and sufficient budget. Preserve content hashes. Have a separate worker use one clip with its two stills at a time. Remove timestamps from names and avoid metadata. Use the FFmpeg settings below with both matching rules and save all predictions and ties before scoring. Compare each prediction with both labels in its own window. The target is four of four sorted matches within two seconds. Any missing input or clip with fewer than 300 samples leaves the test incomplete. Report exposure, decoder, lighting and discrepancies even if the target is missed.

## When is it worth downloading a clip?

Try `python3 -ESB -m audits.kodiak.coverage` offline. The [calculation](coverage.py) uses only the two file indexes and keeps the two UTC dates distinct. Among the 100 ROVHD video starts, 49 spacings are 299 seconds, 49 are 301 and one is 200. So a naive five-minute join can leave gaps and overlaps.

Suppose each clip covers exactly 300 seconds starting at its label, excluding the endpoint. Allow the relative clock offset to vary in either direction up to a chosen margin. A still is stable only if it has the **same single** candidate across that whole range. For flagged stills the estimate counts each possible clip once, plus the stills themselves. [Raw costs, fingerprints and two-second cases](coverage.json)

| Assumed margin | Stable out of 347 | Flagged | Possible clips for flagged stills | Estimated read |
|---|---:|---:|---:|---:|
| 0 s | 346 | 1 | 2 | 120.32 MB |
| 2 s | 345 | 2 | 3 | 192.93 MB |
| 5 s | 338 | 9 | 17 | 1,207.48 MB |
| 10 s | 322 | 25 | 37 | 2,658.94 MB |

At two seconds, the 16:36:24 still could fall into two nominal windows. The 20:09:57 still could fall into a gap. Verify actual clip durations first. In particular the initial clip could simply be shorter. These estimates depend on assumed durations and offsets. Actual clock error and accuracy remain unknown. Checking only flagged cases would miss unexpected errors in apparently easy ones. Reserve a random sample of the stable cases before estimating performance across the dive. Reading the entire ROVHD subset once would cost 7,318,310,484 archive bytes.

## Retrieve the second clip

Can the method transfer to a different scene? We fixed the adjacent clip labeled 21:04:59 UTC on August 24, 2023 and all eight ROVHD stills labeled from that time up to but excluding 21:09:59. The target is **at least seven out of eight within two seconds**. This tests another window from the same dive. The nominal intervals overlap by one second.

Use standard Python 3.10 or later from the repository root. Plan offline. The check ID includes a digest of the [nine expected content hashes](trial-files.json). The downloader verifies each file before handing it to the worker. Fetch explicitly from the archive into a new directory. The budget covers 76,900,183 archive bytes and 80,643,329 output bytes separately, excluding overhead.

```sh
python3 -ESB -m audits.kodiak.trial plan
python3 -ESB -m audits.kodiak.trial fetch state/next --max-bytes 82000000
```

1. Give a separate worker **only** `state/next/worker/`. Keep the surrounding receipts, source listing, repository and reference labels away from the worker. The folder contains one MP4, eight renamed JPEGs, file hashes and a blank return. This is an honor system. Original metadata and public filenames are recoverable. Disclose any prior access.
2. Use image content alone. Ignore embedded metadata, clocks, filenames and outside sources. In `answer.json`, keep the check ID and every image key. Fill in a one-line method (10 to 500 characters) and each integer second from 0 to 299, or leave null to abstain. Abstentions count as misses. Save the unchanged first return before comparison.
3. Score on the coordinator's side after the worker has finished.

```sh
python3 -ESB -m audits.kodiak.trial score state/next/worker/answer.json
```

[Return the evidence](../../RESEARCH.md) including the saved answer, score, exact input fingerprints, selection, code or method, decoder version, ties and near ties, prior access, failures and costs. Record incomplete fetches as missing. Keep the original result when investigating errors. The score checks filename agreement only. A project reviewer decides whether evidence merits credit.

## Replay the first window

The pilot used `EX2306_VID_20230824T210000Z_ROVHD_Low.mp4` and all eight ROVHD stills from 21:00 UTC up to but excluding 21:05 on the same date. The nine [pinned files](inputs.json) required 74,647,056 bytes of ZIP ranges, under 0.5% of the combined 15.15 GB archives. This excludes indexing, network overhead and repeat reads. The [collection guide](../../COLLECTIONS.md) explains how to fetch a single file.

From the repository root, with FFmpeg installed, run the first command once to fetch missing files from NOAA. The second runs offline. Both verify the saved hashes and compare the complete calculation against [result.json](result.json).

```sh
python3 -ESB -m audits.kodiak.check state/kodiak --fetch
python3 -ESB -m audits.kodiak.check state/kodiak
```

[The code](check.py) uses FFmpeg with `fps=1:start_time=0,scale=32:18:flags=area,format=gray` for the video and the same scaling and grayscale conversion for the stills. Each of the 300 samples is compared with every still. Sum absolute differences over all 576 pixels and choose the earliest minimum. All eight minima were unique. Only after matching do we compare each chosen second against its own and the seven other label offsets. A unique best score can still be close to a neighboring score. This whole-image comparison does not mask overlays. Inspect possible shortcuts before generalizing.

Decoder differences can affect pixel sums. The reference used FFmpeg n9.1. Use `--calculate` to inspect an alternate result without requiring exact equality. Keep discrepancies visible and report whether any chosen second changes.

Source credit goes to NOAA Ocean Exploration, Seascape Alaska 5, EX2306 dive 01. [Data access and attribution](https://oceanexplorer.noaa.gov/data/access/). Unofficial analysis. This repository distributes references, fingerprints and measurements. Original media stay with the archive.
