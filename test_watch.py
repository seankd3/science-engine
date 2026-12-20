import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import public_client as client
import watch
from roundcheck import encode, receipt
from verify import sha

BASE = Path(__file__).resolve().parent
REPO = client.DEFAULT_REPO
ITEMS = json.loads((BASE / "examples/watch.json").read_bytes())


def change(root, transform):
    p = root / "public/v1/index.json"
    data = json.loads(p.read_bytes())
    transform(data)
    p.write_bytes(encode(data))


def edit_file(root, field, modify):
    def edit(index):
        record = field(index)
        path = root / "public/v1" / record["path"]
        data = json.loads(path.read_bytes())
        modify(data)
        raw = encode(data)
        path.write_bytes(raw)
        record.update(bytes=len(raw), sha256=sha(raw))

    change(root, edit)


class Watch(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.root = self.tmp / "source"
        shutil.copytree(BASE / "public/v1", self.root / "public/v1")
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        watch.setup(self.db)
        self.config = {REPO: dict(mirror=self.root)}

    def poll(self, items=ITEMS, config=None, max_bytes=2**21, max_reads=32):
        return watch.poll(
            self.db, items, watch.Budget(max_bytes, max_reads), config or self.config
        )

    def test_packet_withdrawal_is_separate_from_changing_the_test(self):
        items = [dict(kind="question", repo=REPO, id="kodiak-time")]
        self.assertEqual(self.poll(items)["started"], 1)
        change(self.root, lambda i: i["questions"]["kodiak-time"].pop("inputs"))
        notice = self.poll(items)["notices"][0]["change"]
        self.assertFalse(notice["test_changed"])
        self.assertTrue(notice["inputs_changed"])
        self.assertEqual(self.poll(items)["quiet"], 1)

    def test_reviewer_inbox_distinguishes_numeric_and_threshold_disputes(self):
        items = [dict(kind="repeat", repo=REPO, id="three-buoys")]
        self.assertEqual(self.poll(items)["started"], 1)

        def add_tests(records):
            template = next(iter(records.values()))
            for i, n in enumerate([109, 115, 128]):
                answer = template["answer"]
                values = dict(answer["results"], **{"monterey-hits": n})
                entry = dict(
                    template, handle=f"Example{i}", answer=dict(answer, results=values)
                )
                records[receipt(entry)] = entry

        edit_file(
            self.root, lambda i: i["repeats"]["three-buoys"]["returns"], add_tests
        )
        event = self.poll(items)["notices"][0]["change"]
        self.assertEqual(event["new_returns"], 3)
        self.assertEqual(event["disputes"], 3)
        self.assertEqual(event["new_threshold_reversals"], 1)
        self.assertEqual(event["new_invalid_measurements"], 1)
        self.assertFalse(event["criterion_changed"])

    def test_rule_change_preserves_the_return_and_checks_for_withdrawal(self):
        name = "three-buoys"
        items = [dict(kind="repeat", repo=REPO, id=name, handle="Reader")]

        def spec(idx):
            return idx["repeats"][name]

        def remove(index):
            self.saved = spec(index).pop("criterion")

        change(self.root, remove)
        self.assertEqual(self.poll(items)["started"], 1)
        change(self.root, lambda index: spec(index).update(criterion=self.saved))
        addition = self.poll(items)
        self.assertEqual(addition["changed"], 1)
        event = addition["notices"][0]["change"]
        self.assertTrue(event["criterion_changed"])
        self.assertEqual(event["new_returns"], 0)
        edit_file(
            self.root,
            lambda i: spec(i)["criterion"],
            lambda d: d["rule"].update(percent=80),
        )
        self.assertEqual(self.poll(items)["changed"], 1)
        detail = json.loads(
            self.db.execute(
                "SELECT detail FROM notices ORDER BY seq DESC LIMIT 1"
            ).fetchone()[0]
        )
        self.assertFalse(detail["previous_criterion"]["reference"]["meets_target"])
        self.assertTrue(detail["criterion"]["reference"]["meets_target"])
        self.assertEqual(len(detail["effects"]), 1)
        self.assertEqual(self.poll(items)["quiet"], 1)
        change(self.root, remove)
        self.assertEqual(self.poll(items)["changed"], 1)
        change(self.root, lambda i: spec(i).pop("returns"))
        self.assertTrue(self.poll(items)["errors"])

    def run_cli(self, *args, exit_code=0):
        ret = subprocess.run(
            [
                sys.executable,
                "-ESB",
                BASE / "watch.py",
                "--state",
                self.tmp / "my.db",
                *args,
            ],
            capture_output=True,
            cwd=self.tmp,
        )
        self.assertEqual(ret.returncode, exit_code, ret.stderr)
        return json.loads(ret.stdout)

    @patch("http.client.HTTPSConnection", side_effect=AssertionError)
    def test_public_reader_and_ack(self, _):
        cmd = (
            "poll",
            BASE / "examples/watch.json",
            "--mirror",
            REPO + "=" + str(self.root),
        )
        first = self.run_cli(*cmd)
        self.assertEqual((first["started"], first["pending"]), (4, 0))
        self.assertNotIn(str(self.root), str(first))
        change(
            self.root,
            lambda i: i["questions"]["wave-peaks"]["next"].update(title="A new check"),
        )
        # The old profile still labels the original recommendation current.
        stale = self.run_cli(*cmd, exit_code=2)
        self.assertEqual((stale["quiet"], stale["pending"]), (3, 0))
        self.assertEqual(stale["errors"][0]["item"]["id"], "wave-peaks")

        def update_profile(profile):
            for entry in profile["research"]["wave-peaks"].values():
                for use in entry["uses"].values():
                    use["current_test"] = False

        edit_file(
            self.root, lambda i: i["contributors"]["engine-audit"], update_profile
        )
        result = self.run_cli(*cmd)
        self.assertEqual((result["changed"], result["quiet"]), (1, 3))
        self.assertEqual(result["reads"], 2)
        (notice,) = result["notices"]
        self.assertEqual(notice["item"]["id"], "wave-peaks")
        seq = str(notice["seq"])
        self.assertEqual(self.run_cli("inbox")["notices"], [notice])
        self.assertEqual(self.run_cli(*cmd)["notices"], [notice])
        self.assertEqual(
            self.run_cli("read", seq)["detail"]["next_test"]["title"], "A new check"
        )
        self.assertTrue(self.run_cli("ack", seq)["acknowledged"])
        self.assertFalse(self.run_cli("ack", seq)["acknowledged"])
        self.assertEqual(self.run_cli(*cmd)["pending"], 0)
        self.assertEqual(
            self.run_cli(*cmd, "--max-bytes", "1", exit_code=2)["reads"], 0
        )

    def test_sensor_metadata_only(self):
        self.assertEqual(self.poll()["started"], 4)

        def revise(feed):
            feed["monterey-waves"]["series"]["samples_sha256"] = "a" * 64

        edit_file(self.root, lambda i: i["datasets"], revise)
        result = self.poll()
        self.assertEqual((result["changed"], result["reads"]), (1, 2))
        self.assertTrue(result["notices"][0]["change"]["samples_changed"])
        self.assertFalse((self.root / "data").exists())

    def test_dropped_evidence_and_failed_read_do_not_advance(self):
        self.assertEqual(self.poll()["started"], 4)

        def heads():
            return dict(self.db.execute("select item,head from checkpoints"))

        before = heads()
        question = watch.selections(ITEMS)[0]
        key = watch.receipt(question)

        def omit(report):
            report["proposals"].clear()
            report["summary"]["latest"].clear()

        edit_file(self.root, lambda i: i["questions"]["wave-peaks"]["report"], omit)

        def remove_links(index):
            index["questions"]["wave-peaks"].pop("uses")
            index["questions"]["wave-peaks"]["next"] = None
            index["questions"]["xray-audit"]["next"]["title"] = "Check this too"

        change(self.root, remove_links)
        out = self.poll()
        self.assertEqual((out["complete"], out["changed"], out["quiet"]), (False, 1, 2))
        self.assertEqual(out["errors"][0]["item"], question)
        self.assertEqual(heads()[key], before[key])
        # Recover from an unavailable source without dropping the real notice.
        unavailable = self.poll(config={REPO: dict(mirror=self.tmp / "no-source")})
        self.assertEqual(unavailable["pending"], 1)
        self.assertEqual(len(unavailable["errors"]), 4)
        resumed = self.poll(config={REPO: dict(mirror=BASE)})
        self.assertEqual(
            (resumed["complete"], resumed["changed"], resumed["pending"]), (True, 1, 2)
        )

    def test_budget_and_rotation(self):
        funds = watch.Budget(10, 1)

        def fail(path, limit):
            self.assertEqual(limit, 9)
            raise OSError()

        with self.assertRaises(OSError):
            funds.fetch(fail, "index.json", 300)
        self.assertEqual((funds.charged, funds.left), (10, 0))
        with self.assertRaises(watch.Limit):
            funds.fetch(fail, "index.json", 300)
        tiny = self.poll(max_bytes=5)
        self.assertEqual(
            (tiny["bytes_charged"], tiny["reads"], tiny["complete"]), (5, 1, False)
        )
        self.assertEqual(tiny["errors"][0]["error"], "budget")
        work = [ITEMS[2], ITEMS[3]]
        for _ in range(2):
            result = self.poll(work, max_reads=2)
            self.assertLessEqual(result["reads"], 2)
        self.assertEqual(self.poll(work, max_reads=1)["quiet"], 2)

    def test_independent_projects_and_local_corruption(self):
        alt = self.tmp / "other"
        shutil.copytree(self.root, alt)
        config = dict(self.config)
        name = "Other/Group"
        config[name] = dict(mirror=alt)
        items = [ITEMS[3], dict(ITEMS[3], repo=name)]
        broken = self.poll(items, config)
        self.assertEqual(broken["started"], 1)
        self.assertEqual(broken["errors"][0]["item"]["repo"], name)
        change(alt, lambda i: i.update(repository=name))
        ready = self.poll(items, config)
        self.assertEqual((ready["started"], ready["quiet"]), (1, 1))
        self.db.execute(
            "update objects set body=? where digest=?",
            (b"{}", sha((alt / "public/v1/index.json").read_bytes())),
        )
        self.db.commit()
        out = self.poll(items, config)
        self.assertEqual((out["complete"], out["quiet"]), (False, 1))

    def test_reject_unknown_config_and_extra_sources(self):
        for items in (
            [],
            [ITEMS[0], ITEMS[0]],
            [dict(ITEMS[0], command="run")],
            [dict(ITEMS[0], repo="../other")],
            [dict(ITEMS[2], id="../../bad")],
        ):
            with self.assertRaises(ValueError):
                self.poll(items)
        with self.assertRaises(ValueError):
            self.poll(config={"other/repo": dict(mirror=self.root)})

    def test_interrupted_poll_is_atomic(self):
        self.poll()
        old = list(self.db.execute("SELECT * FROM checkpoints ORDER BY item"))
        change(
            self.root,
            lambda i: i["questions"]["xray-audit"]["next"].update(
                title="A different test"
            ),
        )
        self.db.execute(
            "CREATE TRIGGER abort_notice BEFORE INSERT ON notices BEGIN SELECT RAISE(ABORT,'interrupted'); END;"
        )
        with self.assertRaisesRegex(sqlite3.IntegrityError, "interrupted"):
            self.poll()
        self.assertEqual(
            old, list(self.db.execute("SELECT * FROM checkpoints ORDER BY item"))
        )
        self.assertEqual(watch.inbox(self.db)["pending"], 0)
        self.db.execute("DROP TRIGGER abort_notice")
        self.assertEqual(self.poll()["pending"], 1)

    def test_first_profile_can_be_checked_without_rereading_old_source(self):
        def no_profile(index):
            index["questions"]["wave-peaks"].pop("uses")
            index["contributors"].pop("engine-audit")

        change(self.root, no_profile)
        self.assertEqual(self.poll(ITEMS[:1])["started"], 1)
        shutil.rmtree(self.root)
        newer = self.poll(ITEMS[:1], {REPO: dict(mirror=BASE)})
        self.assertEqual(newer["changed"], 1)
        uses = list((BASE / "uses/wave-peaks").glob("*.json"))
        self.assertTrue(uses)
        self.assertEqual(newer["notices"][0]["change"]["uses"], len(uses))

    def test_refuse_unrelated_database(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE personal(value TEXT)")
            with self.assertRaisesRegex(ValueError, "watch database"):
                watch.setup(db)
            self.assertEqual(
                list(db.execute("SELECT name FROM sqlite_master")), [("personal",)]
            )
