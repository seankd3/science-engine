# Six-hour wave predictions

Did repeating the last reading give lower mean absolute error than averaging the last three at every additional station? **Yes.**

[Study plan](manifest.json) · [Checked results](summary.json) · [All contributions](report.json) · [Repeat or extend this study](../../../../COOPERATE.md)

Lower error is better. The last column counts start hours at which the last reading won, the mean won, the errors tied or there were no pairs, in that order.

| Station | Role | Paired windows | Last error (cm) | Mean error (cm) | Hours |
|---|---|---:|---:|---:|---|
| [bodega-waves](../../../../datasets/bodega-waves.json) | Additional | 7273 | 28.998 | 30.307 | 23 / 1 / 0 / 0 |
| [canaveral-waves](../../../../datasets/canaveral-waves.json) | Additional | 8467 | 17.181 | 18.172 | 24 / 0 / 0 / 0 |
| [monterey-waves](../../../../datasets/monterey-waves.json) | Reference | 6817 | 26.526 | 27.743 | 22 / 2 / 0 / 0 |

## Coverage

Each start counts once. Exclusions are applied from left to right. The final four columns show whether each method was within 25 cm of the recorded target.

| Dataset | Starts | Past year end | History gap | Target gap | Both | Last only | Mean only | Neither |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bodega-waves | 8760 | 11 | 1309 | 167 | 3642 | 578 | 468 | 2585 |
| canaveral-waves | 8760 | 11 | 232 | 50 | 6251 | 380 | 255 | 1581 |
| monterey-waves | 8760 | 11 | 1808 | 124 | 3869 | 465 | 350 | 2133 |

72 checked tasks. Workers reported 69,901 CPU microseconds for the comparison loops. This excludes loading, checking, coordination and transfer. The checker verifies the counts and errors. It cannot certify elapsed time or contributor identity.

These are overlapping historical windows. Uneven coverage and correlated weather limit the comparison. No operational forecast or significance claim follows. The measurements come from NOAA/NWS NDBC. This analysis is unofficial.
