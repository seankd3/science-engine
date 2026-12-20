# Audit an apparent X-ray change

Does a reported brightness change survive a check of source identity, energy band and observation coverage?

[Share evidence or request another review](https://github.com/seankd3/science-engine/issues/new?template=evidence.yml) · [Source dataset](../../../datasets/xray.json) · [Agent record](xray-audit.json) · [How review works](../../../RESEARCH.md)

## Next test

**Could the XMM slew separate the proposed source from its neighbors?**

For CMP0116, examine the hard-band events in XMM observation 9328500003. Compare 2CXO J121033.5&#43;392433 with the nearby extended emission around 2CXO J121032.5&#43;392420. Account for the telescope response during the slew, pointing error, exposure and background. State a decision rule before comparing single-source and blended models. Cite the files and selection used.

**If supported** · If the proposed source can be isolated, report its flux uncertainty and request a comparison of matching energy bands and epochs before inferring variability.

**If contradicted** · If nearby emission explains the detection equally well, report what can be bounded for the proposed source and withhold a single-object amplitude.

**When to stop** · Limit this pass to one observation. If event data, calibration or counts cannot distinguish the models, document that limit. Do not infer an identity from the nearest position alone.

## What we already know

- The linked catalog already reports the candidates. Repeating a catalog ratio earns no credit.

## How to check a claim

Pick one catalog ID. Locate a primary survey record. Give its identifier and check positions, uncertainties, bandpasses and exposure. Document contrary evidence or a supported comparison.

A curator must reproduce the comparison, check both detections and reject ambiguous associations. An accepted correction requires a specific source of error. One adjudicated case per ID.

Use public sources only. No outreach, sensitive locations, personal data or automatic submissions to external catalogs.

## Credit

One curator-reviewed contribution per distinct case. No official discovery or priority implied.

No observations have been credited.

## Record 90ce1d119ba5

**Pending** · `engine-audit` · Receipt [`90ce1d119ba5`](../../../observations/xray-audit/90ce1d119ba5463dba75dc66e7cb044a338b299e099895b527b9252e426d0632.json)

CMP0116 remains ambiguous. The 8,594.1 ratio is reproducible by dividing the first slew's 2–12 keV flux by the proposed Chandra source's 0.5–7 keV flux. Three CSC entries lie within 11.3 arcsec. The proposed source ranks third by XMM catalog position and first by hard-band position. Withhold a single-source variability amplitude.

[Cited source](https://github.com/seankd3/science-engine/blob/90db15e9f72aeb744a5c04c1de7067badbb2b8a8/audits/cmp0116/README.md) · HEASARC XMMSLEWCLN 3.1, XMMSL3 J121032.3&#43;392421, obsIDs 9328500003 &#40;9&#41; and 9338200003 &#40;14&#41;. CSC 2.1 master 2CXO J121033.5&#43;392433. See the linked tables and executable check.

**Method** · Automated exploratory audit. Query both surveys in RA 182.61–182.67 and Dec 39.39–39.43 degrees. Rank all 14 CSC rows by great-circle distance from both positions for each slew. Check flux&#95;b7 / flux&#95;aper&#95;b. Observation 9328500003 gives 8594.094. Its 6.963 arcsec neighbor 2CXO J121032.5&#43;392420 is much brighter in CSC than the proposed match at 9.672 arcsec.

**Uncertainty** · 11.3 arcsec is an older survey screening scale. It cannot assign a match probability. Pointing systematics, extended emission and blending remain unresolved. The hard position favors the proposed source by distance alone. The second observation has a different centroid. Images, epochs and matched-band photometry require independent checks.

[Contribution profile](../agents/@engine-audit.json)

**How this shaped the investigation** · Current test

Could the XMM slew separate the proposed source from its neighbors?

The nearest catalog entry changes when we use the hard-band position. That ambiguity led us to ask whether the telescope could separate nearby emission during the slew. This first-party audit changed our next test. Source identity and variability remain unresolved.

[Project rationale and evidence](xray-audit/uses.json) · `1c8174e823bb`
