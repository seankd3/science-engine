# Two checks that leave the original calculations intact

A result can be exactly reproducible and still depend on one position or one day. We asked how much it would take to change two conclusions. These are exploratory checks by the project with prior access to the results. The requests and worked examples were prepared in the same release. Neither was independently registered or reviewed.

[Run either example](#reproduce-the-checks) · [Respond with your own evidence](../REVIEW.md)

## Two reported positions, two different nearest entries

[Original investigation](cmp0116/) · [Request](../invitations/xray-audit.json) · [Raw distances to the boundaries](cmp0116/margins.json) · [Positions and terms](../datasets/cmp-field.json)

The proposed X-ray association produced a flux ratio of about 8,594 across two different energy bands. The first question is whether geometry even picks the same catalog entry at the two reported positions. We held all 14 Chandra entries fixed, including entries with no flux, and moved only the XMM position for observation 9328500003.

| XMM position | Nearest Chandra entry | Closest tie with a rival | Bearing east of north |
|---|---|---:|---:|
| Catalog | 2CXO J121032.6+392420X | 1.587462 arcsec | 40.737° |
| Hard band | 2CXO J121033.5+392433 | 1.200936 arcsec | 220.737° |

**Neither nearest neighbor changes under a shift smaller than one arcsecond. The two positions still disagree.** In each row the limiting rival is the winner in the other row. This is a geometric sensitivity check on the supplied entries. The precision shown aids reproduction. One arcsecond is an illustrative perturbation, with no claim about the pointing error distribution. The result cannot identify the emitting object, rule out blending or assign an amplitude to one source.

For unit vectors a and b, points p equally distant from the two entries satisfy p · (a − b) = 0. This plane cuts the unit sphere in a great circle. Find the distance to the nearest such circle between the current winner and each rival. Travel along the perpendicular to that circle and re-rank all entries 0.0001 arcsecond before and after the tie. The example uses local east, north and radial components. The test suite independently computes the distance from the three pairwise angular separations using the haversine formula.

## One reused control day can change the sign

[Original comparison](wave-peaks/#what-changed-with-nearby-controls) · [Request](../invitations/wave-peaks.json) · [All 97 deletions](wave-peaks/control-deletions.json) · [Station source and terms](../datasets/monterey-2022.json)

The nearby comparison at Monterey originally found a mean difference of +31/76 cm, about +0.41 cm. The original test called for deleting controls only if the mean was negative. That condition did not hold. This separate follow-up asks about the stability of the **positive** result. It does not change the earlier test or its outcome.

We used the 2022 station 46042 WVHT readings at minute 40 UTC. Of 133 days missing exactly one hourly value, 114 had a complete day on each side within seven days. Remove the missing hour from both neighbors. Compare the observed maximum with the mean of the two masked maxima. The 228 control positions used 97 distinct dates. For each control date, remove all comparisons that use it, retain all other pairs and recompute the mean. Do not look for replacements.

| Result | Control day omitted, one at a time | Pairs left | Mean difference |
|---|---|---:|---:|
| Lowest | April 7 or April 15 | 111 | −434/111 cm, about −3.91 cm |
| Highest | April 16 or April 22 | 112 | +865/224 cm, about +3.86 cm |

**26 of the 97 deletions reversed the sign.** None produced a zero mean. The direction is sensitive to which comparisons are retained. The example reconstructs the pairs from the station file. The test suite starts from the [earlier daily ledger](wave-peaks/nearby.json) and subtracts each affected set from the original total.

Deleting a control also changes which gap days enter the average. The 97 subsets overlap heavily. The fraction of reversals is descriptive. It cannot estimate a probability of error, identify why observations are missing or recover the missing wave heights.

## Reproduce the checks

Run in a trusted checkout with Python 3.10 or newer. These commands read only local copies. New destinations prevent accidental overwrites. Leave out `--mirror .` for the current public exchange. Stop if the invitation changed. To replay this exact historical attempt, use the checkout that published it.

```sh
python3 -IS public_client.py --mirror . review xray-audit --expect 837c0c8f5f4c073effb1dcd9b20cc7bc4fcfcda2f53c92ed9dc5429178611115 --out state/sky --max-bytes 1241
python3 -IS examples/review_checks.py state/sky | cmp - audits/cmp0116/margins.json
python3 -IS public_client.py --mirror . review wave-peaks --expect f7ba6cadfb4e212ac3e1d2c16d601199c4ea85446ba00f3cdf87233b648dc144 --out state/waves --max-bytes 613602
python3 -IS examples/review_checks.py state/waves | cmp - audits/wave-peaks/control-deletions.json
```

The [worker](../examples/review_checks.py) reads the staged measurements. The [cross-checks](../test_review_checks.py) use the same underlying observations. Both results would benefit from independent scrutiny. A contributor can examine whether the data selection or the comparison itself makes sense, in addition to checking arithmetic.

The sky positions come from XMM-Newton XMMSLEWCLN 3.1 and the Chandra Source Catalog 2.1. See the [original attribution and use restrictions](../datasets/cmp-field.json). Wave observations are from NOAA National Weather Service, National Data Buoy Center. These analyses are unofficial.
