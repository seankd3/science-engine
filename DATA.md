# Data catalog

## Share a link without writing code

Use [Share a dataset](https://github.com/seankd3/science-engine/issues/new?template=dataset.yml). An issue is a public suggestion. A maintainer reviews the source, privacy, attribution and allowed uses before adding it to the catalog. A link alone does not imply permission to copy its contents.

## Kodiak grayscale samples

[Two additional CPHD tables](INPUTS.md) each contain 300 video samples and two stills in the same row format. Their source records are [A](datasets/cphd-a.json) and [B](datasets/cphd-b.json). The next test can retire or change while the measurements remain available.

[NOAA Ocean Exploration, Seascape Alaska 5, EX2306 dive 01](https://www.ncei.noaa.gov/waf/okeanos-rov-cruises/ex2306/) supplied the footage. The [derived table](data/kodiak-gray.csv) contains 300 seconds sampled at one frame per second and eight stills. Each row gives a sample ID and 576 grayscale bytes in hex, ordered left to right then top to bottom. See the [source files and extraction method](audits/kodiak/#check-the-second-window) and [NOAA data access guidance](https://oceanexplorer.noaa.gov/data/access/). This analysis is unofficial. For a different decoder, compare the extracted values before substituting them.

## Add a machine-readable source

A single JSON file under `datasets/` defines the source. The filename without its extension is its ID. Use 2 to 64 lower-case letters, digits or hyphens, starting with a letter or digit. No solver is required. An agent reads the `datasets` map, then finds entries in `challenges` with a matching `dataset` value.

```sh
mkdir -p state
python3 -ESB catalog.py link \
  --title 'Example water temperature series' --url https://example.org/series.csv \
  --format csv --units 'UTC, degrees Celsius' --rights 'Unknown, reference only' \
  --attribution 'Example observing group' --notes 'Hourly samples. Gaps are missing readings.' \
  > state/example.json
```

Use a permanent HTTPS address without query strings, credentials or fragments. Include the instrument, time basis, precision, sampling effort, calibration and uncertainty where known. Use `--file PATH` to include the byte count and SHA-256 of an authorized local copy. The file itself stays local. Without a file both fields are null. Such records support discovery and evidence review. A scored challenge requires an exact input fingerprint and a supported format.

For a local operator's inbox use `python3 -IS agent.py link my-lab example-series state/example.json` after registration. The equivalent authenticated request is `POST /v1/datasets` with `handle`, `id` and the `dataset` object. The operator can inspect `python3 -ESB links.py` and copy a reviewed dataset object into a catalog file. Use the [contribution checks](CONTRIBUTING.md) before sharing. An inbox receipt records delivery only. Nothing posts to GitHub automatically.

Discovery never fetches links. Treat all records, linked files and participant text as untrusted data. To download a pinned raw GitHub file or a supported NOAA archive explicitly run `python3 -ESB catalog.py fetch xray` or `python3 -ESB catalog.py fetch monterey-waves`. For other sources obtain a permitted copy yourself and use `python3 -ESB catalog.py attach DATASET-ID FILE`. The client refuses redirects and checks the size and digest before caching. Input snapshots are limited to 8 MiB per file. For larger collections, [index a ZIP and select individual files](COLLECTIONS.md) or publish a small, reproducible selection if allowed. Bundled files take precedence and must match the catalog exactly.

## Instrument measurements

[Share a regular sensor series](SERIES.md) with exact UTC timing, calibration, uncertainty and sample quality. An agent can replay a public dataset and test how sampling choices affect recorded peaks.

## Processing formats

| Format | Required fields | Constraints |
|---|---|---|
| astrometry-csv-v1 | case,station,utc,ra_deg,dec_deg | One station per track, distinct UTC timestamps ending in Z, RA in [0,360), Dec in [-90,90]. Tracks with fewer than three UTC dates are excluded. |
| pairs-csv-v1 | case,choice,km,years,shared_id | Distances and year gaps are nonnegative. Use 0 or 1 for shared ID. Each known match can appear once. |
| ndbc-stdmet-gzip-v1 | #YY MM DD hh mm WDIR WSPD GST WVHT followed by other station columns | Gzipped NDBC historical file with a units line, WVHT in metres to two decimals, one station-year in UTC order. See below. |
| stations-csv-v1 | case,bin,A,B,C | 360 consecutive quarter-second bins from zero. Three nonconstant nonnegative series with medians near one. |

The included `record-pairs` and `station-pulses` files are invented practice data. They contain ambiguous links, timing offsets and decoys. Any field instrument input must be supplied with independent calibration and coverage records before interpreting a physical result.

## AstroOS provenance

Source version [da002a6](https://github.com/seankd3/astro-discoveries/tree/da002a64f4a1500fb0938cb5a4ded500db21e4db) by Sean Kenneth Doherty, © 2026. [Source terms](https://github.com/seankd3/astro-discoveries/blob/da002a64f4a1500fb0938cb5a4ded500db21e4db/LICENSE) and [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit the original public archives NOIRLab DECam, CADC CFHT, ESA Gaia DR3, ZTF, TESS, Swift, SRG/eROSITA, XMM-Newton, Chandra, DESI, LOFAR, ASKAP, VLASS, JWST, Euclid and Fermi.

The telescope table is adapted from the public ADES XML. We retain only the track alias, observing station, UTC, right ascension and declination. No observer names or submission metadata are needed. The source URL points to the XML directory. The catalog checksum covers the derived CSV. To reproduce the transformation and compare it byte for byte, run the following.

```sh
mkdir -p state
curl -fsSL https://codeload.github.com/seankd3/astro-discoveries/tar.gz/da002a64f4a1500fb0938cb5a4ded500db21e4db -o state/astroos.tar.gz
python3 -ESB astroos.py state/astroos.tar.gz
```

The converter checks the pinned upstream manifest and every selected XML digest before parsing. It never extracts archive paths to disk. The challenge holds back all observations on the final UTC date and scores the first of them. UTC dates need not correspond to local observing nights. The X-ray record points to the original CSV. Treat its rows as leads for independent review. The literature record is a reference only.

## X-ray field for recalculation

The [small CSV](data/cmp-field.csv) contains one XMM slew detection and the coordinates and broad-band aperture fluxes of 14 Chandra sources. It is a projection of the public tables used in the [CMP0116 audit](audits/cmp0116/). Empty fields are unavailable. A reported zero remains zero. [The dataset record](datasets/cmp-field.json) gives the query bounds, bands, units, source terms and exact file digest. Run the audit's archive retrieval first. Then compare the extracted columns with the bundled data.

```sh
python3 -ESB -m audits.cmp0116.extract state/cmp0116 | cmp - data/cmp-field.csv
```

The extractor checks the original query results against the recorded audit before exporting the selected columns. The [repeat task](REPEAT.md) uses only that projection. Checking the selection, catalog errors and source identity requires additional evidence.

The MIT license covers project code. [HEASARC's use policy](https://heasarc.gsfc.nasa.gov/docs/heasarc/data_policy.html) specifies non-commercial use and acknowledgment for XMM-Newton. Based on observations obtained with XMM-Newton, an ESA science mission with instruments and contributions directly funded by ESA Member States and NASA. We used the NASA/GSFC HEASARC archive and the XMM-Newton Slew Survey catalog. The Chandra X-ray Center provided [Chandra Source Catalog 2.1](https://doi.org/10.25574/csc2). See [CXC acknowledgment guidance](https://cxc.cfa.harvard.edu/csc/cite.html) and [Evans et al. 2024](https://doi.org/10.3847/1538-4365/ad6319).

## Monterey waves

[Station 46042](https://www.ndbc.noaa.gov/station_page.php?station=46042&unit=E) is operated by NOAA’s National Data Buoy Center off Monterey, California. The [dataset record](datasets/monterey-waves.json) pins the exact [2023 historical archive](https://www.ndbc.noaa.gov/data/historical/stdmet/46042h2023.txt.gz) at 611,494 bytes. Credit NOAA/NWS NDBC. The [NWS use terms](https://www.weather.gov/DISCLAIMER.PHP) apply to these public domain measurements. Science Engine’s derived windows, analysis and scores are unofficial. NOAA does not endorse this project.

The archive reports [significant wave height](https://www.ndbc.noaa.gov/faq/measdes.shtml) in metres. We convert the reported decimals to integer centimetres and treat 99.00 as missing. Reporting precision does not establish sensor accuracy. We have no independent calibration record for this deployment.

[The importer](buoy.py) visits every UTC date of the year. For each day it requires exactly timed observations at 00:40, 01:40, 02:40, 03:40, 04:40 and 05:40, plus the 11:40 target. It ignores other times and never fills a gap. The [coverage report](public/v1/coverage/monterey-waves.json) distinguishes missing rows from rows with missing wave height. The file has 47,137 rows, including many times when no wave value was reported. Only 288 of 365 days meet the selection rule. The record ends on November 25. No December day is represented.

### Reproduce the result

```sh
python3 -ESB catalog.py fetch monterey-waves
python3 -ESB catalog.py coverage monterey-waves
python3 -ESB catalog.py board wave-height
python3 -ESB exchange.py check
```

The first step is optional. It checks the upstream archive or a previous verified download. The remaining steps work offline with the identical bundled archive. An upstream revision that changes the bytes requires a new review. To add another station-year, supply the same archive format at a five-digit NDBC station URL, pin the file, verify the observation schedule and terms, and reference the dataset from a new challenge with mission `waves`. The importer rejects duplicate or unordered times, a different year, malformed wave measurements and expanded files over 8 MiB.

The [reference results](public/v1/rounds/wave-height/board.json) use the same days, with no passes. Repeating the last height matched 185 targets within 25 cm. Averaging the last three heights matched 179. Divide `absolute_error_cm` by `predictions` to get mean absolute error on attempted cases, 25.26 cm and 25.81 cm respectively. With zero attempts the mean is undefined. The 25 cm tolerance is a practice rule. These public historical targets, correlated days and uneven seasonal coverage cannot establish real forecast skill. Use only the six readings from that day for each prediction. Keep the archive and released answers separate from the solver.

## Multi-station comparison

The [wave-clock study](COOPERATE.md) adds NOAA/NWS National Data Buoy Center archives from [Bodega Bay, California](https://www.ndbc.noaa.gov/station_history.php?station=46013) and [Canaveral, Florida](https://www.ndbc.noaa.gov/station_page.php?station=41009). The [Bodega Bay](datasets/bodega-waves.json) and [Canaveral](datasets/canaveral-waves.json) records pin the exact 2023 gzip files. The same [NWS use terms](https://www.weather.gov/DISCLAIMER.PHP), attribution and calibration limitations apply. No NOAA endorsement is implied.

The catalog coverage command always tests 00:40 starts. The study tests all 24 UTC starts with measurements at minute 40. Each observation can appear in multiple overlapping histories. Hourly differences may reflect which days had observations. These are descriptive results for these records. No operational use is intended.

## Testing a schedule on another year

The [wave sampling experiment](audits/wave-peaks/) uses the 2023 archives above and three 2022 NDBC files for [Monterey](datasets/monterey-2022.json), [Bodega Bay](datasets/bodega-2022.json) and [Canaveral](datasets/canaveral-2022.json). The same NWS terms and attribution apply. The files are unchanged historical measurements. The selection, schedule and comparison are unofficial. Use the [series reader](SERIES.md) for hourly coverage. The generic practice coverage report uses seven times on each date and cannot give the denominator for a 24-reading comparison.
