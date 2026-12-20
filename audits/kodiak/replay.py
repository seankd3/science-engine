"""Audit the saved transfer test using only the released measurements and indexes."""

import json

from audits.kodiak import align, trial
from audits.kodiak.check import BASE, ROOT
from examples.recalculate import kodiak
from verify import load, require, sha


def replay():
    raw = (ROOT / "data/kodiak-gray.csv").read_bytes()
    predictions = kodiak(raw)
    answer = load((BASE / "answer.json").read_bytes())
    detail = load((BASE / "distances.json").read_bytes())
    require(sha(raw) == detail["table_sha256"], "changed pixel table")
    keys = sorted(answer["seconds"])
    require(set(keys) == set(detail["results"]), "changed still list")
    samples = [
        bytes.fromhex(row.split(b",")[1].decode()) for row in raw.splitlines()[1:]
    ]
    frames = b"".join(samples[:300])
    for i, key in enumerate(keys):
        require(
            predictions[f"still-{i + 1}"] == answer["seconds"][key],
            "prediction differs",
        )
        require(
            align.scores(samples[300 + i], frames) == detail["results"][key],
            "distances differ",
        )
    score = trial.score(answer)
    require(score["answer"] == detail["answer"], "answer changed")
    rows = score["results"]
    return dict(
        score=score,
        wrong_deltas={
            key: {
                other: r["guess"] - v["label"]
                for other, v in rows.items()
                if other != key
            }
            for key, r in rows.items()
        },
        stills=dict(zip(predictions, keys)),
        table_sha256=sha(raw),
        plan=trial.plan()[0],
    )


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True, indent=2))
