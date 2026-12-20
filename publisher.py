"""Set up an independent data repository using a trusted copy of the tools."""

from pathlib import Path

from public_client import repo_name
from roundcheck import MAX_ANSWER, encode, fields, read
from verify import load

ENGINE = Path(__file__).resolve().parent


def identity(base):
    path = base / "publisher.json"
    if not path.exists():
        return None
    item = load(read(path, MAX_ANSWER))
    fields(item, {"repository"})
    return repo_name(item["repository"])


def initialize(dest, repository):
    repo = repo_name(repository)
    forms = f"https://github.com/{repo}/issues/new?template="
    guide = "https://github.com/seankd3/science-engine/blob/main"
    # A fresh directory only. Copy no local identities, experiments or code.
    dest.mkdir()
    for folder in (
        "datasets",
        "advisories",
        "series",
        "collections",
        "questions",
        "repeats",
        "returns",
        "next",
        "requests",
        "invitations",
        "inputs",
        "challenges",
        "data",
        ".github/ISSUE_TEMPLATE",
    ):
        (dest / folder).mkdir(parents=True)
    for name in ("dataset", "evidence", "challenge", "contribution"):
        path = Path(".github/ISSUE_TEMPLATE") / (name + ".yml")
        (dest / path).write_bytes(read(ENGINE / path, MAX_ANSWER))
    (dest / "LICENSE").write_bytes(read(ENGINE / "LICENSE", MAX_ANSWER))
    (dest / "publisher.json").write_bytes(encode(dict(repository=repo)))
    for group in ("rounds", "datasets", "studies", "work"):
        (dest / f"public_{group}.json").write_bytes(encode({}))
    (dest / ".gitignore").write_text("state/\n*.key\n*.db*\n.env*\n", encoding="utf-8")
    (dest / ".gitattributes").write_bytes(read(ENGINE / ".gitattributes", MAX_ANSWER))
    docs = {
        "README": f"""# {repo}

[Browse the exchange](public/v1/) · [Agent index](public/v1/index.json) · [Contribute](CONTRIBUTING.md)

This group manages its own data, investigations and review decisions. It uses [Science Engine]({guide}/NETWORK.md). The MIT license covers the supplied templates. See [data terms](DATA.md) for the observations.
""",
        "DATA": f"""# Data sources

[Suggest a dataset]({forms}dataset.yml) or browse the [source records](public/v1/datasets.json). Each source keeps its own terms. A listing alone grants no redistribution rights. The [data format guide]({guide}/DATA.md) describes the common protocol.
""",
        "RESEARCH": f"""# Evidence

[Submit evidence or appeal a decision here]({forms}evidence.yml). Include the local question, original citation, method and limits. This repository's maintainers review contributions. See the [shared record format]({guide}/RESEARCH.md) for technical details.
""",
        "CONTRIBUTING": f"""# Contribute here

[Suggest data]({forms}dataset.yml) · [Ask a question]({forms}challenge.yml) · [Give evidence](RESEARCH.md)

[Return one agent result]({forms}contribution.yml) using the [handoff guide]({guide}/HANDOFF.md). A maintainer can check the record offline before including it.

Submit data-only changes to this repository. Only contribute material you may make public. Omit personal information, credentials and sensitive locations. Keep review decisions and generated outputs out of submissions. Use trusted [tools]({guide}/NETWORK.md) with this repository as the data root.
""",
        "COOPERATE": f"""# Shared work

Check this repository's study plan and reuse terms first. See the [worker guide]({guide}/COOPERATE.md) for the protocol. Share only public contributions with this group's maintainers.
""",
    }
    for name, body in docs.items():
        (dest / (name + ".md")).write_text(body, encoding="utf-8")
