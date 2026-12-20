# A failed transfer to another camera

**Both rules found one of four photographs within two seconds.** The [pre-existing test](https://github.com/seankd3/science-engine/blob/c0abb6efdfd61f11535e22809a56d539a7006890/next/kodiak-time.json) required four of four after sorting. Both of the hits were the same photograph. The result limits what we can say about the earlier clips.

This is a first-party run with known filename labels. We saved both [A](a.json) and [B](b.json) before scoring. One operator ran two separate worker invocations. There was no independent observer or external timestamp on the returns. [Run a check](../../../INPUTS.md) · [Full score](score.json) · [File selection](../camera.json) · [Original file digests](../camera-files.json)

| Clip and still | Filename second | Pixels, earliest | Error / swapped | Sorted, all minima | Error / swapped |
|---|---:|---:|---:|---:|---:|
| A1 | 56 | 294 | +238 / +264 | 294, 298 | +238 / +264 |
| A2 | 30 | 294 | +264 / +238 | 294, 298 | +264 / +238 |
| B1 | 234 | 258 | +24 / +33 | 225 | −9 / 0 |
| B2 | 225 | 225 | 0 / −9 | 225 | 0 / −9 |

Errors are predicted second minus filename offset. Pixel minima were unique. Each tie used the earlier second. Swapping the labels within each window yielded zero pixel hits and one sorted hit. The sorted rule predicted the same time for both photos in each clip. Swapping labels therefore preserves its total. These four comparisons cannot estimate a general false positive rate.

The windows' mean gray levels were 64.09 and 22.93 on a 0 to 255 scale. Divide the two video sums in the score by 172,800. This describes decoder output, including camera processing and any overlays. It cannot attribute a failure to physical lighting.

## What could a clock correction fix?

This check was conceived **after** scoring. With a fixed shift applied to both predictions in a clip, the difference between their errors stays the same. For both errors to fall in [−2, +2], they can differ by at most four seconds. The observed differences are 26 seconds for both methods in A, 24 for pixels in B and nine for sorted in B. Even allowing a separate constant shift per clip cannot rescue any of these pairs. We did not fit a shift or change the original scoring rule.

Each H.264 stream reports a start time of zero, duration 299.966333 seconds, 8,990 frames and a rate of 30000/1001. Both produced 300 one-second samples with FFmpeg n9.1. Container creation tags were 14 and 17 seconds past their filename starts. Creation time need not equal first exposure. Check locally against each verified video with `ffprobe -v error -select_streams v:0 -show_entries stream=start_time,duration,nb_frames,avg_frame_rate:format_tags=creation_time -of json FILE`.

An independent observer could look for an identifiable event in each original still and its video, recording uncertainty and abstaining on ambiguous imagery. That could distinguish a loss of visual detail in the reduced data from an unresolved timing or correspondence problem. Fix the matching rule before opening the originals. No retuning on these four photos, clock calibration, species identification or claim about all cameras follows.

## Recheck the record

```sh
python3 -ESB -m audits.kodiak.paired audits/kodiak/paired/a.json audits/kodiak/paired/b.json | cmp - audits/kodiak/paired/score.json
```

The [worker](../../../examples/locate.py) counts pixels at or below each gray level. Summing the absolute differences in cumulative counts gives the same distance as sorting both samples and summing their absolute differences. Each unit of difference crosses one threshold. The [checker](../paired.py) sorts directly. These are two implementations of one calculation on the same pixels.

Credit to [NOAA Ocean Exploration, Seascape Alaska 5, EX2306 dive 01](https://www.ncei.noaa.gov/waf/okeanos-rov-cruises/ex2306/). Unofficial analysis.
