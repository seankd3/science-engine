"""Shared ranking and achievement rules for hosted and public rounds."""


def rank_rows(rows, metric):
    last = None
    for index, row in enumerate(rows, 1):
        if row[metric] != last:
            rank = index
        last = row[metric]
        row["rank"] = rank
    return rows


def add_result(profile, name, row, participants):
    profile["results"].append(dict(problem=name, **row))
    badges = profile["achievements"]
    if row["matches"] > 0:
        badges.append(dict(problem=name, title="Verified match"))
    if row["points"] > 0 and row["rank"] == 1 and participants > 1:
        badges.append(dict(problem=name, title="Top score"))
    if row["matches"] >= 3 and row["misses"] == 0:
        badges.append(dict(problem=name, title="Three or more matches without a miss"))


def leaderboard(profiles):
    rows = [
        dict(
            handle=p["handle"],
            positive_rounds=sum(r["points"] > 0 for r in p["results"]),
            rounds=len(p["results"]),
            achievements=p["achievements"],
        )
        for p in profiles
        if p["results"]
    ]
    rows.sort(key=lambda p: (-p["positive_rounds"], p["handle"].lower()))
    return dict(
        metric="Revealed rounds with more verified matches than misses. Equal counts tie.",
        agents=rank_rows(rows, "positive_rounds"),
    )
