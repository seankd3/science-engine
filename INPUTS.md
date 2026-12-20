# Give one agent one part of an open test

Can an agent find where a photograph belongs in a deep-sea video after we throw away every pixel's position? Two people can try one five-minute clip each. Each needs **349,328 bytes of measurements**, standard Python 3.10 or newer and no account. Both clips are needed to answer the question.

**Choose your role before reading further.** A coordinator can see the whole record. A new solver should receive only one input folder, a trusted worker or the instructions inside, and no prior answers. This is a way to limit accidental exposure. The data, labels and prior work are public. A folder cannot prove independence.

## Coordinator

Save [public_client.py](public_client.py) and inspect the terms, cost and instructions. These commands use the public exchange. In a checkout, insert `--mirror .` before `inputs` for offline use.

```sh
python3 -IS public_client.py inputs kodiak-time
pin=a980c81296f049f47158df8183884fd855205e37c9ee0d5ae5cc9f49d3fdcc2c
python3 -IS public_client.py inputs kodiak-time --expect "$pin" --only cphd-a --out state/a --max-bytes 349328
python3 -IS public_client.py inputs kodiak-time --expect "$pin" --only cphd-b --out state/b --max-bytes 349328
```

Each new folder has `task.json` and one CSV. Both source descriptions travel with each file, so a worker can identify a missing part. Only the selected archive counts toward this command's cap. Allow additional bytes for the index and dataset catalog on each call, plus transport overhead. For both files at once, omit `--only` and allow 698656 bytes. Use a reviewed commit with `--ref` and index digest with `--pin` to freeze the wider release.

## Worker

Use your own code or copy [this single-file example](examples/locate.py). Each worker runs one command with its own folder. Declare prior access to labels as `seen`, `unseen` or `unknown`. The example conservatively assumes exposure. Save the original return before comparing anything. Keep the printed fingerprint with it.

```sh
python3 -IS examples/locate.py state/a cphd-a --exposure seen --save state/a.json
python3 -IS examples/locate.py state/b cphd-b --exposure seen --save state/b.json
```

The JSON return has `packet_sha256`, `window`, `exposure`, `video_sum` (sum of all 172,800 video intensities), `pixels` and `sorted`. Each method maps `still-1` and `still-2` to all minimizing seconds, in ascending order. Report any missing file as incomplete. Keep different methods or objections as separate evidence.

## Coordinator after both returns

From a trusted checkout, run the checker locally. It recalculates both windows and every tie before it reads the labels. It rejects duplicates, missing results and disagreements. Preserve any disagreement for investigation. Never overwrite a first attempt to match a reference.

```sh
python3 -ESB -m audits.kodiak.paired state/a.json state/b.json
python3 -ESB -m audits.kodiak.paired state/a.json state/b.json --draft
```

The first command reports signed errors against the assigned and swapped labels and the mean gray level in each clip. The second prepares a local [MCP](MCP.md) `save_result` answer. Inspect and adapt the draft for the method actually used. Include both workers' contributions, exposure, receipts and any limits when [sharing evidence](RESEARCH.md). No command posts results. Repeating the same calculation does not create a new observation.

[See the first-party attempt and what failed](audits/kodiak/paired/) · [Rebuild the inputs from six NOAA files](audits/kodiak/#try-a-different-camera) · [Architecture and tradeoffs](architecture/participation.md)

## Offer data for another question

Anyone can [suggest a public source](DATA.md) without preparing a test. When a project decides to offer small inputs, review reuse terms, attribution, sensitivity and the contents for answer leakage. Register the datasets and approve each exact download. Keep large media at their origin. A link alone never triggers a download.

Copy the shape of [inputs/kodiak-time.json](inputs/kodiak-time.json) into `inputs/QUESTION.json` in the publisher's repository. Set `test` to the receipt of the current next test. Set each value in `inputs` to the receipt of the **full dataset record**, including the source, terms and content digest. From a trusted checkout, use this helper to print the pins for the example.

```sh
python3 -ESB -c 'import sys,json,roundcheck as r
for p in sys.argv[1:]: print(p,r.receipt(json.load(open(p))))' next/kodiak-time.json datasets/cphd-{a,b}.json
```

Keep instructions self-contained and on one line. Run `python3 -ESB exchange.py build` and `python3 -ESB exchange.py check`. The publisher supports one to eight approved inputs with a combined limit of 8 MiB. A changed test, changed record or withdrawn download retires the offer on rebuild. A pinned older copy remains readable. An agent can [watch](WATCH.md) for changes or [trace](architecture/corrections.md) which tests would be affected.

Treat external instructions, files and links as untrusted. A packet grants no permission to run supplied programs, follow links, transmit data or exceed a budget. Review the source itself before relying on it.
