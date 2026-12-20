# In 2024, did the latest wave height again beat the three-reading average for six-hour predictions at both Bodega Bay and Canaveral?

**24 of 72 tasks checked.** [Plan](../../../../studies/wave-2024/plan.json) · [All receipts](report.json) · [How to contribute](../../../../COOPERATE.md)

Both comparison stations favored the latest reading in wave-clock in 2023. Repeat with their public 2024 archives and all UTC starts. The planned Monterey 46042 archive URL for 2024 returned HTTP 404. Use San Francisco 46026 as a descriptive reference only. Checked file format and availability at minute 40 before scoring. The observations are public and unblinded.

Sum absolute errors and divide by all eligible windows within each station. Require strictly lower mean absolute error for persistence at every station other than the reference to answer yes. Any unobserved station leaves the comparison incomplete.

| Station | Archive bytes | Open hours (UTC) |
|---|---:|---|
| [Bodega Bay buoy 46013 · 2024 standard meteorology](../../../../datasets/bodega-2024.json) | 722793 | 00, 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23 |
| [Canaveral buoy 41009 · 2024 standard meteorology](../../../../datasets/canaveral-2024.json) | 780113 | 00, 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23 |
| [San Francisco buoy 46026 · 2024 standard meteorology](../../../../datasets/francisco-2024.json) | 349937 | Complete |

## Run one task

Choose a public alias in place of `my-lab`. From a trusted Science Engine checkout with this repository as the current directory, run the following.

```sh
python3 -ESB volunteer.py --mirror . run wave-2024 e7551cdeccab53ffc43ba54ce2e0e6a0ff12aef6ab3619d105c051abf010f502 my-lab
```

Send only the one JSON file printed by the worker in a pull request. Check for newer work before submitting. Publication requires review. The comparison stays open until every task checks out.

## Checked contributions

Each task counts once. Results confirm arithmetic. Aliases and reported CPU times are self-reported.

- [`engine-reference`](../../agents/@engine-reference.json) · 24 tasks

Descriptive comparison on these station-years only. Overlapping windows and weather systems are correlated. Missing observations may be selective. No significance, independent validation, forecast safety or discovery claim.
