"""Choose every two-still CPHD window from the public indexes without fetching media."""

import json

import parts
from audits.kodiak.coverage import ROOT, time
from public_client import Exchange
from verify import require


def plan():
    api = Exchange(mirror=ROOT)
    images, videos = [
        parts.listing(parts.open_list(api, "kodiak-" + name)[1], suffix)
        for name, suffix in [("images", "_CPHD.jpg"), ("videos", "_CPHD_Low.mp4")]
    ]
    stills = sorted(((time(v), v) for v in images["items"]), key=lambda p: p[0])
    windows = []
    for video in sorted(videos["items"], key=time):
        start = time(video)
        group = [v for stamp, v in stills if 0 <= (stamp - start).total_seconds() < 300]
        if len(group) == 2:
            windows.append(dict(video=video, stills=group))
    rows = [v for w in windows for v in [w["video"], *w["stills"]]]
    require(len(rows) == 6 and len({v["id"] for v in rows}) == 6, "changed selection")
    return dict(
        images=images["collection"],
        videos=videos["collection"],
        images_searched=len(stills),
        videos_searched=videos["matching"],
        windows=windows,
        read_bytes=sum(v["read_bytes"] for v in rows),
        output_bytes=sum(v["output_bytes"] for v in rows),
    )


if __name__ == "__main__":
    print(json.dumps(plan(), sort_keys=True, indent=2))
