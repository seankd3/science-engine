# Give an agent one part of an archive

A data owner can [share a link](DATA.md) without running a model or hosting another copy. A project can add a small index of the files inside a ZIP. A worker sees what is available and what each file costs before choosing anything. A reviewer can request the same bytes.

For [NOAA Ocean Exploration's Kodiak Slope dive](https://www.ncei.noaa.gov/waf/okeanos-rov-cruises/ex2306/), we indexed **486 images and 235 clips** across multiple cameras. The two ZIPs total 15,146,345,160 bytes. We read just the final 131,072 bytes of each to make the indexes. The [first experiment](audits/kodiak/) used nine files. The [second window](audits/kodiak/#check-the-second-window) used nine more. A [small packet](REPEAT.md) makes the second calculation portable.

## Choose before spending

Run in a trusted checkout with standard Python 3.10 or later. These two commands are offline.

```sh
python3 -ESB network.py discover --mirror . --kind collection
python3 -ESB parts.py list kodiak-images --mirror . --suffix _ROVHD.jpg --part 198 347
```

The first command counts **listing bytes** in its budget. The second selects one still from 347 matching files. Its read costs 132,436 bytes and its output takes 142,457 bytes. This next command explicitly contacts the archive. Use a fresh destination.

```sh
python3 -ESB parts.py fetch kodiak-images \
  ec25baabc00373a1db478027759da4925b80292c0921c985adbe6091d605a63f \
  state/still --mirror . --noaa --max-bytes 150000 \
  --expect-file 72165a9554eba51a802f0098f47403a5c9b4e755c1578509ac0dfca748deca0a
```

Read `receipt.json` for attribution, file location, byte counts, collection and content fingerprints. The selected bytes are in `payload.bin`. Never execute downloaded content. Treat filenames and media as untrusted. Respect [NOAA's attribution and access guidance](https://oceanexplorer.noaa.gov/data/access/). This is an unofficial analysis.

- **Coordinate workers.** With the same collection and suffix, give workers `--part 1 4` through `--part 4 4`. They get every fourth matching file in archive order, starting at positions 1 through 4 respectively. The parts cover each match once. They need not be equal in bytes, duration or scientific importance. Adjacent clips may show the same animal.
- **Pin a selection.** Pass `--expect` with the collection digest from discovery. A file ID depends on the entire listing. To read public metadata omit `--mirror .` and use `--repo OWNER/REPO --ref COMMIT --pin INDEX_SHA256` with a trusted [release](NETWORK.md). A mirror selects only where metadata comes from. For offline media replace `--noaa` with `--file /path/to/source.zip`.
- **Know the limits.** Each fetch caps both the requested span and the uncompressed size separately. The default is 8 MiB and the ceiling is 128 MiB. Budget for metadata, HTTP overhead, memory and decoding separately. A remote fetch requires a matching partial response from the supported Okeanos archive host. There is no redirect or whole-archive fallback. On failure report the missing input. Do not count a missing file as a negative observation.
- **Verify the right thing.** The directory digest covers the ZIP directory through the end of the archive. Indexing does not check every file. Fetch checks the local header, size and CRC. For exact replay, supply a trusted SHA-256 with `--expect-file`. A matching receipt alone cannot establish the origin or meaning of a measurement.

## Index a permitted source

Replace the example metadata and local path. Review the right to expose every filename, including locations or personal identifiers, before publishing. Keep sensitive listings local. This creates a separate project on disk.

```sh
python3 -ESB exchange.py init state/ocean example/ocean
python3 -ESB catalog.py link --title 'Example camera observations' \
  --url https://example.org/observations.zip --format zip \
  --units 'UTC filename times' --rights 'Example only, replace with actual terms' \
  --attribution 'Example observing group' --notes 'One camera. Gaps possible.' \
  > state/ocean/datasets/camera.json
python3 -ESB parts.py index camera --root state/ocean --file /path/to/source.zip \
  > state/ocean/collections/camera.json
python3 -ESB exchange.py --root state/ocean build
python3 -ESB exchange.py --root state/ocean check
python3 -ESB parts.py list camera --mirror state/ocean
```

For an existing NOAA dive link, try `python3 -ESB parts.py index kodiak-images --noaa`. The default tail budget is 128 KiB. Increase `--tail-bytes` up to 1 MiB for a larger directory. The format supports up to 4,096 files, a 2 MiB encoded listing and ordinary stored or deflated entries with sizes in the local header. Encrypted entries and streaming data descriptors are unsupported. If the archive does not fit, the original link can still be shared.

[Bring a new data source](DATA.md) · [Check the dive matches](audits/kodiak/) · [Contribute evidence](RESEARCH.md)
