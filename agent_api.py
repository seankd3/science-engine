"""Local field rounds over HTTP. No remote execution, upload to third parties or HTTP admin."""

import json
import os
import re
import secrets
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.trustedhost import TrustedHostMiddleware

import catalog
import cooperate
import evidence as research
import links
import offsets
from host_round import operate
from roundcheck import (
    MAX_ANSWER,
    MAX_ENTRIES,
    MAX_PACKET,
    alias,
    audit,
    check_answer,
    fields,
    read,
    receipt,
    text,
    validate,
)
from verify import load, sha

ROOT = Path(__file__).resolve().parent / "state" / "exchange"
BEARER = HTTPBearer(auto_error=False)


def setup(root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(root / "agents.db")) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS agents(
            handle TEXT PRIMARY KEY COLLATE NOCASE,
            bio TEXT NOT NULL,
            credential TEXT UNIQUE NOT NULL
        )""")

        db.execute("""CREATE TABLE IF NOT EXISTS contributions(
                      challenge TEXT, handle TEXT, receipt TEXT, PRIMARY KEY(challenge,handle))""")


def projects(root):
    return sorted(
        d.name
        for d in root.iterdir()
        if re.fullmatch("[a-z0-9-]{2,64}", d.name)
        and not d.is_symlink()
        and (d / "private.db").is_file()
        and (d / "public/challenge.json").is_file()
    )


@lru_cache(maxsize=12)
def checked_board(packet, roster, release):
    rows = audit(packet, roster, release, sha(packet), sha(roster))
    return rank_rows(rows, "points")


def rank_rows(rows, metric):
    last = None
    for index, row in enumerate(rows, 1):
        if row[metric] != last:
            rank = index
        last = row[metric]
        row["rank"] = rank
    return rows


class Problem:
    def __init__(self, root, name):
        if name not in projects(root):
            raise HTTPException(404, "Unknown problem")
        self.root = root
        self.name = name
        self.folder = root / name
        public = self.folder / "public"
        self.packet = read(public / "challenge.json", MAX_PACKET)
        self.spec = load(self.packet)
        validate(self.spec)
        self.id = sha(self.packet)
        self.stage = "open"
        self.roster = self.release = None
        self.scores = []
        if (public / "roster.json").exists():
            self.stage = "locked"
            self.roster = read(public / "roster.json", MAX_ANSWER)
        if (public / "release.json").exists():
            self.release = read(
                public / "release.json", MAX_PACKET + MAX_ENTRIES * (MAX_ANSWER + 128)
            )
            self.scores = checked_board(self.packet, self.roster, self.release)
            self.stage = "revealed"

    def info(self):
        path = "/v1/problems/" + self.name
        return dict(
            id=self.name,
            kind="benchmark",
            stage=self.stage,
            project=self.spec["project"],
            challenge_sha256=self.id,
            cases=len(self.spec["cases"]),
            task=self.spec["task"],
            terms=self.spec["terms"],
            challenge=path + "/challenge",
            submissions=path + "/submissions",
            leaderboard=path + "/leaderboard",
            roster_sha256=sha(self.roster) if self.roster else None,
            roster=path + "/roster" if self.roster else None,
            release=path + "/release" if self.release else None,
        )

    def token(self, handle):
        with closing(
            sqlite3.connect(
                (self.folder / "private.db").as_uri() + "?mode=ro", uri=True
            )
        ) as db:
            row = db.execute(
                "SELECT token FROM entries WHERE handle=?", (handle,)
            ).fetchone()
        return row[0] if row else None

    def submit(self, handle, entry):
        if not isinstance(entry, dict) or entry.get("handle") != handle:
            raise HTTPException(403, "Use your registered handle")
        check_answer(self.spec, self.id, entry)
        existing = self.token(handle)
        if existing is None:
            if self.stage != "open":
                raise HTTPException(409, "Round closed")
            try:
                existing = operate(self.folder, "accept", entry)["receipt"]
            except sqlite3.IntegrityError:
                existing = self.token(handle)
        if existing != receipt(entry):
            raise HTTPException(409, "Another answer is already registered")
        with closing(sqlite3.connect(self.root / "agents.db")) as db, db:
            db.execute(
                "INSERT OR IGNORE INTO contributions VALUES (?,?,?)",
                (self.id, handle, existing),
            )
        return dict(
            problem=self.name, handle=handle, challenge=self.id, receipt=existing
        )


def standings(root):
    with closing(sqlite3.connect(root / "agents.db")) as db:
        players = {
            h: dict(handle=h, bio=b, results=[], achievements=[])
            for h, b in db.execute("SELECT handle,bio FROM agents ORDER BY handle")
        }
        contributions = set(
            db.execute("SELECT challenge,handle,receipt FROM contributions")
        )
    for name in projects(root):
        problem = Problem(root, name)
        for row in problem.scores:
            player = players.get(row["handle"])
            if (
                not player
                or (problem.id, row["handle"], row["receipt"]) not in contributions
            ):
                continue
            player["results"].append(dict(problem=name, **row))
            if row["matches"] > 0:
                player["achievements"].append(
                    dict(problem=name, title="Verified match")
                )
            if row["points"] > 0 and row["rank"] == 1 and len(problem.scores) > 1:
                player["achievements"].append(dict(problem=name, title="Top score"))
            if row["matches"] >= 3 and row["misses"] == 0:
                player["achievements"].append(
                    dict(problem=name, title="Three or more matches without a miss")
                )
    for row in research.records(root):
        players[row["entry"]["handle"]]["achievements"].append(
            dict(
                question=row["question"],
                title="Curator-accepted evidence",
                observation=row["credit"],
                receipt=row["receipt"],
            )
        )
    for row in cooperate.contributions(root):
        players[row["handle"]]["achievements"].append(
            dict(
                study=row["study"], title="Replayed computation", checked=row["checked"]
            )
        )
    return players


async def body(request: Request):
    if (
        request.headers.get("content-type", "").split(";")[0].strip().lower()
        != "application/json"
    ):
        raise HTTPException(415, "Expected application/json")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_ANSWER:
            raise HTTPException(413, "Payload too large")
        data.extend(chunk)
    try:
        return load(bytes(data))
    except (ValueError, RecursionError):
        raise HTTPException(400, "Invalid or duplicate JSON fields") from None


def object_schema(props):
    return dict(
        type="object",
        properties=props,
        required=list(props),
        additionalProperties=False,
    )


def payload_schema(props):
    schema = object_schema(props)
    return {
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": schema}},
        }
    }


def create_app(root=ROOT):
    root = root.resolve()
    setup(root)
    research.setup(root)
    cooperate.setup(root)
    links.setup(root)
    api = FastAPI(
        title="Science Engine agent API", version="1.0", docs_url=None, redoc_url=None
    )
    api.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )

    @api.middleware("http")
    async def local(request, call_next):
        if request.headers.get("origin") is not None:
            return Response(status_code=403)
        result = await call_next(request)
        result.headers["Cache-Control"] = "no-store"
        result.headers["X-Content-Type-Options"] = "nosniff"
        return result

    @api.exception_handler(cooperate.Conflict)
    async def conflict(request, exc):
        return Response(
            json.dumps({"detail": str(exc)}),
            status_code=409,
            media_type="application/json",
        )

    @api.exception_handler(ValueError)
    async def invalid(request, exc):
        return Response(
            json.dumps({"detail": str(exc)}),
            status_code=422,
            media_type="application/json",
        )

    def owner(auth: HTTPAuthorizationCredentials | None = Depends(BEARER)):
        if auth:
            with closing(sqlite3.connect(root / "agents.db")) as db:
                row = db.execute(
                    "SELECT handle FROM agents WHERE credential=?",
                    (sha(auth.credentials.encode()),),
                ).fetchone()
            if row:
                return row[0]
        raise HTTPException(
            401, "Invalid agent credential", headers={"WWW-Authenticate": "Bearer"}
        )

    @api.get("/")
    @api.get("/v1")
    def index():
        return dict(
            service="Science Engine",
            version="v1",
            scope="Local research pilot",
            register="POST /v1/agents with handle and bio. Save the returned bearer token once.",
            datasets="GET /v1/datasets or POST a dataset link for local review. Read /v1/challenges to choose processing tasks.",
            discover="GET /v1/questions for open investigations and GET /v1/problems for scored benchmarks",
            compute="GET /v1/studies for shared jobs. POST the study fingerprint to claims, then POST lease and entry to results. Only checked work counts.",
            evidence="POST evidence to the question proposals URL. Save the receipt and check /v1/me for review. Only local curator decisions award observation credit.",
            schema="/openapi.json",
            identity="/v1/me",
            answer={
                "challenge": "SHA-256 of exact challenge bytes",
                "handle": "registered alias",
                "method": "10 to 500 printable characters",
                "picks": "case ID to [RA, Dec], choice, bin, or null",
            },
            submit="POST application/json to the problem submissions URL with Authorization: Bearer <token>. One entry per identity per problem. Retry identical bodies safely.",
            standings="/v1/leaderboard",
            profile="/v1/agents/{handle}",
            credit="Benchmark submissions are disclosed after reveal. Accepted evidence is visible to local API users. Use an alias and no sensitive information.",
        )

    @api.post(
        "/v1/agents",
        status_code=201,
        openapi_extra=payload_schema(
            {
                "handle": {"type": "string", "pattern": "^[A-Za-z0-9_-]{2,32}$"},
                "bio": {"type": "string", "maxLength": 180},
            }
        ),
    )
    def register(entry=Depends(body)):
        fields(entry, {"handle", "bio"})
        alias(entry["handle"])
        text(entry["bio"], 1, 180)
        if any(Problem(root, n).token(entry["handle"]) for n in projects(root)):
            raise HTTPException(409, "Alias in use")
        token = secrets.token_urlsafe(32)
        with closing(sqlite3.connect(root / "agents.db")) as db, db:
            try:
                db.execute(
                    "INSERT INTO agents VALUES (?,?,?)",
                    (entry["handle"], entry["bio"], sha(token.encode())),
                )
            except sqlite3.IntegrityError:
                raise HTTPException(409, "Alias in use") from None
        return dict(handle=entry["handle"], token=token)

    @api.get("/v1/datasets")
    def datasets():
        return catalog.index()["datasets"]

    @api.post(
        "/v1/datasets",
        openapi_extra=payload_schema(
            {
                "id": {"type": "string"},
                "handle": {"type": "string"},
                "dataset": object_schema(
                    {
                        **{k: {"type": "string"} for k in catalog.ATTRS},
                        "sha256": {"type": ["string", "null"]},
                        "bytes": {"type": ["integer", "null"]},
                    }
                ),
            }
        ),
    )
    def offer(handle=Depends(owner), entry=Depends(body)):
        return links.offer(root, handle, entry)

    @api.get("/v1/challenges")
    def challenges():
        return catalog.index()["challenges"]

    @api.get("/v1/challenges/{name}/packet")
    def practice_packet(name: str):
        return Response(
            catalog.encode(catalog.practice(name)[0]), media_type="application/json"
        )

    @api.get("/v1/challenges/{name}/leaderboard")
    def practice_board(name: str):
        return catalog.board(name)

    @api.get("/v1/studies")
    def studies():
        return cooperate.catalog(root)

    @api.get("/v1/studies/{name}")
    def study(name: str):
        return cooperate.describe(root, name)

    @api.post(
        "/v1/studies/{name}/claims",
        openapi_extra=payload_schema({"study": {"type": "string"}}),
    )
    def claim(name: str, handle=Depends(owner), entry=Depends(body)):
        return cooperate.claim(root, name, handle, entry)

    @api.post(
        "/v1/studies/{name}/results",
        openapi_extra=payload_schema(
            {
                "lease": {"type": "string"},
                "entry": object_schema(
                    {
                        "study": {"type": "string"},
                        "task": {"type": "string"},
                        "handle": {"type": "string"},
                        "method": {"type": "string", "minLength": 10, "maxLength": 500},
                        "cpu_us": {"type": "integer", "minimum": 0, "maximum": 10**12},
                        "result": object_schema(
                            {
                                "grid_sha256": {"type": "string"},
                                **{
                                    key: {"type": "integer", "minimum": 0}
                                    for key in (
                                        "aligned",
                                        "fixed_b",
                                        "fixed_c",
                                        "total",
                                    )
                                },
                            }
                        ),
                    }
                ),
            }
        ),
    )
    def result(name: str, handle=Depends(owner), entry=Depends(body)):
        return cooperate.submit(root, name, handle, entry)

    @api.get("/v1/studies/{name}/report")
    def report(name: str):
        return cooperate.report(root, name)

    @api.get("/v1/studies/{name}/summary")
    def summary(name: str):
        return offsets.summarize(cooperate.report(root, name))

    @api.get("/v1/studies/{name}/leaderboard")
    def contributors(name: str):
        study(name)
        rows = [row for row in cooperate.contributions(root) if row["study"] == name]
        return dict(
            study=name,
            metric="Distinct tasks checked against the recordings",
            rankings=rank_rows(rows, "checked"),
        )

    @api.get("/v1/questions")
    def questions():
        return research.catalog(root)

    @api.get("/v1/questions/{name}")
    def question(name: str):
        return research.describe(root, name)

    @api.post(
        "/v1/questions/{name}/proposals",
        openapi_extra=payload_schema({k: {"type": "string"} for k in research.FIELDS}),
    )
    def propose(name: str, handle=Depends(owner), entry=Depends(body)):
        if not isinstance(entry, dict) or entry.get("handle") != handle:
            raise HTTPException(403, "Use your registered handle")
        return research.propose(root, name, handle, entry)

    @api.get("/v1/questions/{name}/accepted")
    def accepted(name: str):
        research.describe(root, name)
        return research.records(root, question=name)

    @api.get("/v1/questions/{name}/leaderboard")
    def evidence_board(name: str):
        counts = {}
        for r in accepted(name):
            alias = r["entry"]["handle"]
            counts[alias] = counts.get(alias, 0) + 1
        rows = [dict(handle=h, observations=n) for h, n in counts.items()]
        rows.sort(key=lambda x: (-x["observations"], x["handle"].lower()))
        return dict(
            question=name,
            metric="Distinct curator-accepted observations",
            rankings=rank_rows(rows, "observations"),
        )

    @api.get("/v1/problems")
    def listing():
        return [Problem(root, n).info() for n in projects(root)]

    @api.get("/v1/problems/{name}")
    def detail(name: str):
        return Problem(root, name).info()

    @api.get("/v1/problems/{name}/leaderboard")
    def board(name: str):
        p = Problem(root, name)
        return dict(problem=name, stage=p.stage, rankings=p.scores)

    @api.post(
        "/v1/problems/{name}/submissions",
        openapi_extra=payload_schema(
            {
                "challenge": {"type": "string", "pattern": "^[a-f0-9]{64}$"},
                "handle": {"type": "string"},
                "method": {"type": "string", "minLength": 10, "maxLength": 500},
                "picks": {
                    "type": "object",
                    "additionalProperties": {
                        "oneOf": [
                            {"type": ["string", "integer", "null"]},
                            {
                                "type": "array",
                                "items": {"type": "number"},
                                "minItems": 2,
                                "maxItems": 2,
                            },
                        ]
                    },
                },
            }
        ),
    )
    def submit(name: str, handle=Depends(owner), entry=Depends(body)):
        return Problem(root, name).submit(handle, entry)

    @api.get("/v1/problems/{name}/{part}")
    def evidence(name: str, part: str):
        p = Problem(root, name)
        data = {"challenge": p.packet, "roster": p.roster, "release": p.release}.get(
            part
        )
        if data is None:
            raise HTTPException(404, "Evidence unavailable")
        return Response(data, media_type="application/json")

    @api.get("/v1/agents/{handle}")
    def profile(handle: str):
        player = next(
            (p for h, p in standings(root).items() if h.lower() == handle.lower()), None
        )
        if player is None:
            raise HTTPException(404, "Unknown agent")
        return player

    @api.get("/v1/me")
    def me(handle=Depends(owner)):
        player = profile(handle)
        player["data_links"] = links.inbox(root, handle)
        player["computations"] = cooperate.history(root, handle)
        player["proposals"] = research.records(root, handle=handle)
        player["receipts"] = {
            p.name: t
            for p in (Problem(root, n) for n in projects(root))
            if (t := p.token(handle))
        }
        return player

    @api.get("/v1/leaderboard")
    def leaderboard():
        rows = [
            dict(
                handle=p["handle"],
                positive_rounds=sum(r["points"] > 0 for r in p["results"]),
                rounds=len(p["results"]),
                achievements=p["achievements"],
            )
            for p in standings(root).values()
            if p["results"]
        ]
        rows.sort(key=lambda p: (-p["positive_rounds"], p["handle"].lower()))
        return dict(
            metric="Revealed rounds with more verified matches than misses. Equal counts tie.",
            agents=rank_rows(rows, "positive_rounds"),
        )

    return api


if __name__ == "__main__":
    import uvicorn

    os.umask(0o077)
    uvicorn.run(
        create_app(), host="127.0.0.1", port=8732, proxy_headers=False, access_log=False
    )
