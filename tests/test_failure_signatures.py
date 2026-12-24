# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Failure groups retain verdicts and provenance across saved regressions."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.failure_signatures import GROUP_SHEET, add_sheet, describe, group_failures  # noqa: E402
from kirimasim_regress.report_workbook import FAILURE  # noqa: E402

PLAN = """
[plan]
name = "Triage fixture"
[defaults]
seed_arg = "--seed {seed}"
wave_arg = ["--wave"]
timeout = "10s"
[[item]]
id = "fifo"
[[item.test]]
name = "repeated"
script = "runner.py"
seeds = [1, 2]
[[item.test]]
name = "known"
script = "runner.py"
seeds = [3]
known_issue = "issue 9"
known_error = "^FATAL"
[[item.test]]
name = "distinct"
script = "runner.py"
seeds = [9]
"""
RULE = """
[triage]
signature_rules = [{pattern = "ticket=[A-Z]+", replacement = "ticket=<ticket>"}]
"""
RUNNER = """
import argparse
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument("--seed", type=int)
parser.add_argument("--wave", action="store_true")
args = parser.parse_args()
if args.wave:
    raise SystemExit(0)
if args.seed == 9:
    print("FATAL request polarity")
else:
    root = Path("location").read_text()
    ticket = ["ALPHA", "BETA", "ZETA"][args.seed - 1]
    print(f"FATAL {root}/design.sv:{10 + args.seed}: fifo.pipe[{args.seed}] at {3 * args.seed}ns "
          f"ticket={ticket} expected {args.seed} got 8")
raise SystemExit(1)
"""


class FailureSignatureTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.plan = self.root / "plan.toml"
        self.config = self.root / "config.toml"
        self.config.touch()
        (self.root / "runner.py").write_text(RUNNER, encoding="utf-8")

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = cli.main(list(map(str, args)))
        return code, out.getvalue(), err.getvalue()

    def run_plan(self, output, location, *flags):
        (self.root / "location").write_text(location, encoding="utf-8")
        code, _, error = self.invoke("run", self.plan, "--config", self.config, "--out", output, "-j", 4, *flags)
        self.assertEqual(code, 1, error)

    def test_saved_groups_name_the_regression_they_were_made_from(self):
        first, second, third = (self.root / name for name in ("first", "second", "third"))
        self.plan.write_text(PLAN, encoding="utf-8")
        self.run_plan(first, "/tmp/one")
        self.run_plan(second, "/tmp/two")
        self.plan.write_text(PLAN + RULE, encoding="utf-8")
        self.run_plan(third, "/tmp/two")
        # The start has a resolution of one second, so another plan can start in the same one.
        metadata = json.loads((third / "regression.json").read_bytes())
        metadata["start"] = json.loads((second / "regression.json").read_bytes())["start"]
        (third / "regression.json").write_text(json.dumps(metadata), encoding="utf-8")
        found = {}
        for directory in (first, second, third):
            status, out, error = self.invoke("triage", directory, "--json")
            self.assertEqual(status, 0, error)
            found[directory] = json.loads(out)["regression"]
            self.assertEqual(found[directory]["results_sha256"],
                             sha256((directory / "results.jsonl").read_bytes()).hexdigest())
            self.assertEqual(found[directory]["plan_digest"],
                             json.loads((directory / "regression.json").read_bytes())["plan"]["digest"])
        self.assertEqual(found[second]["start"], found[third]["start"])
        self.assertEqual(found[first]["plan_digest"], found[second]["plan_digest"])
        self.assertNotEqual(found[second]["plan_digest"], found[third]["plan_digest"])
        self.assertNotEqual(found[first]["results_sha256"], found[second]["results_sha256"])

        status, out, error = self.invoke("triage", second, "--earlier", first, "--json")
        self.assertEqual(status, 0, error)
        saved = json.loads(out)
        self.assertEqual((saved["schema"], saved["regression"], saved["earlier"]),
                         ("kirimasim-regress.triage/1", found[second], [found[first]]))
        for group in saved["groups"]:
            self.assertEqual(group["first_seen"]["directory"], str(first))
            self.assertFalse({"plan_digest", "results_sha256"} & group["first_seen"].keys())
        self.assertNotIn(found[second]["results_sha256"], self.invoke("triage", second)[1])

    def test_normalization_history_and_excel_report_keep_the_primary_failures(self):
        self.plan.write_text(PLAN, encoding="utf-8")
        earlier = self.root / "earlier"
        self.run_plan(earlier, "/tmp/old_tree")
        metadata = json.loads((earlier / "regression.json").read_bytes())
        metadata["start"] = "2026-12-01T00:00:00Z"
        (earlier / "regression.json").write_text(json.dumps(metadata), encoding="utf-8")
        result_file = earlier / "results.jsonl"
        old = [dict(json.loads(line), start="2026-12-01T00:00:02Z") for line in result_file.read_bytes().splitlines()]
        result_file.write_text("".join(json.dumps(row) + "\n" for row in old), encoding="utf-8")

        self.plan.write_text(PLAN + RULE, encoding="utf-8")
        workbook = self.root / "plan.xlsx"
        self.assertEqual(self.invoke("plan", "export", self.plan, "--xlsx", workbook)[0], 0)
        self.assertEqual(self.invoke("plan", "export", self.plan, "--json")[1],
                         self.invoke("plan", "export", workbook, "--json")[1])
        current = self.root / "current"
        self.run_plan(current, "/tmp/new_tree", "--wave-rerun")
        status, out, error = self.invoke("triage", current, "--earlier", earlier, "--json")
        self.assertEqual(status, 0, error)
        saved = json.loads(out)
        self.assertEqual(saved["schema"], "kirimasim-regress.triage/1")
        self.assertEqual([(row["class"], row["count"]) for row in saved["groups"]],
                         [("fail", 2), ("fail", 1), ("known failure", 1)])
        combined = saved["groups"][0]
        self.assertEqual(combined["signature"], "FATAL <path>:<number>: fifo.pipe[<index>] "
                         "at <time> ticket=<ticket> expected <number> got <number>")
        self.assertEqual(combined["first_seen"]["time"], "2026-12-01T00:00:02Z")
        self.assertEqual(combined["first_seen"]["directory"], str(earlier))
        self.assertIn("/tmp/new_tree/", combined["representative"]["message"])
        self.assertTrue((current / combined["representative"]["log"]).is_file())
        self.assertEqual(saved["groups"][2]["known_issue"], "issue 9")
        self.assertTrue(describe(saved)[0].startswith("3 failure groups in "))
        self.assertTrue(describe({**saved, "groups": saved["groups"][:1]})[0].startswith("1 failure group in "))
        for directory in (earlier, current):
            status, _, error = self.invoke("report", directory)
            self.assertEqual(status, 0, error)
            with (directory / "report.xlsx").open("rb") as report_file:
                report = load_workbook(report_file, read_only=True)
                try:
                    self.assertIn(GROUP_SHEET, report.sheetnames)
                    self.assertIn(FAILURE, report.sheetnames)
                    if directory == current:
                        self.assertEqual(report[GROUP_SHEET]["A2"].value, combined["id"])
                        self.assertEqual(report[GROUP_SHEET]["F2"].value, 2)
                finally:
                    report.close()

    def test_build_is_counted_once_and_timeout_remains_distinct(self):
        base = {"item": "i", "seed": None, "attempt": 1, "known": False, "wave": False,
                "start": None, "first_error": "connection lost", "class": "error"}
        build = dict(base, kind="build", test="top", reason="compiler error", directory="builds/top")
        dependent = dict(base, kind="test", test="child", reason="build compiler error", directory=None)
        timeout = dict(base, kind="test", test="another", reason="time limit 1m", directory="runs/another",
                       **{"class": "timeout"})
        groups = group_failures({}, [build, dependent, timeout], {"directory": "old", "start": None})
        self.assertEqual([(group["kind"], group["class"], group["count"]) for group in groups],
                         [("build", "error", 1), ("test", "timeout", 1)])
        self.assertIn(f"{GROUP_SHEET} 2", add_sheet({}, groups, [GROUP_SHEET.casefold()]))


if __name__ == "__main__":
    unittest.main()
