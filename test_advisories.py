"""One input, multiple projects. Publisher statements and scientific judgments evolve separately."""

import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import advisories
import desk
import exchange
import impact
import public_client
import research
import watch
from examples import clock_groups
from roundcheck import encode, receipt
from test_watch import edit_file
from verify import load

ROOT = Path(__file__).resolve().parent
REPO = public_client.DEFAULT_REPO
LAB = "Example/Clocks"
WATCH = load((ROOT / "examples/watch-astroos.json").read_bytes())
SOURCE = ROOT / "data/astroos.csv"
EVENTS = load((ROOT / "advisories/astroos.json").read_bytes())
EVENT = EVENTS[0]
# Each open history entry stays active until replaced or withdrawn.
ACTIVE = sorted(receipt(e) for e in EVENTS)


class Notices(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.origin = self.tmp / "source"
        self.lab = self.tmp / "lab"
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        watch.setup(self.db)
        self.project = {REPO: dict(mirror=self.origin)}

    def mirror(self):
        shutil.copytree(ROOT / "public/v1", self.origin / "public/v1")

    def poll(self, items=WATCH, reads=16):
        return watch.poll(self.db, items, watch.Budget(300000, reads), self.project)

    def edit(self, func):
        edit_file(
            self.origin,
            lambda index: index["datasets"],
            lambda feed: func(feed["astroos"]),
        )

    def test_new_subscriber_sees_existing_notice_once_and_rejects_rewrite(self):
        self.mirror()
        first = self.poll()
        self.assertEqual((first["started"], first["pending"]), (1, 1))
        row = first["notices"][0]
        self.assertIsNone(row["before"])
        self.assertEqual(row["change"]["active"], ACTIVE)
        self.assertEqual(self.poll(reads=1)["quiet"], 1)
        self.edit(
            lambda item: item["advisories"][0].update(summary="A different warning.")
        )
        self.assertFalse(self.poll()["complete"])
        self.edit(lambda item: item.pop("advisories"))
        self.assertFalse(self.poll()["complete"])
        self.edit(lambda item: item.update(advisories=EVENTS[:1]))
        self.assertFalse(self.poll()["complete"])
        self.edit(lambda item: item.update(advisories=EVENTS))
        self.assertEqual(self.poll()["quiet"], 1)
        self.assertFalse(self.poll([dict(WATCH[0], sha256="0" * 64)])["complete"])
        self.assertEqual(self.poll()["pending"], 1)

    def test_legacy_snapshot_then_correction_and_withdrawal(self):
        self.mirror()
        self.edit(lambda item: item.pop("advisories"))
        self.assertEqual(self.poll()["pending"], 0)
        self.edit(lambda item: item.update(advisories=[EVENT]))
        self.assertEqual(self.poll(reads=1)["errors"][0]["error"], "budget")
        self.assertEqual(self.poll()["changed"], 1)
        correction = dict(
            EVENT,
            replaces=receipt(EVENT),
            summary="Illustrative clarification of the forecast definition.",
        )
        self.edit(lambda item: item["advisories"].append(correction))
        second = self.poll()["notices"][-1]
        self.assertEqual(second["change"]["active"], [receipt(correction)])
        withdrawal = dict(
            EVENT,
            status="withdrawn",
            replaces=receipt(correction),
            action="Retain the underlying study, no current warning in this drill.",
        )
        self.edit(lambda item: item["advisories"].append(withdrawal))
        out = self.poll()
        self.assertEqual(out["notices"][-1]["change"]["active"], [])
        detail = load(
            self.db.execute(
                "select detail from notices order by seq desc limit 1"
            ).fetchone()[0]
        )
        self.assertEqual(len(detail["after"]["events"]), 3)
        self.assertEqual(
            detail["after"]["events"][receipt(EVENT)]["review"]["outcome"], "pending"
        )
        self.assertEqual(self.poll()["quiet"], 1)

    def test_review_and_credit_reversal_do_not_silently_rewrite_advice(self):
        self.mirror()
        self.poll()

        def change_review(outcome):
            def update(report):
                report["decisions"].append(
                    dict(
                        previous=report["summary"]["head"],
                        receipt=EVENT["proposal"],
                        reviewer="Fixture",
                        reason="Local review simulation.",
                        outcome=outcome,
                        credit="fixture" if outcome == "accepted" else None,
                    )
                )
                report["summary"] = research.summarize(
                    report["context"], report["proposals"], report["decisions"]
                )

            edit_file(
                self.origin,
                lambda index: index["questions"]["sky-gaps"]["report"],
                update,
            )

        for outcome in ("accepted", "withdrawn"):
            change_review(outcome)
            out = self.poll()
            self.assertTrue(out["complete"])
            change = out["notices"][-1]["change"]
            self.assertEqual(change["review_changes"], [receipt(EVENT)])
            self.assertEqual(change["active"], ACTIVE)
            detail = load(
                self.db.execute(
                    "select detail from notices order by seq desc limit 1"
                ).fetchone()[0]
            )
            self.assertEqual(
                detail["after"]["events"][receipt(EVENT)]["review"]["outcome"], outcome
            )
        # Even an internally consistent earlier snapshot cannot silently undo a review.
        shutil.copytree(
            ROOT / "public/v1", self.origin / "public/v1", dirs_exist_ok=True
        )
        self.assertFalse(self.poll()["complete"])

    def test_bad_advisories_fail_before_publication(self):
        api = public_client.Exchange(mirror=ROOT)
        feed = load(api.datasets())
        for changes in (
            dict(status="withdrawn"),
            dict(replaces="0" * 64),
            dict(property="other"),
            dict(sha256="0" * 64),
            dict(proposal="0" * 64),
            dict(question="xray-audit"),
            dict(action=""),
            dict(credit="given"),
        ):
            with (
                self.subTest(changes=changes),
                self.assertRaises((ValueError, KeyError)),
            ):
                advisories.evidence(
                    api, feed, EVENT["sha256"], [dict(EVENT, **changes)]
                )
        other = dict(EVENT, replaces=receipt(EVENT), summary="A synthetic amendment.")
        for rows in (
            [EVENT, EVENT],
            [EVENT, other, dict(other, summary="A competing amendment.")],
            [EVENT, dict(other, property="timing")],
        ):
            with self.assertRaises(ValueError):
                advisories.evidence(api, feed, EVENT["sha256"], rows)
        with self.assertRaises(ValueError):
            advisories.histories(dict(feed, alias=feed["astroos"]))

    def consumer(self):
        path = self.tmp / "brief.json"
        path.write_bytes(encode(clock_groups.brief()))
        exchange.launch(self.lab, LAB, path, SOURCE)

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_exact_match_across_projects_and_unrelated_change(self, _):
        self.consumer()
        targets = {REPO: dict(mirror=ROOT), LAB: dict(mirror=self.lab)}

        def across():
            return impact.across(
                self.db, watch.Budget(250000, 48), LAB, "sky-copy", targets
            )

        with patch.object(
            public_client.Exchange, "archive", side_effect=AssertionError
        ):
            result = across()
        a, b = result["projects"][LAB], result["projects"][REPO]
        self.assertEqual(a["declared_sources"]["questions"], ["shared-times"])
        self.assertEqual(len(watch.selections(result["suggested_watches"])),2)
        # Subscribing uses the inbox database, separate from the scan cache.
        with closing(sqlite3.connect(":memory:")) as inbox:
            watch.setup(inbox)
            subscribed = watch.poll(
                inbox, result["suggested_watches"], watch.Budget(300000, 24), targets
            )
        self.assertEqual((subscribed["started"],subscribed["pending"]),(2,1))
        self.assertEqual(subscribed["notices"][0]["item"]["repo"],REPO)
        self.assertFalse(a["advisories"]["active"])
        self.assertEqual(b["declared_sources"]["rounds"], ["next-night"])
        self.assertEqual(b["advisories"]["active"], ACTIVE)
        self.assertEqual(
            b["advisories"]["events"][receipt(EVENT)]["review"]["outcome"], "pending"
        )
        with self.assertRaises(watch.Limit):
            impact.across(self.db, watch.Budget(100000, 1), LAB, "sky-copy", targets)
        with self.assertRaises((OSError, ValueError)):
            impact.across(
                self.db,
                watch.Budget(200000, 48),
                LAB,
                "sky-copy",
                dict(targets, **{"Absent/Lab": dict(mirror=self.origin)}),
            )
        other = self.tmp / "other"
        exchange.launch(
            other,
            "Other/Lab",
            ROOT / "examples/first-question.json",
            ROOT / "examples/thermometer.csv",
        )
        targets["Other/Lab"] = dict(mirror=other)
        self.assertEqual(list(across()["no_exact_match"]), ["Other/Lab"])

    def test_notice_reaches_planner_but_never_changes_worker_input_or_selection(self):
        self.consumer()

        def describe(both):
            sources = [dict(repo=LAB, mirror=self.lab)]
            if both:
                sources.append(dict(repo=REPO, mirror=ROOT))
            d = desk.Desk(
                sources, self.tmp / str(both), "Planner", watch.Budget(400000, 38), 1
            )
            self.addCleanup(d.db.close)
            choice = next(
                r
                for r in d.find("next", "time-gaps")["items"]
                if r["id"] == "shared-times"
            )
            preview = d.describe(choice["choice"])
            job = d.start(preview["ticket"])
            return preview, Path(job["inputs"])

        separate, original = describe(False)
        joined, worker = describe(True)
        self.assertNotIn("advisories", separate)
        self.assertEqual(joined["advisories"][0]["repo"], REPO)
        self.assertEqual(joined["advisories"][0]["receipt"], receipt(EVENT))
        self.assertEqual(joined["selection"], separate["selection"])
        self.assertNotEqual(joined["ticket"], separate["ticket"])

        def files(folder):
            return {
                p.relative_to(folder): p.read_bytes()
                for p in folder.rglob("*")
                if p.is_file()
            }

        self.assertEqual(files(worker), files(original))
        self.assertEqual((worker/"input-1.csv").read_bytes(),SOURCE.read_bytes())
        self.assertNotIn(b"advisories",(worker/"task.json").read_bytes())


class SharedClocks(unittest.TestCase):
    def test_lead_holds_under_each_weighting_but_one_group_can_reverse_it(self):
        result = clock_groups.run(SOURCE.read_bytes())
        self.assertEqual(result["hits"], dict(strict=89, tolerant=88))
        summary = {
            k: (r["groups"], r["strict_minus_tolerant"], r["without_one_group"])
            for k, r in result.items()
            if k in ("track", "station_time", "station_date")
        }
        self.assertEqual(
            summary,
            dict(
                track=(123, "1/123", dict(win=121, tie=2, loss=0)),
                station_time=(40, "1/120", dict(win=39, tie=0, loss=1)),
                station_date=(25, "1/75", dict(win=24, tie=0, loss=1)),
            ),
        )
