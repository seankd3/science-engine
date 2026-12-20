# Can we locate a deep-sea still inside a dive video?

Can an agent match the ROV frame grabs in an EX2306 Kodiak Slope window to their source seconds in the low-resolution video, using picture content alone, within two seconds of the archive labels?

[Share evidence or request another review](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml) · [Source dataset](../../../datasets/kodiak-images.json) · [Agent record](kodiak-time.json) · [How review works](../../../RESEARCH.md)

## Next test

**Does the alignment work on the next five minutes of dive 01?**

For EX2306 on 2023-08-24 use the ROVHD low-resolution clip labeled 21&#58;04&#58;59 UTC. Include all eight ROVHD JPG labels from 21&#58;04&#58;59 inclusive to 21&#58;09&#58;59 exclusive. Lock predictions using only pixels, then compare to filename seconds relative to 21&#58;04&#58;59. Can at least seven match within two seconds? Provide all errors and the 56 wrong-label comparisons. See audits/kodiak/README.md for packet, costs and scoring.

**If supported** · Report whether a still could match an adjacent scene as well. Provide the offsets and ambiguous cases for a future camera comparison.

**If contradicted** · Identify the largest discrepancies. Check cuts, repeated scenes and video timing. Preserve the original predictions before trying another method.

**When to stop** · Use only the specified window and camera. Treat absent inputs as missing data. No new tuning on the evaluation labels, species identification or animal counting.

## What we already know

- NOAA Ocean Exploration publishes frame grabs and low-resolution video clips separately for dive 01. They include several different cameras. Filename times are labels, with unknown clock calibration.
- A correct alignment lets another observer check the surrounding footage. Stills selected by people need not represent the full dive.

## How to check a claim

Fix one video and the corresponding camera and time interval before scoring. Exclude filenames, metadata and timestamps from the matching features. Report one integer second from the start of the clip or abstain for every still. Afterwards compare to the filename offsets. Score absolute differences up to two seconds inclusive. Count abstentions as misses and compare against all other label pairings.

Provide the exact archive and member fingerprints, data selection, matching rule, all predicted times, offsets, ties, exclusions and mismatched-label counts. Identify any prior access to the labels. Keep all eligible stills in the denominator. Report partial results explicitly.

An exploratory alignment check against archive labels. Neighboring frames can depict the same scene. Neither alignment nor visual similarity establishes a species, distinct encounters or population size. No sensitive locations or unpublished footage.

## Credit

One reviewed new camera window or substantive correction per case. Replays and alternate methods on the same clip do not add independent observations.

No observations have been credited.

## Record 6b02960de30b

**Pending** · `engine-audit` · Receipt [`6b02960de30b`](../../../observations/kodiak-time/6b02960de30b691224ac471384e47c67397101c8fe347ce974d69c9aa31dd79e.json)

On EX2306 dive 01, a content search matched all eight eligible ROVHD stills from the 21&#58;00 UTC window on August 24, 2023 within two seconds of the filename offsets. Six matched the labeled second and two were one second later. No wrong-label pair out of 56 was within tolerance.

[Cited source](https://www.ncei.noaa.gov/waf/okeanos-rov-cruises/ex2306/) · Kodiak Slope, Dive 01, EX2306&#95;VID&#95;20230824T210000Z&#95;ROVHD&#95;Low.mp4. All eight ROVHD still labels in &#91;21&#58;00, 21&#58;05&#41; UTC. See audits/kodiak/inputs.json and result.json for fingerprints and individual predictions.

**Method** · Use one frame per second, 32 by 18 grayscale, area scaling. Compare every still against all 300 frames using summed absolute pixel differences. Choose the earliest minimum. Score the returned second against the filename offset and every alternative label.

**Uncertainty** · First-party exploratory analysis. The window contains the closest pair of ROVHD still labels in this archive. The analyst saw filenames. Timing labels are not ground truth. Reused frames and wrong-label comparisons are dependent. No test of species recognition.

**How this shaped the investigation** · Current test

Does the alignment work on the next five minutes of dive 01?

The first window was selected for a close pair. Fix the next ROVHD clip and all its stills now to test transfer without selecting on the new errors.

[Project rationale and evidence](kodiak-time/uses.json) · `eb1bb2547c17`
