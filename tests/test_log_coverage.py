# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Named goal collection, plan formats and reports from saved coverage."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.plan.check import Problems  # noqa: E402
from kirimasim_regress.plan.read import read_plan  # noqa: E402
from kirimasim_regress.run.log_coverage import FILE, MANIFEST_SCHEMA, collect  # noqa: E402
from kirimasim_regress.run.regression import Run  # noqa: E402

COMBINED = """
[plan]
name = "Log coverage"
[defaults]
out_arg = "--out"
wave_arg = ["--wave"]
timeout = "10s"

[[item]]
id = "fifo"
coverage = { goals = [{ goal = "ready", hits = 2 }, { goal = "fault" }] }

[[item.test]]
name = "working"
script = "runner.py"
args = ["stdout"]
log_coverage = { stdout = true }

[[item.test]]
name = "failing"
script = "runner.py"
args = ["wave"]
log_coverage = { stdout = true }
known_issue = "issue-1"

[[item.test]]
name = "skipping"
script = "runner.py"
args = ["wave"]
log_coverage = { stdout = true }
skip = "fixture"
"""

MAPPED = r"""
[plan]
name = "Manifest"
[coverage]
log_goal = '^GOAL:(\S+)$'
[defaults]
out_arg = "--out"
timeout = "10s"

[[item]]
id = "fifo"
refs = ["requirement"]
coverage = { goals = [{ goal = "hit" }, { goal = "hit", over = "test" }, { goal = "hit", over = "run" }] }

[[item.test]]
name = "selected"
script = "runner.py"
args = ["manifest"]
log_coverage = { manifest = "cases.json" }

[[item.test]]
name = "another"
script = "runner.py"
args = ["manifest"]
log_coverage = { manifest = "cases.json" }
"""

RUNNER = f"""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("mode")
parser.add_argument("--wave", action="store_true")
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()

if args.mode == "stdout":
    print("COVER ready\\nCOVER ready\\nCOVER Ready\\nINFO COVER fault\\nCOVER fault ")
elif args.mode == "wave":
    print("COVER fault")
    raise SystemExit(0 if args.wave else 1)
elif args.mode != "missing":
    output = args.out
    output.mkdir()
    (output / "a.log").write_text("GOAL:hit\\n")
    (output / "b.log").write_text("GOAL:other\\n")
    (output / "d.log").write_text("GOAL:hit\\n")
    cases = [
        {{"configuration": "A", "case": "passing", "kind": "functional", "result": "pass", "log": "a.log"}},
        {{"configuration": "B", "case": "passing", "kind": "functional", "result": "pass", "log": "b.log"}},
        {{"configuration": "B", "case": "diagnostic", "kind": "diagnostic", "result": "pass", "log": "d.log"}},
    ]
    if args.mode == "escape":
        cases[0]["log"] = "../output.log"
    elif args.mode == "duplicate":
        cases.append(dict(cases[0], case="other"))
    elif args.mode == "unreadable":
        cases[0]["log"] = "gone.log"
    (output / "cases.json").write_text(json.dumps({{"schema": {MANIFEST_SCHEMA!r}, "cases": cases}}))
""".lstrip()


class LogCoverageTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name).resolve()
        self.plan = self.root / "plan.toml"
        self.directory = self.root / "regression"
        (self.root / "runner.py").write_text(RUNNER, encoding="utf-8")
        self.config = self.root / "config.toml"
        self.config.write_text("", encoding="utf-8")

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            status = cli.main([str(arg) for arg in args])
        return status, out.getvalue(), err.getvalue()

    def run_plan(self, contents, *options):
        self.plan.write_text(contents, encoding="utf-8")
        return self.invoke("run", self.plan, "--config", self.config, "-j", "1", "--out", self.directory, *options)

    def saved(self):
        return json.loads((self.directory / FILE).read_bytes())

    def test_a_shared_failure_runs_once_and_report_knows_the_owner(self):
        plan = COMBINED.split("[[item]]")[0] + '''
[[item]]
id = "second"
uses = ["FAILING"]
[[item]]
id = "first"
[[item.test]]
name = "failing"
script = "runner.py"
args = ["wave"]
'''
        for label, selected in (("borrow", "second"), ("owner", "first")):
            self.directory = self.root / label
            status, _, error = self.run_plan(plan, "--item", selected)
            self.assertEqual(status, 1, error)
            self.assertEqual(len((self.directory / "results.jsonl").read_bytes().splitlines()), 1)
            self.assertEqual((self.directory / "junit.xml").read_text().count("<testcase "), 1)
            summary = (self.directory / "summary.md").read_text(encoding="utf-8")
            self.assertIn("| first | fail |", summary)
            self.assertIn("| second | fail |", summary)
            self.assertIn("first / failing", summary)
            self.assertEqual(self.invoke("report", self.directory)[0], 0)
            book = load_workbook(self.directory / "report.xlsx", read_only=True)
            try:
                self.assertIn(("second", "first", "failing", "fail"), [cells[:4] for cells in book["Shared tests"].values])
            finally:
                book.close()

    def test_shared_goal_uses_one_saved_observation_and_keeps_its_own_threshold(self):
        plan = COMBINED.split('[[item.test]]\nname = "failing"')[0].replace(', { goal = "fault" }', '') + '''
[[item]]
id = "second"
uses = ["working"]
coverage = { goals = [{ goal = "ready", hits = 3 }] }
[[item.test]]
name = "private"
script = "runner.py"
args = ["wave"]
'''
        status, _, error = self.run_plan(plan, "--coverage", "--item", "fifo")
        self.assertEqual(status, 1, error)
        data = self.saved()
        self.assertEqual(len(data["observations"]), 1)
        self.assertEqual([(goal["item"], goal["counted"], goal["evidence"]) for goal in data["goals"]],
                         [("fifo", 2, [1]), ("second", 2, [1])])
        summary = (self.directory / "summary.md").read_text(encoding="utf-8")
        self.assertIn("| fifo | pass |", summary)
        self.assertIn("| second | fail |", summary)
        self.assertIn("private (not selected)", summary)
        self.assertEqual(self.invoke("report", self.directory)[0], 0)

    def test_credit_stays_with_primary_passes_and_collection_is_opt_in(self):
        status, _, error = self.run_plan(COMBINED, "--allow-known", "--allow-skipped")
        self.assertEqual(status, 0, error)
        self.assertFalse((self.directory / FILE).exists())
        self.directory = self.root / "with-coverage"
        status, _, error = self.run_plan(COMBINED, "--coverage", "--wave-rerun", "--allow-known", "--allow-skipped")
        self.assertEqual(status, 1, error)
        covered = self.saved()
        self.assertEqual({row["goal"]: (row["observed"], row["counted"], row["status"]) for row in covered["goals"]},
                         {"ready": (2, 2, "reached"), "fault": (2, 0, "not reached")})
        self.assertEqual([(row["test"], row["result"], row["diagnostic"]) for row in covered["observations"]],
                         [("working", "pass", False), ("failing", "fail", False), ("failing", "pass", True),
                          ("skipping", "not run", False)])
        junit = (self.directory / "junit.xml").read_text(encoding="utf-8")
        self.assertIn("testcase classname=\"fifo\" name=\"failing/unseeded/attempt-2\"", junit)
        self.assertIn("1 reached, 1 not reached, 0 not measured",
                      (self.directory / "summary.md").read_text(encoding="utf-8"))

    def test_manifest_scopes_and_regeneration_preserve_original_pass(self):
        status, _, error = self.run_plan(MAPPED, "--coverage", "--test", "selected")
        self.assertEqual(status, 1, error)
        result = self.saved()
        self.assertTrue(result["partial"])
        self.assertEqual({(r["configuration"], r["over"]): (r["counted"], r["status"]) for r in result["goals"]},
                         {(configuration, scope): verdict
                          for configuration, verdict in (("A", (1, "reached")), ("B", (0, "not reached")))
                          for scope in ("item", "test", "run")})
        row = next(row for row in result["observations"] if row["configuration"] == "B")
        self.assertEqual(row["observed"]["hit"], 1)
        self.assertNotIn("hit", row["counted"])
        self.assertIn("| fifo | fail |", (self.directory / "summary.md").read_text(encoding="utf-8"))
        self.assertEqual([json.loads(line)["class"]
                          for line in (self.directory / "results.jsonl").read_text().splitlines()], ["pass"])
        for log in self.directory.rglob("*.log"):
            log.unlink()
        result, _, error = self.invoke("report", self.directory)
        self.assertEqual(result, 0, error)
        book = load_workbook(self.directory / "report.xlsx", read_only=True)
        self.addCleanup(book.close)
        rows = list(book["Log coverage goals"].values)
        self.assertEqual(rows[1][:6], (6, 3, 3, 0, True, False))
        self.assertEqual(list(book["Regression references"].values)[1][3], "fail")
        self.assertEqual(list(book["Tests"].values)[1][2], "pass")

    def test_bad_manifest_or_missing_log_marks_a_required_scope_unmeasured(self):
        for fault in ("missing", "escape", "duplicate", "unreadable"):
            with self.subTest(fault=fault):
                self.directory = self.root / fault
                status, _, error = self.run_plan(MAPPED.replace('["manifest"]', f'["{fault}"]'),
                                                 "--coverage", "--test", "selected")
                self.assertEqual(status, 1, error)
                evidence = self.saved()
                self.assertTrue(any(row["errors"] for row in evidence["observations"]))
                self.assertIn("not measured", {row["status"] for row in evidence["goals"]})

    def test_coverage_plan_round_trip_and_invalid_pattern_before_launch(self):
        self.plan.write_text(MAPPED.replace('manifest = "cases.json"', 'manifest = "stdout"'), encoding="utf-8")
        workbook = self.root / "plan.xlsx"
        args = ("--config", self.config)
        status, _, error = self.invoke("plan", "export", self.plan, "--xlsx", workbook)
        self.assertEqual(status, 0, error)
        original, text, error = self.invoke("plan", "export", self.plan, "--json", *args)
        exported, reloaded, messages = self.invoke("plan", "export", workbook, "--json", *args)
        self.assertEqual((original, exported), (0, 0), error + messages)
        self.assertEqual(text, reloaded)
        self.assertTrue(workbook.is_file())
        csv = self.root / "plan.csv"
        csv.write_text('ID,Coverage goals,Test,Script,Log coverage\nfifo,hit; other,run,runner.py,stdout\n',
                       encoding="utf-8")
        (self.root / "about.csv").write_text("Field,Value\nname,CSV plan\n", encoding="utf-8")
        status, data, _ = self.invoke("plan", "export", csv, "--json", *args)
        self.assertEqual(status, 0)
        item = json.loads(data)["item"][0]
        self.assertEqual(item["coverage"]["goals"], "hit; other")
        self.assertEqual(item["test"][0]["log_coverage"], {"stdout": True})
        status, _, error = self.run_plan(MAPPED.replace(r"(\S+)", "[A-Z]+"), "--coverage")
        self.assertEqual(status, 2)
        self.assertIn("exactly one capture group", error)
        self.assertFalse(self.directory.exists())

    def test_symlink_escape_never_contributes_hits(self):
        self.plan.write_text(MAPPED, encoding="utf-8")
        attempt = self.root / "attempt"
        out = attempt / "out"
        out.mkdir(parents=True)
        target = self.root / "outside.log"
        target.write_text("GOAL:hit\n", encoding="utf-8")
        (out / "link.log").symlink_to(target)
        row = {"configuration": "A", "case": "sample", "kind": "functional", "result": "pass", "log": "link.log"}
        (out / "cases.json").write_text(json.dumps({"schema": MANIFEST_SCHEMA, "cases": [row]}), encoding="utf-8")
        plan = read_plan(self.plan, Problems())
        run = Run("fifo", "selected", None, 1, {"log_coverage": {"manifest": "cases.json"}}, (1, 0, 0),
                  directory=attempt, start=True, klass="pass")
        coverage = collect(plan.model, [run], self.root, {}, False, False)
        self.assertEqual({goal["status"] for goal in coverage["goals"]}, {"not measured"})
        self.assertEqual(coverage["observations"][0]["observed"], {})
        self.assertIn("outside", coverage["observations"][0]["errors"][0])

        loop = self.root / "loop"
        loop.mkdir()
        (loop / "out").symlink_to("out")
        run.directory = loop
        coverage = collect(plan.model, [run], self.root, {}, False, False)
        self.assertEqual({goal["status"] for goal in coverage["goals"]}, {"not measured"})
        self.assertTrue(coverage["observations"][0]["errors"])

    def test_direct_builds_keep_separate_counts_and_versions(self):
        self.plan.write_text(COMBINED, encoding="utf-8")
        plan = read_plan(self.plan, Problems())
        attempts = []
        for index, build in enumerate(("one", "one", "two")):
            directory = self.root / str(index)
            directory.mkdir()
            (directory / "output.log").write_text("COVER ready\n", encoding="utf-8")
            attempts.append(Run("fifo", "working", index, 1, {"build": build}, (1, 0, 0),
                                directory=directory, start=True, klass="pass",
                                build={"name": build, "simulator": "icarus"}))
        coverage = collect(plan.model, attempts, self.root, {"icarus": "fixture-version"}, False, True)
        self.assertTrue(coverage["interrupted"])
        reached = {row["configuration"]: (row["counted"], row["status"], row["version"])
                   for row in coverage["goals"] if row["goal"] == "ready"}
        self.assertEqual(reached, {"one": (2, "reached", "fixture-version"),
                                   "two": (1, "not reached", "fixture-version")})

    def test_required_pass_and_mismatched_saved_coverage_is_rejected(self):
        plan = COMBINED.replace(', { goal = "fault" }', "")
        status, _, error = self.run_plan(plan, "--coverage", "--test", "working")
        self.assertEqual(status, 0, error)
        evidence = self.saved()
        evidence["plan_digest"] = "wrong plan"
        (self.directory / FILE).write_text(json.dumps(evidence), encoding="utf-8")
        status, _, error = self.invoke("report", self.directory)
        self.assertEqual(status, 2)
        self.assertIn("plan digest", error)
        self.assertFalse((self.directory / "report.xlsx").exists())


if __name__ == "__main__":
    unittest.main()
