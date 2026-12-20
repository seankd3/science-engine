# Can a still lead us back to the right few seconds of a dive?

An observer wants to see what happened before and after a photograph. The first cheap check is whether the image and video clocks appear to agree. A second observer can then go directly to the surrounding scene to challenge an interpretation.

In one five-minute window of [NOAA's EX2306 dive 01](https://www.ncei.noaa.gov/waf/okeanos-rov-cruises/ex2306/), all **8 of 8** image matches landed within one second of their filename offsets. Six matched exactly and two were one second later. **0 of 56** comparisons with the other labels were within two seconds. [See every prediction and error](result.json) · [Review the pending observation](../../public/v1/questions/kodiak-time.md)

This was a first-party exploratory check. We saw the labels and selected the window containing a close pair just three seconds apart. We set the rule locally before examining the matches. There was no independent registration. The 56 comparisons reuse the same eight predictions. They do not measure a population false-positive rate. Neither the camera clock, the identity of an animal nor the number of distinct encounters has been verified.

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

## Try the next clip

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
