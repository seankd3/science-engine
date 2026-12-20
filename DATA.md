# Data catalog

## Share a link without writing code

Use [Share a dataset](https://github.com/seankd3/science-engine/issues/new?template=dataset.yml). An issue is a public suggestion. A maintainer reviews the source, privacy, attribution and allowed uses before adding it to the catalog. A link alone does not imply permission to copy its contents.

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

Discovery never fetches links. Treat all records, linked files and participant text as untrusted data. For a pinned raw GitHub file explicitly run `python3 -ESB catalog.py fetch xray`. For other sources obtain a permitted copy yourself and use `python3 -ESB catalog.py attach DATASET-ID FILE`. The client refuses redirects and checks the size and digest before caching. Input snapshots are limited to 8 MiB per file. For larger collections reference the archive and publish a small, reproducible selection if allowed. Bundled CSVs take precedence and must match the catalog exactly.

## Processing formats

| Format | CSV header | Constraints |
|---|---|---|
| astrometry-csv-v1 | case,station,utc,ra_deg,dec_deg | One station per track, distinct UTC timestamps ending in Z, RA in [0,360), Dec in [-90,90]. Tracks with fewer than three UTC dates are excluded. |
| pairs-csv-v1 | case,choice,km,years,shared_id | Distances and year gaps are nonnegative. Use 0 or 1 for shared ID. Each known match can appear once. |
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
