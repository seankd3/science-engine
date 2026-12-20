"""A bounded workspace for an agent, with no authority to submit or run publisher code."""

import sqlite3
import tempfile
from pathlib import Path

import advisories
import allocate
import catalog
import gaps
import handoff
import measurements
import network
import outcomes
import public_client
import repeat
import research
import returns
import series
import volunteer
import watch
from roundcheck import MAX_ANSWER, MAX_PACKET, encode, fields, read, receipt, text
from verify import load, require, sha


def save(path, value, limit=MAX_ANSWER):
    """Publish complete bytes once even when two local agents race."""
    import os

    raw = encode(value)
    require(len(raw) <= limit, "record too large")
    with tempfile.NamedTemporaryFile(dir=path.parent) as staged:
        staged.write(raw)
        staged.flush()
        try:
            os.link(staged.name, path)
        except FileExistsError:
            require(read(path, limit) == raw, "a different return already exists")


def verify_inputs(files, packet):
    require(
        files.is_dir()
        and not files.is_symlink()
        and {p.name for p in files.iterdir()}
        == {"task.json", *(v["file"] for v in packet["sources"].values())}
        and read(files / "task.json", MAX_ANSWER) == encode(packet),
        "changed input packet",
    )
    for spec in packet["sources"].values():
        source = spec["source"]
        raw = read(files / spec["file"], source["bytes"])
        require(
            len(raw) == source["bytes"] and sha(raw) == source["sha256"],
            "changed test input",
        )


