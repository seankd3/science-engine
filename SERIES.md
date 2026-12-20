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

This example uses invented measurements. Replace them, the public source and the attribution before offering a real series. Review the complete CSV including flagged values, timestamps, identifiers and any location information. Only publish data you have authority to share. Keep private measurements outside public repositories. A [link alone](DATA.md) is enough for discovery when redistribution is inappropriate.

From the trusted checkout create a fresh local project. Nothing is sent to GitHub.

```sh
mkdir -p state
python3 -ESB exchange.py init state/sensor example/temperature
mkdir -p state/sensor/series
cat > state/sensor/data/air.csv <<'CSV'
utc,value,status
2023-01-01T00:00:00Z,-0.02,ok
2023-01-01T01:00:00Z,,missing
2023-01-01T03:00:00Z,123,flagged
2023-01-01T04:00:00Z,0,ok
2023-01-01T05:00:00Z,2.2,ok
CSV
python3 -ESB catalog.py link --title 'Air temperature' --format csv \
  --url https://example.org/air.csv --units 'Degrees Celsius' \
  --rights 'Illustrative only' --attribution 'Example project' \
  --notes 'One hourly reading requested, UTC' --file state/sensor/data/air.csv \
  > state/sensor/datasets/air.json
python3 -ESB series.py prepare air --root state/sensor \
  --instrument 'Thermometer 1' --quantity air-temperature --unit degC --places 2 \
  --start 2023-01-01T00:00:00Z --end 2023-01-01T06:00:00Z --step-seconds 3600 \
  --timing 'UTC, hourly' --calibration 'Unknown' --uncertainty 'Unknown' \
  > state/sensor/series/air.json
```

For this new example project, explicitly approve the example file. For an existing project preserve other approvals and add only the new dataset ID and reviewed file hash to `public_datasets.json`.

```sh
python3 -IS -c 'import json; print(json.dumps({"air":json.load(open("state/sensor/datasets/air.json"))["sha256"]}))' > state/sensor/public_datasets.json
python3 -ESB exchange.py --root state/sensor build
python3 -ESB exchange.py --root state/sensor check
python3 -ESB network.py discover --kind series --mirror state/sensor --mirror .
python3 -ESB series.py read air --mirror state/sensor --samples
```

The expected samples are `[-2,"missing","absent","flagged",0,220]`. Only three of the six slots are usable. The local project holds the source, the series definition and a generated exchange. Share only reviewed public project files. Do not include local state or arbitrary code in a contribution.

## Accepted files

Use ASCII CSV with exactly the three columns shown above, LF or CRLF, increasing UTC seconds, no duplicate or off-grid times, quotes or additional fields. Give one scalar per instrument series. Use a plain signed decimal with at most twelve integer digits and up to nine places after the decimal point. Use an empty value only for `missing`. Keep the input under 8 MiB and the grid to 1–100,000 slots. Use the real measurement precision, timing method, uncertainty and calibration references when known. Precision alone does not establish accuracy.

For an approved [NDBC historical station-year](DATA.md#monterey-waves) run `python3 -ESB series.py prepare monterey-waves` to produce the fixed wave definition. This selection uses minute 40 of each UTC hour. It measures coverage on that grid only. Other instruments and irregular times need their own documented selection before entering this format.
