# Bring an instrument

One person can publish a thermometer log. A second can find it by quantity and check the readings with an agent. A third can ask whether a cheaper sampling schedule would have missed the largest measurements. All three can use the same files.

[Try the wave experiment](audits/wave-peaks/) · [Share a source link](https://github.com/seankd3/science-engine/issues/new?template=dataset.yml) · [Publish from your own project](NETWORK.md)

## Read with an agent

Use a trusted checkout with standard Python 3.10 or later. These commands work offline.

```sh
python3 -ESB network.py discover --quantity significant-wave-height --mirror .
python3 -ESB series.py read monterey-waves --mirror . --max-bytes 650000 --peaks 24 6 --tolerance-ticks 25
```

Remove `--mirror .` on the second line for an anonymous public read. Select another release with `--repo OWNER/REPOSITORY --ref COMMIT --pin INDEX_SHA256`. Pass the series fingerprint from discovery with `--expect SHA256`. The byte cap applies to the archive alone. Reading the index and dataset descriptions costs extra. Only publisher-approved copies are used. No command here uploads data, opens a contributor URL or sends instructions to equipment.

Discovery returns reported coverage. The reader checks the description and input bytes and recomputes the coverage and normalized sample fingerprint before returning anything. A changed source description, calibration, grid or sample changes the series fingerprint. Two identical grids can share a sample fingerprint even if their units or provenance differ. Compare definitions and the underlying observation family before combining results. Replaying an export cannot prove its origin, accuracy or completeness.

Add `--samples` to get the time series itself. At zero-based position i the UTC timestamp is `start + i × step_seconds`. The end is exclusive. Numeric samples are integer ticks. One tick equals 10 raised to minus `places` in the declared unit. With metres and two decimal places, 125 means 1.25 m. Use exact integers when processing these files.

| Slot | Meaning |
|---|---|
| Integer including zero | Usable reading reported by the source |
| `missing` | A row exists but has no reading |
| `flagged` | The owner supplied a suspect measurement. Its value stays in the source only. |
| `absent` | No row at the requested time |
| `off_grid` in coverage | Count of archive rows outside this selection. They never fill gaps. |

`--peaks BLOCK STRIDE` compares the largest reading in each complete block with the largest retained at every possible start offset for the given stride. It excludes a block for every schedule if even one slot is unusable. `lower` counts strict underestimates, `beyond_tolerance` counts losses greater than the chosen nonnegative tolerance (default zero), and `loss_ticks` sums the losses. An incomplete trailing block is listed in `tail_slots`. With no usable blocks the offsets list is empty. No imputation or time rounding is performed.

## Bound the effect of gaps

For a fixed schedule on any regular series, ask how many blocks must be hits and how many could be. One hit means the scheduled maximum is within the tolerance of the full maximum. For example, compare six of the 24 hours on each day.

```sh
python3 -ESB series.py read monterey-2022 --mirror . --bound-peaks 24 --offsets 0 2 5 9 13 23 --tolerance-ticks 25
```

The grid must contain whole blocks, beginning with the series start. Choose a nonempty, sorted, distinct, proper subset of zero-based positions. Bounds allow unrestricted integer values for gaps. They describe possible outcomes under that assumption. Use a separate analysis if physical constraints or linked errors matter.

In each row, `sampled` and `other` are maxima of known ticks inside and outside the schedule. A null maximum means that group has no usable reading. Gap lists give positions within that block. A complete outside group can force a hit. A complete scheduled group can force a miss. For an unresolved block with one gap, `hit_if` gives the inclusive threshold that a recovered value must meet for a hit. Reuse `--samples` to distinguish flagged, absent and missing values. See the [Monterey example](audits/wave-peaks/#which-missing-observations-matter).

## Try a local instrument log

Use the invented [thermometer CSV](examples/thermometer.csv) and [description](examples/thermometer.json). Start with a private check. It reads the files locally and prints a report. It makes no project and contacts no service.

```sh
python3 -ESB sensor.py examples/thermometer.json examples/thermometer.csv
```

Of 20 expected readings, 17 are usable. One row is missing its value, one reading is flagged and one timestamp has no row. The two complete days serve as controls for three incomplete days. The mean peak difference is zero. The unknown calibration remains unknown.

**Review the full CSV before copying.** Creating a project includes all the original values, even flagged measurements, timestamps and identifiers, in files ready for public distribution. Use a private, unsynced directory. Replace the example metadata and use your own receipt for your own data. If others may only access the original archive, [share a link and terms](DATA.md) instead.

For the unchanged example, the following command requires the receipt printed above. Changes to the input bytes, description or analysis require a new inspection. The project directory must be new.

```sh
mkdir -p state
python3 -ESB sensor.py examples/thermometer.json examples/thermometer.csv \
  --create state/sensor --expect f673eeafceafe58436db6df66aef998f94b77520b01a2116acb4ed585619631e
python3 -ESB network.py discover --kind series --mirror state/sensor --mirror .
python3 -ESB series.py read air --mirror state/sensor --samples --gaps
```

To let an [MCP agent](MCP.md) work locally, set `--mirror example/temperature=/absolute/path/to/state/sensor` on the server. Use `find_work(kind="series", quantity="air-temperature")`, then describe and start that choice. Only connect an agent permitted to see this data. A separate agent or model provider can have its own network privileges.

For an existing project, retain its other approvals. Use `catalog.py link` for dataset metadata and `series.py prepare NAME --root PROJECT` with the measurement options in `--help` for the series definition. Add only the approved source digest under its dataset ID to `public_datasets.json`. [Build and check](NETWORK.md) before publishing.

## Check the effect of incomplete days

`--gaps` reports the longest run of unusable readings across the entire grid. The first start time breaks ties. It also compares daily peaks when the step divides a UTC day and provides at least two slots per day. It skips partial days at the boundaries and reports those slot counts.

For a day missing exactly one reading, ignore the same clock position on each complete day in the same year and month. Subtract the mean of these control maxima from the observed peak. Each matched date gets equal weight. Complete dates can contribute repeatedly. Dates with no control, or with several unusable readings, are counted separately.

The [Monterey example](audits/wave-peaks/#did-one-gap-dates-have-larger-observed-peaks) illustrates the monthly sensitivity check. For each date, divide `control_sum` by the month's `complete` count to reconstruct the comparison peak in ticks. `slot` counts from zero. Means and omission limits use exact fraction strings in ticks. Null means the comparison is unavailable. Check whether daily maxima and calendar months make sense for your instrument before interpreting this diagnostic.

## Accepted files

Use ASCII CSV with exactly the header `utc,value,status` and status `ok`, `missing` or `flagged`, LF or CRLF, increasing UTC seconds, no duplicate or off-grid times, quotes or additional fields. Give one scalar per instrument series. Use a plain signed decimal with at most twelve integer digits and up to nine places after the decimal point. Use an empty value only for `missing`. Keep the input under 8 MiB and the grid to 1–100,000 slots. Use the real measurement precision, timing method, uncertainty and calibration references when known. Precision alone does not establish accuracy.

For an approved [NDBC historical station-year](DATA.md#monterey-waves) run `python3 -ESB series.py prepare monterey-waves` to produce the fixed wave definition. This selection uses minute 40 of each UTC hour. It measures coverage on that grid only. Other instruments and irregular times need their own documented selection before entering this format.