class Desk:
    def __init__(self, sources, folder, handle, budget, jobs):
        volunteer.participant(handle)
        require(1 <= jobs <= 64, "choose a limit of 1 to 64 jobs")
        require(1 <= len(sources) <= network.MAX_SOURCES, "choose 1 to 16 projects")
        self.handle = handle
        self.folder = folder.resolve() / handle.lower()
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not self.folder.is_symlink(), "unsafe workspace")
        self.budget = budget
        self.jobs = jobs
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        watch.setup(self.db)
        self.choices = {}
        self.advice = {}
        self.previews = {}
        self.unavailable = []
        self.sources = sources
        self.loaded = False
        self.attempt = None

    def discover(self):
        if self.loaded:
            return
        for source in self.sources:
            try:
                api = watch.Reader(self.db, budget=self.budget, **source)
                offers = {}
                feed = load(api.datasets())
                for kind, pin, item in network.inventory(api):
                    if kind not in ("next", "work", "repeat", "series", "review"):
                        continue
                    text(item["label"])
                    if kind == "series":
                        item["skill"] = "time-series"
                        item["dataset"] = item["id"]
                        size = item["input_bytes"]
                    elif kind == "work":
                        item["skill"] = "wave-clock"
                        pending = api.index["work"][item["id"]]["open"]
                        item["task"] = volunteer.task_order(
                            item["study"],
                            self.handle,
                            [k for k in pending if k.startswith(item["dataset"] + ".")],
                        )[0]
                        size = feed[item["dataset"]]["download"]["bytes"]
                    else:
                        size = (
                            item["input_bytes"]
                            if kind == "repeat"
                            else item["archive_bytes"]
                        )
                    item["job"] = (
                        receipt([pin, item["task"]]) if kind == "work" else pin
                    )
                    if kind == "next" and item["packet_sha256"]:
                        item["job"] = receipt([pin, item["packet_sha256"]])
                    network.identifier(item["skill"])
                    choice = receipt([api.repo, api.head, kind, item["id"], pin])
                    offers[choice] = (api, kind, pin, item, size)
                for digest, rows in advisories.histories(feed).items():
                    self.advice.setdefault(digest, []).append((api, feed, rows))
                self.choices.update(offers)
            except network.ERRORS:
                self.unavailable.append(source["repo"])
        self.loaded = True

    def status(self):
        return dict(
            jobs_left=self.jobs,
            bytes_left=self.budget.left,
            reads_left=self.budget.remaining,
            unavailable=self.unavailable,
        )

    def find(
        self,
        kind=None,
        skill=None,
        offset=0,
        quantity=None,
        instrument=None,
        with_review=False,
    ):
        self.discover()
        require(
            kind in (None, "next", "repeat", "work", "series", "review")
            and type(offset) is int
            and offset >= 0,
            "invalid selection",
        )
        rows = []
        for choice, (api, k, pin, item, size) in self.choices.items():
            window = item.get("review_window")
            if with_review and (not window or not public_client.accepting(window)):
                continue
            if instrument is not None and item.get("instrument") != instrument:
                continue
            if quantity is not None and item.get("quantity") != quantity:
                continue
            if (kind and k != kind) or (skill and item["skill"] != skill):
                continue
            rows.append(
                dict(
                    choice=choice,
                    project=api.repo,
                    id=item["id"],
                    kind=k,
                    skill=item["skill"],
                    title=item["label"],
                    archive_bytes=size,
                    review_window=window,
                    quantity=item.get("quantity"),
                    instrument=item.get("instrument"),
                    target_count=item.get("target_count"),
                    packet_sha256=item.get("packet_sha256"),
                    proposal=item.get("proposal"),
                    baseline_bytes=item.get("baseline_bytes"),
                    decision_limits=item.get("decision_limits"),
                    station=item.get("dataset") if k == "work" else None,
                    local=self.state(item["job"]),
                )
            )
        rows.sort(key=lambda row: (row["archive_bytes"], row["choice"]))
        return dict(
            total=len(rows),
            items=rows[offset : offset + 10],
            next_offset=offset + 10 if offset + 10 < len(rows) else None,
            **self.status(),
        )

    def state(self, pin):
        folder = self.folder / pin
        require(not folder.is_symlink(), "unsafe job path")
        if not folder.exists():
            return "new"
        if not (folder / "ready.json").is_file():
            return "incomplete"
        return "returned" if (folder / "result.json").is_file() else "started"

    def describe(self, choice):
        require(choice in self.choices, "select a choice from find_work")
        api, kind, pin, item, size = self.choices[choice]
        name = item["id"]
        feed = load(api.datasets())
        if kind == "repeat":
            # No comparison data or proposal text in the worker's context.
            task, _, _ = repeat.open_task(api, name, pin)
            sources = {k: feed[k]["source"] for k in task["inputs"]}
            brief = dict(
                method=task["method"],
                measures=task["measures"],
                criterion_sha256=item["criterion_sha256"],
                action="Stage the original inputs. Calculate independently and return exact integers.",
            )
        else:
            target, _ = allocate.resolve(api, (kind, name, pin), item)
            key = item["dataset"]
            sources = {key: catalog.dataset(feed[key]["source"])}
            if kind == "series":
                description = feed[key]["series"]
                brief = dict(
                    measurement=description["definition"],
                    coverage=description["coverage"],
                    action="Verify the instrument grid and compare one-gap daily peaks against complete dates with the same clock position hidden.",
                )
            elif kind == "review":
                packet = api.review(name, expected=pin)
                handoff.check_author(packet, self.handle)
                brief = dict(
                    request=packet["request"],
                    target=packet["target"],
                    status=packet["status"],
                    question_source=sources[key],
                    limits=packet["project"]["limits"],
                    acceptance=packet["project"]["acceptance"],
                    action="Check the cited claim. Return linked evidence with limitations and shared dependencies. No decision or credit is awarded.",
                )
                sources = {
                    k: catalog.dataset(v["source"])
                    for k, v in packet["sources"].items()
                }
            elif kind == "next":
                project = load(api.question(name))["context"]["project"]
                brief = dict(
                    test=target["test"],
                    acceptance=project["acceptance"],
                    limits=project["limits"],
                    action="Stage an evidence report. Any outside research needs separate permission and resources.",
                )
                if item["packet_sha256"]:
                    packet = api.inputs(name, expected=item["packet_sha256"])
                    brief.update(
                        question_source=sources[key],
                        packet_sha256=packet["packet_sha256"],
                        instructions=packet["instructions"],
                        action="Stage the approved inputs. Give a fresh worker only the inputs folder. Keep prior proposals separate.",
                    )
                    sources = {
                        k: catalog.dataset(v["source"])
                        for k, v in packet["sources"].items()
                    }
                if "measurement_request" in item:
                    brief["measurements"] = measurements.verify_request(
                        api, name, item["measurement_request"]
                    )
                    brief["baseline_bytes"] = item["baseline_bytes"]
                    brief["decision_limits"] = item["decision_limits"]
                    brief["measurement_request"] = item["measurement_request"]
            else:
                require(size == target["archive_bytes"], "changed archive size")
                brief = dict(
                    station=key,
                    task=item["task"],
                    open_tasks=len(target["tasks"]),
                    action="Run and check one open UTC hour locally with the built-in wave worker.",
                )
        preview = dict(
            choice=choice,
            project=api.repo,
            index=api.head,
            kind=kind,
            id=name,
            selection=pin,
            title=item["label"],
            archive_bytes=size,
            sources=sources,
            **brief,
        )
        # Reuse notices even across projects with different names for the same file.
        # Only the planning agent receives advice. Never put it in the worker's task.
        notices = []
        related = [*sources.values()]
        if "question_source" in brief:
            related.append(brief["question_source"])
        for digest in sorted({s["sha256"] for s in related if s["sha256"]}):
            for publisher, listing, rows in self.advice.get(digest, []):
                advice, _ = advisories.evidence(publisher, listing, digest, rows)
                for token in advice["active"]:
                    entry = advice["events"][token]
                    notices.append(
                        dict(
                            repo=publisher.repo,
                            index=publisher.head,
                            receipt=token,
                            **entry,
                        )
                    )
        if notices:
            preview["advisories"] = notices
        ticket = receipt(preview)
        archives = (
            {(src["sha256"], src["bytes"]) for src in sources.values()}
            if size
            else set()
        )
        self.previews[ticket] = choice, archives
        return dict(
            **preview,
            ticket=ticket,
            local=self.state(item["job"]),
            uncached_archive_bytes=self.uncached(ticket),
            **self.status(),
        )

    def uncached(self, ticket):
        # The catalog is fixed for this session. Other jobs can change the cache.
        _, archives = self.previews[ticket]
        return sum(n for digest, n in archives if watch.cached(self.db, digest) is None)

    def selected(self, ticket):
        require(ticket in self.previews, "describe this choice first")
        choice, _ = self.previews[ticket]
        return self.choices[choice]

    def plan(self, budget, skills, options):
        """Price already described tickets through local completion, including answer checks."""
        allocate.validate_options(budget, skills, options)
        # Budget.fetch reserves a single overflow byte and releases it on success.
        limits = dict(
            budget,
            jobs=self.jobs,
            reads=self.budget.remaining,
            response_bytes=max(0, self.budget.left - 1),
        )
        sizes = {}
        cached = set()
        choices = {}
        skipped = {}
        inputs = {}

        def price(files, digest, size):
            require(sizes.setdefault(digest, size) == size, "inconsistent object sizes")
            if digest not in cached:
                raw = watch.cached(self.db, digest)
                if raw is None:
                    files[digest] = size
                else:
                    require(len(raw) == size, "wrong cached size")
                    cached.add(digest)

        for name, option in sorted(options.items()):
            tasks = []
            downloads = {}
            jobs = set()
            for ticket in option["targets"]:
                require(type(ticket) is str, "use tickets from describe_work")
                api, kind, pin, item, _ = self.selected(ticket)
                job = item["job"]
                require(job not in jobs, "duplicate job in option")
                jobs.add(job)
                state = self.state(job)
                if kind in ("series", "work") and state == "started":
                    # Built-in jobs publish their ready marker and result together.
                    state = "incomplete"
                task = dict(
                    ticket=ticket,
                    sha256=job,
                    project=api.repo,
                    id=item["id"],
                    kind=kind,
                    skill=item["skill"],
                    local=state,
                )
                if "review_window" in item:
                    task["review_window"] = item["review_window"]
                if kind == "review":
                    task["proposal"] = item["proposal"]
                if kind == "work":
                    task["hour"] = item["task"]
                tasks.append(task)
                _, archives = self.previews[ticket]
                inputs[ticket] = sorted(d for d, _ in archives)
                if state == "new":
                    for digest, size in archives:
                        price(downloads, digest, size)
                if kind == "repeat":
                    # Use descriptors only. The worker must finish before comparison.
                    check = api.index["repeats"][item["id"]]
                    report = api.index["questions"][item["question"]]["report"]
                    needed = [check["reference"], report]
                    if "criterion" in check:
                        needed.append(check["criterion"])
                    for obj in needed:
                        price(downloads, obj["sha256"], obj["bytes"])
            closed = [
                t
                for t in tasks
                if t["local"] == "new"
                and "review_window" in t
                and not public_client.accepting(t["review_window"])
            ]
            if closed:
                skipped[name] = dict(reason="review_window_closed", targets=closed)
                continue
            blocked = [t for t in tasks if t["local"] in ("returned", "incomplete")]
            if blocked:
                skipped[name] = dict(reason="inspect_local_work", targets=blocked)
                continue
            transfer = sum(downloads.values())
            cost = dict(
                option["cost"],
                jobs=sum(t["local"] == "new" for t in tasks),
                reads=len(downloads),
                response_bytes=transfer,
            )
            cost["bytes"] += transfer
            allocate.consider(
                choices,
                skipped,
                name,
                option,
                tasks,
                cost,
                skills,
                limits,
                downloads=downloads,
            )

        result = allocate.assess(choices, limits)
        result["skipped"].update(skipped)
        shared = {}
        for row in result["selected"].values():
            for task in row["targets"]:
                for digest in inputs[task["ticket"]]:
                    shared.setdefault(digest, []).append(task["ticket"])
        priorities = dict(budget=budget, skills=skills, options=options)
        body = dict(
            protocol="science-engine/session-plan-1",
            priorities=receipt(priorities),
            limits=limits,
            shared_inputs={k: v for k, v in shared.items() if len(v) > 1},
            **result,
        )
        forecast = dict(
            plan=body,
            receipt=receipt(body),
            **self.status(),
            scope="Forecast only. Check each ticket and terms before starting. Shared data may share errors. Keep fresh workers isolated from prior results.",
        )

        if (
            self.attempt is None
            or self.attempt.forecast["receipt"] != forecast["receipt"]
        ):
            self.attempt = outcomes.Attempt(forecast, priorities)
        return forecast

    def report(self, plan_receipt):
        require(
            self.attempt is not None
            and self.attempt.forecast["receipt"] == plan_receipt,
            "report the latest plan before replanning",
        )
        data = self.attempt.snapshot(self.status())
        summary = outcomes.check(data)
        folder = self.folder / "outcomes"
        folder.mkdir(mode=0o700, exist_ok=True)
        require(not folder.is_symlink(), "unsafe outcomes folder")
        key = receipt(data)
        file = folder / (key + ".json")
        save(file, data, MAX_PACKET)
        return dict(file=str(file), receipt=key, plan_receipt=plan_receipt, **summary)

    def stage(self, api, kind, pin, item, size, folder):
        name = item["id"]
        origin = dict(
            project=api.repo,
            index=api.head,
            id=name,
            kind=kind,
            selection=pin,
            handle=self.handle,
        )
        if kind == "repeat":
            repeat.fetch(api, name, folder / "worker", size, pin)
        elif kind == "series":
            info, slots = series.replay(api, name, pin, size)
            source = load(api.datasets())[name]["source"]
            worker = folder / "worker"
            worker.mkdir(mode=0o700)
            (worker / "grid.json").write_bytes(
                encode(dict(source=source, info=info, samples=slots))
            )
            report = gaps.audit(info, slots)
            (folder / "result.json").write_bytes(encode(report))
            origin["audit"] = receipt(report)
        elif kind == "review":
            api.review(name, folder / "worker", size, pin)
        elif kind == "next":
            (folder / "worker").mkdir(mode=0o700)
            (folder / "worker" / "question.json").write_bytes(api.next_tests(name))
            if item["packet_sha256"]:
                api.inputs(name, folder / "inputs", size, item["packet_sha256"])
                origin["packet_sha256"] = item["packet_sha256"]
        else:
            batch, detail = volunteer.run(
                api, name, item["study"], self.handle, item["dataset"], 1, size
            )
            require(batch[0]["task"] == item["task"], "assigned hour changed")
            save(folder / "result.json", batch)
            origin["batch"] = detail
        save(folder / "ready.json", origin)

    def start(self, ticket):
        if self.attempt is not None:
            return self.attempt.record(ticket, self._start)
        return self._start(ticket)

    def _start(self, ticket):
        api, kind, pin, item, size = self.selected(ticket)
        folder = self.folder / item["job"]
        state = self.state(item["job"])
        require(
            state != "incomplete",
            "unfinished local job, inspect the workspace before retrying",
        )
        if state == "new":
            if "review_window" in item:
                require(
                    public_client.accepting(item["review_window"]),
                    "review window closed",
                )
            require(self.jobs > 0, "job limit reached")
            require(
                self.uncached(ticket) <= max(0, self.budget.left - 1),
                "insufficient remaining read budget",
            )
            folder.mkdir(mode=0o700)
            self.jobs -= 1
            try:
                with tempfile.TemporaryDirectory(dir=self.folder) as stage:
                    self.stage(api, kind, pin, item, size, Path(stage))
                    Path(stage).replace(folder)
            except Exception:
                folder.rmdir()
                raise
        record, inline = self.verify_local(api, kind, pin, item, size)
        result = dict(
            origin=record,
            local=self.state(item["job"]),
            reused=state != "new",
            **self.status(),
        )
        if kind == "series":
            result.update(
                worker=str(folder / "worker"),
                file=str(folder / "result.json"),
                summary=inline,
            )
        elif kind == "work":
            result["file"] = str(folder / "result.json")
        else:
            result["worker"] = str(folder / "worker")
            if kind == "next" and item["packet_sha256"]:
                result["inputs"] = str(folder / "inputs")
            if inline:
                result["csv"] = inline
        return result

    def verify_local(self, api, kind, pin, item, size):
        """A later session may see a different local file under an old name."""
        folder = self.folder / item["job"]
        record = load(read(folder / "ready.json", MAX_ANSWER))
        require(
            record["selection"] == pin
            and record["kind"] == kind
            and record["handle"] == self.handle,
            "job identity differs",
        )
        worker = folder / "worker"
        require(not worker.is_symlink(), "unsafe worker folder")
        inline = {}
        if kind == "repeat":
            task, feed, _ = repeat.open_task(api, item["id"], pin)
            packet, _ = repeat.packet(task, feed, pin)
            require(
                encode(load(read(worker / "task.json", MAX_ANSWER))) == encode(packet),
                "changed worker task",
            )
            small = size <= 4096 and all(
                feed[k]["source"]["format"] == "csv" for k in task["inputs"]
            )
            for key, description in packet["sources"].items():
                source = description["source"]
                raw = read(worker / description["file"], source["bytes"])
                require(
                    len(raw) == source["bytes"] and sha(raw) == source["sha256"],
                    "changed worker input",
                )
                if small:
                    inline[key] = raw.decode("utf-8", errors="replace")
        elif kind == "series":
            packet = load(read(worker / "grid.json", MAX_PACKET))
            fields(packet, {"source", "info", "samples"})
            live = load(api.datasets())[item["id"]]
            require(
                receipt(packet["info"]) == pin
                and receipt(packet["source"]) == receipt(live["source"]),
                "instrument definition changed",
            )
            report = gaps.audit(live["series"], packet["samples"])
            require(
                read(folder / "result.json", MAX_PACKET) == encode(report)
                and record["audit"] == receipt(report),
                "instrument audit changed",
            )
            inline = report
            for key in ("months", "dates"):
                inline["comparison"].pop(key, None)
        elif kind == "review":
            verify_inputs(worker, api.review(item["id"], expected=pin))
        elif kind == "next":
            expected = api.next_tests(item["id"])
            require(
                read(worker / "question.json", len(expected)) == expected,
                "changed question packet",
            )
            if item["packet_sha256"]:
                packet = api.inputs(item["id"], expected=item["packet_sha256"])
                require(
                    record["packet_sha256"] == packet["packet_sha256"],
                    "changed input packet",
                )
                verify_inputs(folder / "inputs", packet)
        else:
            raw = read(folder / "result.json", MAX_ANSWER)
            batch = load(raw)
            require(
                type(batch) is list
                and len(batch) == 1
                and batch[0]["task"] == item["task"]
                and batch[0]["handle"] == self.handle
                and batch[0]["study"] == item["study"]
                and raw == encode(batch)
                and receipt(batch[0]) == record["batch"]["receipts"][item["task"]],
                "changed wave calculation",
            )
        return record, inline

    def match_readings(self, ticket, baseline, logs):
        """Read staged grids only. Never place a local instrument record in a handoff."""
        api, kind, _, item, _ = self.selected(ticket)
        require(
            kind == "next" and "measurement_request" in item, "no measurement request"
        )
        require(
            type(logs) is list and len(logs) <= measurements.MAX_LOGS,
            "invalid log list",
        )
        summary = api.index["questions"][item["id"]]["measurements"]
        require(receipt(summary) == item["measurement_request"], "changed request")

        def staged(key, reference=False):
            source, category, pin, meta, _ = self.selected(key)
            require(
                category == "series" and self.state(meta["job"]) == "returned",
                "stage the series first",
            )
            if reference:
                require(
                    source is api and meta["id"] == item["baseline"],
                    "wrong baseline project or dataset",
                )
            folder = self.folder / meta["job"] / "worker"
            require(not folder.is_symlink(), "unsafe grid folder")
            grid = load(read(folder / "grid.json", MAX_PACKET))
            require(
                receipt(grid["info"]) == pin
                and receipt(grid["source"]) == grid["info"]["definition"]["source"],
                "grid definition changed",
            )
            return grid["info"], grid["samples"]

        info, original = staged(baseline, True)
        result = measurements.match(
            summary, info, original, [staged(key) for key in logs]
        )
        token = receipt(result)
        folder = self.folder / "matches"
        folder.mkdir(mode=0o700, exist_ok=True)
        require(not folder.is_symlink(), "unsafe match folder")
        dest = folder / (token + ".json")
        save(dest, result, MAX_PACKET)
        return dict(
            receipt=token,
            file=str(dest),
            counts=result["counts"],
            if_verified=result["if_verified"],
            scope=result["scope"],
            **self.status(),
        )

    def prepare_contribution(self, ticket, expected):
        api, kind, pin, item, size = self.selected(ticket)
        require(kind != "series", "instrument logs and diagnostics stay private")
        job = item["job"]
        require(self.state(job) == "returned", "finish the job first")
        origin, _ = self.verify_local(api, kind, pin, item, size)
        require(
            origin["project"] == api.repo and origin["id"] == item["id"],
            "different project or task",
        )
        folder = self.folder / job
        entry = load(read(folder / "result.json", MAX_ANSWER))
        if kind == "work":
            require(
                type(entry) is list
                and len(entry) == 1
                and entry[0]["task"] == item["task"],
                "wrong batch",
            )
        require(
            receipt(entry[0] if kind == "work" else entry) == expected,
            "saved receipt differs",
        )
        packet = handoff.prepare(
            api,
            kind,
            item["id"],
            entry,
            pin if kind in ("next", "review") else None,
            handle=self.handle,
        )
        path = folder / ("contribution-" + receipt(packet) + ".json")
        save(path, packet)
        return dict(
            file=str(path),
            project=api.repo,
            id=item["id"],
            kind=kind,
            receipt=packet["receipt"],
            issue_form=f"https://github.com/{api.repo}/issues/new?template=contribution.yml",
            status="Private preview only. Review every field and obtain permission before sharing. Nothing posted.",
            **self.status(),
        )

    def finish(self, ticket, answer):
        if self.attempt is not None:
            return self.attempt.record(ticket, self._finish, answer)
        return self._finish(ticket, answer)

    def _finish(self, ticket, answer):
        api, kind, pin, item, size = self.selected(ticket)
        require(
            kind not in ("work", "series"), "this task already produces a checked file"
        )
        require(
            self.state(item["job"]) in ("started", "returned"), "start this task first"
        )
        folder = self.folder / item["job"]
        name = item["id"]
        self.verify_local(api, kind, pin, item, size)
        if kind == "repeat":
            fields(answer, {"method", "exposure", "results", "limitations"})
            entry = dict(
                protocol=returns.PROTOCOL,
                handle=self.handle,
                limitations=answer["limitations"],
                answer=dict(
                    check=pin,
                    method=answer["method"],
                    exposure=answer["exposure"],
                    results=answer["results"],
                ),
            )
            detail = returns.inspect(api, name, entry)
        else:
            report = load(api.question(name))
            spec = report["context"]
            entry = handoff.proposal(spec, self.handle, answer)
            if kind == "review":
                handoff.response(api.review(name, expected=pin), entry)
            token = receipt(entry)
            require(token not in report["proposals"], "proposal already published")
            report["proposals"][token] = entry
            report["summary"] = research.summarize(
                spec, report["proposals"], report["decisions"]
            )
            require(len(encode(report)) <= MAX_PACKET, "question is full")
            detail = dict(receipt=token, path=f"observations/{name}/{token}.json")
        save(folder / "result.json", entry)
        return dict(
            **detail,
            file=str(folder / "result.json"),
            status="Local draft only. Review permissions and evidence before sharing.",
            **self.status(),
        )
