# Did one X-ray source really change by 8,594 times?

**The division works. The source identification is unresolved.** The proposed Chandra source is one of three catalog entries near the first XMM detection. Changing which XMM position we use changes which entry is closest. The two flux measurements also cover different energy ranges. Keep CMP0116 as a candidate and withhold an amplitude for any single object.

This is an exploratory check of one [AstroOS candidate](https://github.com/seankd3/astro-discoveries/blob/da002a64f4a1500fb0938cb5a4ded500db21e4db/gold_samples/xray_swings_gold_verified.csv) on 20 December 2026. See the [prior analysis](https://github.com/seankd3/astro-discoveries/blob/da002a64f4a1500fb0938cb5a4ded500db21e4db/manuscripts/rnaas_paper2_xray_swings.tex) and the [published investigation](../../public/v1/questions/xray-audit.md) for review status. A survey-wide false-match estimate cannot decide which nearby emitter supplied these particular photons.

[Check how far either position could move before its nearest entry changes](../review-checks.md#two-reported-positions-two-different-nearest-entries). This follow-up uses all 14 entries in the same field.

## Check the positions

We queried the [HEASARC XMMSLEWCLN v3.1 table](https://heasarc.gsfc.nasa.gov/W3Browse/all/xmmslewcln.html) and [Chandra Source Catalog 2.1](https://cxc.cfa.harvard.edu/csc2.1/) master sources over RA 182.61–182.67° and Dec 39.39–39.43°. This box encloses every screening circle below. It returned 2 XMM rows and 14 Chandra rows. The XMM designation `XMMSL3 J121032.3+392421` occurs twice. Identify a detection by its name **and observation ID**. Never infer a position from its name.

| XMM observation / source number | Catalog RA, Dec (degrees) | Statistical position error | Hard band RA, Dec (degrees) | Hard band statistical error | Effective hard exposure |
|---|---|---:|---|---:|---:|
| 9328500003 / 9 | 182.637692, 39.407006 | 3.19″ | 182.638569, 39.407445 | 3.37″ | 3.59 s |
| 9338200003 / 14 | 182.634668, 39.405880 | 2.06″ | 182.635197, 39.406701 | 2.47″ | 1.95 s |

Compute great-circle distances from each catalog position and repeat with the position for the hard band used in the numerator. Keep the proposed counterpart and all entries within 11.3″. Flag a non-unique association if several entries fall inside or the nearest entry changes. This is a screen for ambiguity. The 11.3″ scale comes from an earlier XMMSL2 sample matched to ROSAT and WISE in the [survey documentation](https://heasarc.gsfc.nasa.gov/W3Browse/all/xmmslewcln.html). It gives no calibrated probability for this crowded field. XMM's statistical error omits systematic pointing errors. Chandra reports [95% ellipse radii](https://cxc.cfa.harvard.edu/csc/columns/positions.html). Combining these numbers as equal Gaussian errors would be misleading.

**Observation 9328500003** reproduces the reported ratio. Here are all Chandra entries inside either screening circle.

| Chandra 2.1 name | From XMM catalog position | From XMM hard position | Chandra 95% major radius | Broad flux (erg cm⁻² s⁻¹) |
|---|---:|---:|---:|---:|
| 2CXO J121032.6+392420X | 6.518″ | 9.403″ | 1.043″ | unavailable |
| 2CXO J121032.5+392420 | 6.963″ | 9.863″ | 0.294″ | 1.876 × 10⁻¹¹ |
| **2CXO J121033.5+392433** (proposed) | **9.672″** | **7.056″** | 0.314″ | 3.330 × 10⁻¹⁵ |

Both alternatives carry an extent flag. The [X suffix denotes a region of extended emission](https://cxc.cfa.harvard.edu/csc2.1/proc/). Three entries need not represent three independent objects. A bright neighbor makes blending plausible. These catalog measurements cannot identify the dominant contributor at the time of the slew.

**Observation 9338200003** places the proposed counterpart 18.407″ from the catalog position and 15.425″ from the hard position. Five other entries fall inside each circle. The brighter neighbor is 2.876″ and 3.418″ away respectively. This observation is a separate detection. It cannot establish the identity of the first.

## Check the arithmetic

The first detection's XMM `flux_b7` is 2.86211 × 10⁻¹¹ with reported error 8.60369 × 10⁻¹². The proposed Chandra counterpart's `flux_aper_b` is 3.3303221 × 10⁻¹⁵ with catalog limits 2.63989–4.02075 × 10⁻¹⁵. All are in erg cm⁻² s⁻¹.

Dividing the two central values gives **8,594.094**, which rounds to the reported 8,594.1. That numerical agreement is consistent with using XMM's 2–12 keV hard band and [Chandra's 0.5–7 keV broad band](https://cxc.cfa.harvard.edu/csc/columns/ebands.html). The arithmetic alone cannot establish the upstream code path. Chandra's master flux summarizes observations. Establishing variability would require resolving the scene, checking individual exposure times and instrument responses, and comparing compatible bands with uncertainties. No event images or spectra were fitted here.

## Reproduce or challenge

Run from the repository root with standard Python 3.10 or later. Choose a fresh local directory for the first command. The second works offline.

```sh
python3 -IS audits/cmp0116/check.py --fetch state/cmp0116
python3 -IS audits/cmp0116/check.py state/cmp0116
```

The [checker](check.py) requests only the pinned AstroOS CSV and two bounded archive queries. It checks column names, units and query completion, sorts the rows and compares the normalized measurements and computed results to [result.json](result.json). A mismatch exits with an error. Inspect the saved responses for catalog revisions before drawing conclusions. The ratios in the JSON are arithmetic diagnostics only. Archive queries and the screening rule were chosen during exploration. A rerun checks the calculation. Independent evidence requires a separate analysis.

To challenge this result, identify the observation and source, give the archive row or image region, and explain how the alternative accounts for nearby emission. [Submit evidence](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml) for `xray-audit`. No discovery or credit is claimed.

## Sources and reuse

- [AstroOS attribution and CC BY 4.0 terms](../../DATA.md#astroos-provenance). This check adds positional comparisons and tests the candidate ratio.
- XMM-Newton is an ESA mission supported by member states and NASA. We used XMM-Newton slew survey data from the Survey Science Centre consortium, the XMM-Newton SOC and the EPIC consortium via NASA/GSFC's HEASARC. See [Saxton et al. 2008](https://ui.adsabs.harvard.edu/abs/2008A%26A...480..611S/abstract) and [HEASARC data terms](https://heasarc.gsfc.nasa.gov/docs/heasarc/data_policy.html).
- The Chandra X-ray Center provides the [Chandra Source Catalog, Release 2 series](https://doi.org/10.25574/csc2). See [Evans et al. 2024](https://doi.org/10.3847/1538-4365/ad6319). Archive data retain their own terms. The MIT license covers original code.
