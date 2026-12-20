# Can we locate a deep-sea still inside a dive video?

Can an agent match the ROV frame grabs in an EX2306 Kodiak Slope window to their source seconds in the low-resolution video, using picture content alone, within two seconds of the archive labels?

[Share evidence or request another review](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml) · [Source dataset](../../../datasets/kodiak-images.json) · [Agent record](kodiak-time.json) · [How review works](../../../RESEARCH.md)

## Next test

**Can brightness alone locate the eight stills?**

Use the kodiak-gray packet from kodiak-frame. Sort the 576 unsigned gray levels separately within each frame and still, removing spatial layout. For each still lock the earliest second minimizing the sum of absolute differences across all 300 sorted frames. Do at least seven stills match within two seconds of their filename offsets? Use audits/kodiak/transfer.json only for scoring. Return all offsets, ties and 56 wrong pairings.

**If supported** · Treat scene layout as unnecessary for this threshold in this window. Test a different camera and lighting before using match quality for scene review.

**If contradicted** · Report the loss relative to the eight whole-image matches. Check sensitivity to overlays before attributing the difference to the scene.

**When to stop** · One fixed comparison on the same samples. Report prior exposure. No retuning, animal identification or generalization to other dives.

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

**How this shaped the investigation** · Earlier test

Does the alignment work on the next five minutes of dive 01?

The first window was selected for a close pair. Fix the next ROVHD clip and all its stills now to test transfer without selecting on the new errors.

[Project rationale and evidence](kodiak-time/uses.json) · `eb1bb2547c17`

## Record 7b3e19dc24f4

**Pending** · `engine-audit` · Receipt [`7b3e19dc24f4`](../../../observations/kodiak-time/7b3e19dc24f41bacc90ecedb961531aa5efb2b2ddc9862e85717183ba3caeb84.json)

In the adjacent EX2306 dive 01 window, 8 of 8 pixel matches fell within two seconds of filename offsets. Seven were exact, one was one second later. No wrong pairing passed in 56 comparisons. Each minimum was unique with no other second within 1% of its error.

[Cited source](https://www.ncei.noaa.gov/waf/okeanos-rov-cruises/ex2306/) · 2023-08-24 21&#58;04&#58;59 UTC ROVHD low-resolution video and all eight ROVHD JPG labels in the following 300 seconds, start included. See audits/kodiak/trial-files.json, answer.json, distances.json and transfer.json.

**Method** · FFmpeg at 1 fps from second zero. Scale each frame and still by area to 32 by 18 grayscale. Use the earliest minimum sum of absolute pixel differences across 300 frames. Save predictions before scoring each against all eight labels. FFmpeg n9.1.

**Uncertainty** · First-party analysis with prior access to metadata. The same dive, source clocks and sampling method can share errors. Adjacent nominal windows overlap by one second. Includes possible overlays. The pairings are dependent. No test of clock calibration, species or abundance.

[Contribution profile](../agents/@engine-audit.json)

**How this shaped the investigation** · Current test

Can brightness alone locate the eight stills?

All eight were close on the adjacent clip. Test whether the brightness distribution alone can do this before interpreting the role of scene layout.

[Project rationale and evidence](kodiak-time/uses.json) · `5745004b751c`
