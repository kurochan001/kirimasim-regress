# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of M1b: running a regression (docs/notes/m1b-proposal.md), with small runner scripts.

    python3 -m unittest discover -s tests

Save the two regression directories under a fresh path for the L2 JUnit check:

    KIRIMASIM_REGRESS_JUNIT_ARTIFACTS=l2-junit python3 -m unittest discover \
        -s tests -p test_run.py -k test_the_junit_check_at_one_and_four_places
"""

import errno
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.report_workbook import REFERENCES  # noqa: E402
from kirimasim_regress.run.processes import send  # noqa: E402
from kirimasim_regress.run.regression import derive_seed  # noqa: E402

SCRIPTS = {
    # Passes, or fails for --fail-seed unless --wave is given; writes its arguments and a JUnit file.
    "check.py": """
        import argparse, json, pathlib, sys
        p = argparse.ArgumentParser()
        p.add_argument("--out"); p.add_argument("--seed", type=int); p.add_argument("--wave", action="store_true")
        p.add_argument("--fail-seed", type=int, default=-1); p.add_argument("--sleep", type=float, default=0)
        a, rest = p.parse_known_args()
        import time; time.sleep(a.sleep)
        out = pathlib.Path(a.out); out.mkdir()
        (out / "args.json").write_text(json.dumps(sys.argv[1:]))
        ok = a.seed != a.fail_seed or a.wave
        case = '<testcase name="c"/>' if ok else '<testcase name="c"><failure message="seed failed"/></testcase>'
        (out / "junit.xml").write_text("<testsuite>" + case + "</testsuite>")
        print("checked", a.seed)
        sys.exit(0 if ok else 1)
    """,
    # Hangs; its stop handler starts a child in a new session, records it and exits. The child inherits
    # the ignored SIGINT disposition.
    "stray.py": """
        import os, signal, subprocess, sys, time, pathlib
        if sys.argv[1] == "child":
            time.sleep(120)
            sys.exit()
        def handler(signum, frame):
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            child = subprocess.Popen([sys.executable, __file__, "child"], start_new_session=True)
            pathlib.Path(sys.argv[1]).write_text(str(child.pid))
            os._exit(0)
        signal.signal(signal.SIGINT, handler)
        print("hanging", flush=True)
        time.sleep(120)
    """,
    # Writes without end.
    "chatter.py": """
        import sys
        while True:
            sys.stdout.write("x" * 1000 + "\\n"); sys.stdout.flush()
    """,
}

PLAN = """\
[plan]
name = "run tests"

[defaults]
timeout = "30s"
out_arg = "--out"
junit = "junit.xml"
seed_arg = "--seed={seed}"
wave_arg = ["--wave"]

[[item]]
id = "FIFO-001"

  [[item.test]]
  name = "fifo_order"
  script = "scripts/check.py"
  args = ["--fail-seed", "2"]
  seeds = [1, 2]
"""


def alive(pid):
    """Whether a process still runs. A zombie has ended, and stays only until its parent or PID 1 asks for its status."""
    if sys.platform.startswith("linux"):
        try:
            state = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace").rpartition(")")[2].split()[0]
        except (FileNotFoundError, ProcessLookupError):
            return False
    else:
        state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and state[0] not in "ZX"


class RunTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name).resolve()
        (self.root / ".git").mkdir()
        (self.root / "scripts").mkdir()
        for name, text in SCRIPTS.items():
            (self.root / "scripts" / name).write_text(textwrap.dedent(text), encoding="utf-8")
        (self.root / "kirimasim-regress.toml").write_text('[run]\ngrace = "1s"\n', encoding="utf-8")
        self.environment = os.environ.pop("KIRIMASIM_REGRESS_CONFIG", None)

    def tearDown(self):
        if self.environment is not None:
            os.environ["KIRIMASIM_REGRESS_CONFIG"] = self.environment
        self.directory.cleanup()

    def plan(self, text):
        path = self.root / "plan.toml"
        path.write_text(text, encoding="utf-8")
        return path

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()

    def results(self, out):
        return [json.loads(line) for line in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_queue_runner_in_the_guide_records_both_verdicts(self):
        example = ROOT / "examples" / "runner-script"
        plan = self.plan((example / "plan.toml").read_text(encoding="utf-8"))
        (self.root / "check.py").write_bytes((example / "check.py").read_bytes())
        code, _, error = self.run_cli("plan", "validate", plan)
        self.assertEqual(code, 0, error)
        out = self.root / "out"
        code, _, error = self.run_cli("run", plan, "--out", out, "-j", 1)
        self.assertEqual(code, 1, error)
        rows = self.results(out)
        self.assertEqual([(r["seed"], r["exit_code"], r["class"]) for r in rows], [(7, 0, "pass"), (8, 1, "fail")])
        self.assertEqual(rows[1]["first_error"], "ERROR: burst of 8 exceeds 7 free slots")
        self.assertEqual(self.run_cli("triage", out, "--json")[0], 0)

    def test_a_command_setting_cannot_register_a_new_simulator(self):
        from kirimasim_regress.run.adapters import adapter_for

        command = self.root / "check.py"
        command.write_text("#!/usr/bin/env python3\nfrom pathlib import Path\n"
                           "Path(__file__).with_name('started').touch()\n", encoding="utf-8")
        command.chmod(0o700)
        config = self.root / "config.toml"
        config.write_text('[simulator.example_tool]\ncommand = ' + json.dumps(str(command)) + "\n", encoding="utf-8")
        for name in ("kirimasim", "icarus"):
            self.assertEqual(adapter_for(name, {}).name, name)
        plan = self.plan("""[plan]
name = "Adapter selector"
[[build]]
name = "probe"
simulator = "example_tool"
[[item]]
id = "SELECT"
[[item.test]]
name = "select"
build = "probe"
timeout = "10s"
""")
        out = self.root / "unknown"
        self.assertEqual(self.run_cli("plan", "validate", plan)[0], 0)
        code, _, error = self.run_cli("run", plan, "--out", out, "--config", config)
        self.assertEqual(code, 1, error)
        row, = self.results(out)
        self.assertEqual((row["class"], row["exit_code"], row["command"]), ("error", None, []))
        self.assertIn("no adapter: example_tool", row["reason"])
        self.assertFalse((self.root / "started").exists())

    def test_the_junit_check_at_one_and_four_places(self):
        plan = self.plan(PLAN)
        artifacts = os.environ.get("KIRIMASIM_REGRESS_JUNIT_ARTIFACTS")
        for jobs in (1, 4):
            with self.subTest(jobs=jobs):
                out = self.root / f"out-{jobs}"
                code, stdout, _ = self.run_cli("run", plan, "--out", out, "-j", jobs, "--wave-rerun")
                if artifacts and out.is_dir():
                    shutil.copytree(out, Path(artifacts) / out.name)
                self.assertEqual(code, 1, stdout)
                cases = {case.get("name"): case for case in ET.parse(out / "junit.xml").getroot().iter("testcase")}
                self.assertEqual(sorted(cases), ["fifo_order/1/attempt-1", "fifo_order/2/attempt-1",
                                                 "fifo_order/2/attempt-2"])
                self.assertEqual([len(cases[name]) for name in sorted(cases)], [0, 1, 0])
                self.assertEqual(cases["fifo_order/2/attempt-1"][0].tag, "failure")
                rows = {f"{r['test']}/{r['seed']}/attempt-{r['attempt']}": r for r in self.results(out)}
                self.assertTrue(rows["fifo_order/2/attempt-2"]["wave"])
                self.assertIn("--wave", rows["fifo_order/2/attempt-2"]["command"])
                self.assertTrue((out / "runs/fifo_order/2/attempt-1/output.log").is_file())
                self.assertTrue((out / "runs/fifo_order/2/attempt-2/output.log").is_file())
                self.assertIn("| FIFO-001 | fail |", (out / "summary.md").read_text(encoding="utf-8"))
                self.assertIn("fail fifo_order/2/attempt-1: c: seed failed", stdout)
                self.assertIn("pass 2  fail 1  error 0  timeout 0", stdout)

    def test_a_launch_error_leaves_a_complete_regression_and_releases_its_place(self):
        blocked = self.root / "blocked.sh"
        blocked.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        blocked.chmod(0o644)
        (self.root / "good.py").write_text("print('ran')\n", encoding="utf-8")
        header = '[plan]\nname = "launch"\n[defaults]\ntimeout = "20s"\n'
        first = '[[item]]\nid = "A"\n[[item.test]]\nname = "blocked"\nscript = "blocked.sh"\n'
        second = '[[item]]\nid = "B"\n[[item.test]]\nname = "good"\nscript = "good.py"\n'
        for jobs, tests in ((1, first + second), (2, second + first)):
            with self.subTest(jobs=jobs):
                out = self.root / f"out-{jobs}"
                code, stdout, stderr = self.run_cli("run", self.plan(header + tests), "--out", out, "-j", jobs)
                self.assertEqual(code, 1, stderr)
                self.assertIn("pass 1  fail 0  error 1", stdout)
                self.assertTrue(json.loads((out / "regression.json").read_text(encoding="utf-8"))["finished"])
                results = self.results(out)
                self.assertEqual(len(results), 2)
                rows = {r["test"]: r for r in results}
                self.assertEqual(rows["good"]["class"], "pass")
                error = rows["blocked"]
                self.assertEqual(error["class"], "error")
                self.assertIsNone(error["exit_code"])
                self.assertEqual(error["command"], [str(blocked)])
                self.assertIn("blocked.sh", error["first_error"])
                self.assertIn(os.strerror(errno.EACCES), error["first_error"])
                log = out / error["directory"] / "output.log"
                self.assertIn(error["first_error"], log.read_text(encoding="utf-8"))
                summary = (out / "summary.md").read_text(encoding="utf-8")
                self.assertIn("| A | error |", summary)
                self.assertIn("| B | pass |", summary)
                suite = ET.parse(out / "junit.xml").getroot()
                self.assertEqual((suite.get("tests"), suite.get("errors"), suite.get("failures")), ("2", "1", "0"))
                self.assertIn("blocked.sh", suite.findtext("testcase/error"))
                self.assertEqual(self.run_cli("report", out)[0], 0)
                book = openpyxl.load_workbook(out / "report.xlsx", read_only=True)
                self.addCleanup(book.close)
                self.assertEqual({row[0]: row[2] for row in list(book["Tests"].values)[1:]},
                                 {"A": "error", "B": "pass"})

    def test_a_missing_interpreter_and_an_exit_of_one_give_different_verdicts(self):
        script = self.root / "missing.sh"
        script.write_text("#!/no/such/interpreter\n", encoding="utf-8")
        script.chmod(0o755)
        (self.root / "fail.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
        plan = self.plan("""
[plan]
name = "interpreter"
[defaults]
timeout = "20s"
[[item]]
id = "A"
[[item.test]]
name = "missing"
script = "missing.sh"
[[item.test]]
name = "failed"
script = "fail.py"
""")
        out = self.root / "out"
        self.assertEqual(self.run_cli("run", plan, "--out", out, "--wave-rerun")[0], 1)
        results = self.results(out)
        self.assertCountEqual([(r["test"], r["attempt"], r["class"]) for r in results],
                              [("missing", 1, "error"), ("missing", 2, "error"),
                               ("failed", 1, "fail"), ("failed", 2, "fail")])
        rows = {r["test"]: r for r in results if r["attempt"] == 1}
        self.assertEqual((rows["missing"]["class"], rows["missing"]["exit_code"]), ("error", None))
        self.assertIn(os.strerror(errno.ENOENT), rows["missing"]["first_error"])
        self.assertEqual((rows["failed"]["class"], rows["failed"]["exit_code"]), ("fail", 1))

    def test_runner_error_pattern_selects_a_diagnostic_and_preserves_fallbacks(self):
        script = self.root / "scripts" / "messages.py"
        script.write_text(textwrap.dedent('''
            import argparse
            from pathlib import Path
            p = argparse.ArgumentParser()
            p.add_argument("--out", type=Path)
            p.add_argument("--write-junit", action="store_true")
            args = p.parse_args()
            if args.write_junit:
                args.out.mkdir()
                (args.out / "junit.xml").write_text(
                    '<testsuite><testcase name="case"><failure message="JUnit failure"/></testcase></testsuite>')
            print("REASON first")
            print("REASON second")
            print("0/1 tests match")
            raise SystemExit(7)
        '''), encoding="utf-8")
        text = '''
[plan]
name = "runner failure labels"
[defaults]
timeout = "15s"
out_arg = "--out"
first_error_pattern = "^REASON "
[[item]]
id = "failures"
[[item.test]]
name = "selected"
script = "scripts/messages.py"
args = ["--write-junit"]
junit = "junit.xml"
known_issue = "issue-12"
known_error = "^REASON first$"
[[item.test]]
name = "unmatched-junit"
script = "scripts/messages.py"
args = ["--write-junit"]
junit = "junit.xml"
first_error_pattern = "^different line$"
[[item.test]]
name = "unmatched-log"
script = "scripts/messages.py"
first_error_pattern = "^different line$"
'''
        out = self.root / "out"
        code, stdout, err = self.run_cli("run", self.plan(text), "--out", out)
        self.assertEqual(code, 1, stdout + err)
        results = {row["test"]: row for row in self.results(out)}
        self.assertEqual({name: (row["class"], row["exit_code"], row["first_error"]) for name, row in results.items()},
                         {"selected": ("fail", 7, "REASON first"),
                          "unmatched-junit": ("fail", 7, "case: JUnit failure"),
                          "unmatched-log": ("fail", 7, "0/1 tests match")})
        self.assertTrue(results["selected"]["known"])
        code, stdout, err = self.run_cli("triage", out, "--json")
        self.assertEqual(code, 0, err)
        self.assertIn("REASON first", [group["signature"] for group in json.loads(stdout)["groups"]])

        code, stdout, err = self.run_cli("plan", "validate", self.plan(text.replace('"^REASON "', '"["')))
        self.assertEqual(code, 2)
        self.assertIn("first_error_pattern", stdout + err)

    def test_a_runner_tells_an_error_and_a_failed_build_from_a_failed_test(self):
        script = self.root / "scripts" / "ends.py"
        script.write_text("import sys\nfor line in sys.argv[2:]:\n    print(line)\nsys.exit(int(sys.argv[1]))\n",
                          encoding="utf-8")
        cases = {
            "tool": (["3", "starting", "not run: no library", ""], ("error", "exit code 3", "not run: no library")),
            "build": (["4", "the build tb failed", "tb.sv:3: error: expected ';'"],
                      ("fail", "build", "tb.sv:3: error: expected ';'")),
            "test": (["1", "one mismatch"], ("fail", "exit code 1", "one mismatch")),
            "silent": (["3"], ("error", "exit code 3", "the JUnit file junit.xml was not written")),
            "no-evidence": (["0", "done"], ("error", "junit missing", "the JUnit file junit.xml was not written")),
        }
        tests = "".join(f'[[item.test]]\nname = "{name}"\nscript = "scripts/ends.py"\nargs = {json.dumps(args)}\n'
                        for name, (args, _) in cases.items())
        fields = "error_exit_codes = [3]\nbuild_exit_codes = [4]\n"
        text = f'[plan]\nname = "ends"\n[defaults]\ntimeout = "15s"\njunit = "junit.xml"\n{fields}' \
               f'[[item]]\nid = "ends"\n{tests}'
        code, stdout, err = self.run_cli("run", self.plan(text), "--out", self.root / "out")
        self.assertEqual(code, 1, stdout + err)
        found = {row["test"]: (row["class"], row["reason"], row["first_error"]) for row in self.results(self.root / "out")}
        self.assertEqual(found, {name: expected for name, (_, expected) in cases.items()})

        # Without the fields the classes stay as they were.
        code, stdout, err = self.run_cli("run", self.plan(text.replace(fields, "")), "--out", self.root / "plain")
        self.assertEqual(code, 1, stdout + err)
        found = {row["test"]: (row["class"], row["reason"]) for row in self.results(self.root / "plain")}
        self.assertEqual(found, {"tool": ("fail", "exit code 3"), "build": ("fail", "exit code 4"),
                                 "test": ("fail", "exit code 1"), "silent": ("fail", "exit code 3"),
                                 "no-evidence": ("error", "junit missing")})

    def test_decimal_measurements_judge_the_attempt_and_survive_report_regeneration(self):
        from openpyxl import load_workbook

        script = self.root / "scripts" / "measure.py"
        script.write_text(textwrap.dedent('''
            import argparse
            import json
            from pathlib import Path
            parser = argparse.ArgumentParser()
            parser.add_argument("--out", type=Path)
            parser.add_argument("value")
            parser.add_argument("unit")
            parser.add_argument("exit", type=int)
            args = parser.parse_args()
            args.out.mkdir()
            if args.value != "absent":
                (args.out / "values.json").write_text(json.dumps({
                    "schema": "kirimasim-regress.measurements/1",
                    "values": [{"name": "gain", "unit": args.unit, "value": args.value}],
                }))
            if args.exit:
                print("runner failed independently")
            raise SystemExit(args.exit)
        '''), encoding="utf-8")
        edge = "1.00000000000000000000000000001"
        outside = "1.00000000000000000000000000002"
        tolerance = {"name": "gain", "unit": "1", "target": "1", "tolerance": "1e-29"}
        exact = {"name": "gain", "unit": "1", "min": edge, "max": edge}
        cases = {
            "boundary": (edge, "1", 0, tolerance, "pass"),
            "exact": (edge, "1", 0, exact, "pass"),
            "too-high": (outside, "1", 0, tolerance, "fail"),
            "wrong-unit": (edge, "V", 0, tolerance, "error"),
            "absent": ("absent", "1", 0, tolerance, "error"),
            "nonfinite": ("NaN", "1", 0, tolerance, "error"),
            "runner-fails": (outside, "1", 7, tolerance, "fail"),
            "observe": (outside, "1", 0, None, "pass"),
        }
        tests = [{"name": name, "script": "scripts/measure.py", "args": [value, unit, str(exit_code)],
                  "measurements": {"manifest": "values.json", "rules": [rule] if rule else []}}
                 for name, (value, unit, exit_code, rule, _) in cases.items()]
        plan = self.root / "measurements.json"
        plan.write_text(json.dumps({"plan": {"name": "gain"}, "defaults": {"out_arg": "--out", "timeout": "15s"},
                                    "item": [{"id": "numeric", "test": tests}]}), encoding="utf-8")
        out = self.root / "out"
        code, stdout, error = self.run_cli("run", plan, "--out", out, "-j", 2)
        self.assertEqual(code, 1, stdout + error)
        results = {row["test"]: row for row in self.results(out)}
        self.assertEqual({name: row["class"] for name, row in results.items()},
                         {name: definition[-1] for name, definition in cases.items()})
        self.assertEqual(results["runner-fails"]["first_error"], "runner failed independently")
        self.assertEqual(results["runner-fails"]["measurements"]["observations"][0]["status"], "fail")
        self.assertEqual(results["observe"]["measurements"]["observations"][0]["status"], "observed")
        junit = ET.parse(out / "junit.xml").getroot()
        self.assertEqual((junit.get("tests"), junit.get("failures"), junit.get("errors")), ("8", "2", "3"))

        manifest = out / results["boundary"]["directory"] / "out" / "values.json"
        manifest.rename(manifest.with_suffix(".unused"))
        code, _, error = self.run_cli("report", out)
        self.assertEqual(code, 0, error)
        with (out / "report.xlsx").open("rb") as stream:
            workbook = load_workbook(stream, read_only=True)
            headings, *rows = workbook["Measurements"].values
            by_test = {row[1]: dict(zip(headings, row)) for row in rows}
            self.assertEqual(by_test["boundary"]["Value"], edge)
            self.assertEqual(by_test["boundary"]["Status"], "pass")
            self.assertEqual(by_test["wrong-unit"]["Expected unit"], "1")
            self.assertEqual(by_test["wrong-unit"]["Unit"], "V")
            self.assertIn("missing file", by_test["absent"]["Detail"])
            workbook.close()

    def test_formal_checks_judge_the_attempt_and_survive_report_regeneration(self):
        from openpyxl import load_workbook

        script = self.root / "scripts" / "prove.py"
        script.write_text(textwrap.dedent('''
            import argparse
            import json
            from pathlib import Path
            parser = argparse.ArgumentParser()
            parser.add_argument("--out", type=Path)
            parser.add_argument("status")
            parser.add_argument("depth")
            parser.add_argument("trace", choices=("none", "write", "absent"))
            parser.add_argument("schema", choices=("ok", "bad"))
            parser.add_argument("exit", type=int)
            args = parser.parse_args()
            args.out.mkdir()
            check = {"name": "task/ap_data", "kind": "assert", "mode": "bmc", "status": args.status,
                     "engine": "smtbmc z3", "seconds": 1.5}
            if args.depth != "-":
                check["depth"] = int(args.depth)
            if args.trace != "none":
                check["trace"] = "task/engine_0/trace.vcd"
                check["replay"] = ["iverilog", "-o", "replay", "task/engine_0/trace_tb.v"]
            if args.trace == "write":
                (args.out / "task" / "engine_0").mkdir(parents=True)
                (args.out / "task" / "engine_0" / "trace.vcd").write_text("$enddefinitions $end\\n")
            manifest = {"schema": "kirimasim-regress.formal/1" if args.schema == "ok" else "other/1",
                        "tools": [{"name": "sby", "version": "test"}], "checks": [check]}
            (args.out / "formal.json").write_text(json.dumps(manifest))
            if args.exit:
                print("runner failed independently")
            raise SystemExit(args.exit)
        '''), encoding="utf-8")
        proven = {"check": "task/ap_data", "expect": ["proven"]}
        bounded = {"check": "task/ap_data", "expect": ["proven", "bounded"], "min_depth": 10}
        violated = {"check": "task/ap_data", "expect": ["violated"]}
        cases = {
            "proven": (["proven", "-", "none", "ok", "0"], [proven], "pass"),
            "deep-enough": (["bounded", "12", "none", "ok", "0"], [bounded], "pass"),
            "too-shallow": (["bounded", "5", "none", "ok", "0"], [bounded], "fail"),
            "no-depth": (["bounded", "-", "none", "ok", "0"], [bounded], "error"),
            "unknown": (["unknown", "-", "none", "ok", "0"], [proven], "fail"),
            "violated": (["violated", "3", "write", "ok", "0"], [violated], "pass"),
            "trace-absent": (["violated", "3", "absent", "ok", "0"], [violated], "error"),
            "missing-check": (["proven", "-", "none", "ok", "0"], [{"check": "other", "expect": ["proven"]}], "error"),
            "bad-schema": (["proven", "-", "none", "bad", "0"], [proven], "error"),
            "runner-fails": (["proven", "-", "none", "ok", "7"], [proven], "fail"),
            "observe": (["unknown", "-", "none", "ok", "0"], [], "pass"),
        }
        tests = [{"name": name, "script": "scripts/prove.py", "args": args,
                  "formal": {"manifest": "formal.json", "rules": rules}}
                 for name, (args, rules, _) in cases.items()]
        plan = self.root / "formal.json"
        plan.write_text(json.dumps({"plan": {"name": "proofs"}, "defaults": {"out_arg": "--out", "timeout": "15s"},
                                    "item": [{"id": "formal", "test": tests}]}), encoding="utf-8")
        out = self.root / "out"
        code, stdout, error = self.run_cli("run", plan, "--out", out, "-j", 2)
        self.assertEqual(code, 1, stdout + error)
        results = {row["test"]: row for row in self.results(out)}
        self.assertEqual({name: row["class"] for name, row in results.items()},
                         {name: definition[-1] for name, definition in cases.items()})
        self.assertEqual(results["runner-fails"]["first_error"], "runner failed independently")
        self.assertEqual(results["runner-fails"]["formal"]["observations"][0]["verdict"], "pass")
        self.assertEqual(results["observe"]["formal"]["observations"][0]["verdict"], "observed")
        self.assertIn("below min_depth 10", results["too-shallow"]["first_error"])
        self.assertIn("no such check", results["missing-check"]["first_error"])
        self.assertIn("missing file", results["trace-absent"]["first_error"])
        junit = ET.parse(out / "junit.xml").getroot()
        self.assertEqual((junit.get("tests"), junit.get("failures"), junit.get("errors")), ("11", "3", "4"))
        case = junit.find("testcase[@name='proven/unseeded/attempt-1']")
        self.assertEqual(case.find("properties/property").attrib,
                         {"name": "formal:task/ap_data", "value": "pass: proven"})

        manifest = out / results["violated"]["directory"] / "out" / "formal.json"
        manifest.rename(manifest.with_suffix(".unused"))
        code, _, error = self.run_cli("report", out)
        self.assertEqual(code, 0, error)
        with (out / "report.xlsx").open("rb") as stream:
            workbook = load_workbook(stream, read_only=True)
            headings, *rows = workbook["Formal"].values
            by_test = {row[1]: dict(zip(headings, row)) for row in rows}
            self.assertEqual(by_test["violated"]["Status"], "violated")
            self.assertEqual(by_test["violated"]["Verdict"], "pass")
            self.assertTrue(by_test["violated"]["Trace"].endswith("/out/task/engine_0/trace.vcd"))
            self.assertEqual(by_test["violated"]["Replay"], "iverilog -o replay task/engine_0/trace_tb.v")
            self.assertEqual(by_test["deep-enough"]["Depth"], 12)
            self.assertEqual(by_test["deep-enough"]["Min depth"], 10)
            self.assertEqual(by_test["deep-enough"]["Expected"], "proven, bounded")
            self.assertEqual(by_test["proven"]["Tools"], "sby test")
            self.assertEqual(by_test["bad-schema"]["Verdict"], "error")
            self.assertIn("kirimasim-regress.formal/1", by_test["bad-schema"]["Detail"])
            self.assertEqual(by_test["observe"]["Verdict"], "observed")
            workbook.close()

    def test_a_timeout_ends_a_stray_child_while_a_parallel_job_passes(self):
        pids = self.root / "child.pid"
        plan = self.plan(PLAN.replace('seeds = [1, 2]', 'seeds = [1]\n  args = ["--sleep", "3"]').replace(
            'args = ["--fail-seed", "2"]\n', "") + f"""
  [[item.test]]
  name = "hang"
  script = "scripts/stray.py"
  args = ["{pids}"]
  timeout = "2s"
  junit = "none.xml"
""")
        out = self.root / "out"
        code, stdout, _ = self.run_cli("run", plan, "--out", out, "-j", 2)
        rows = {r["test"]: r for r in self.results(out)}
        self.assertEqual((rows["hang"]["class"], rows["fifo_order"]["class"]), ("timeout", "pass"), stdout)
        self.assertEqual(code, 1)
        self.assertIn("pass 1  fail 0  error 0  timeout 1", stdout)
        self.assertTrue(pids.exists(), "the stop handler did not start its child")
        self.assertFalse(alive(int(pids.read_text())), "the child in a new session outlived its job")

    def test_a_hidden_child_cannot_give_a_clean_exit_or_release_a_place(self):
        # A system program on macOS may keep the mark without showing it to ps.
        # Force that case even on macOS versions where ps shows the environment.
        (self.root / "scripts" / "orphan.py").write_text(textwrap.dedent("""
            import pathlib, signal, subprocess, sys, time
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            assert sys.stdin.buffer.read(1) == b""
            mode = sys.argv[1]
            session = mode in ("session", "redirect", "stop", "interrupt")
            log = None if mode == "session" else subprocess.DEVNULL
            env = {} if sys.platform == "darwin" else None
            child = subprocess.Popen(["/bin/sleep", "25"], env=env, start_new_session=session, stdout=log, stderr=log)
            pathlib.Path("child.pid").write_text(str(child.pid))
            if mode in ("wait", "stop", "interrupt"):
                signal.signal(signal.SIGINT, signal.SIG_DFL)
                time.sleep(25)
        """), encoding="utf-8")
        (self.root / "scripts" / "later.py").write_text("print(123)\n", encoding="utf-8")
        other = subprocess.Popen(["/bin/sleep", "90"], start_new_session=True, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(other.wait, timeout=5)
        self.addCleanup(other.kill)
        for mode in ("exit", "wait", "session", "redirect", "stop", "interrupt"):
            with self.subTest(mode=mode):
                plan = self.plan(f"""
[plan]
name = "cleanup"
[[item]]
id = "JOB"
[[item.test]]
name = "parent"
script = "scripts/orphan.py"
args = ["{mode}"]
timeout = "2s"
[[item.test]]
name = "later"
script = "scripts/later.py"
timeout = "10s"
""")
                out = self.root / mode
                pids = self.root / "child.pid"
                try:
                    args = ["run", str(plan), "--out", str(out), "-j", "1"]
                    if mode == "interrupt":
                        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
                        with subprocess.Popen([sys.executable, "-m", "kirimasim_regress", *args], cwd=self.root,
                                              env=env, stdout=subprocess.DEVNULL) as tool:
                            for _ in range(120):
                                if pids.is_file() and pids.stat().st_size:
                                    break
                                time.sleep(0.02)
                            tool.send_signal(signal.SIGINT)
                            code = tool.wait(timeout=20)
                        self.assertEqual(code, 130)
                    else:
                        code, _, _ = self.run_cli(*args)
                    self.assertIsNone(other.poll(), "cleanup hit an unrelated session")
                    pid = int(pids.read_text())
                    record = json.loads((out / "regression.json").read_text(encoding="utf-8"))
                    rows = self.results(out)
                    if sys.platform == "darwin":
                        self.assertTrue(alive(pid))
                        self.assertEqual(code, 130 if mode == "interrupt" else 1)
                        self.assertTrue(record["cleanup_error"])
                        self.assertFalse(record["finished"])
                        why = "interrupted" if mode == "interrupt" else "cleanup error"
                        self.assertEqual((rows[-1]["test"], rows[-1]["reason"]), ("later", why))
                    else:
                        self.assertFalse(alive(pid))
                        self.assertFalse(record["cleanup_error"])
                        if mode == "interrupt":
                            self.assertEqual(rows[-1]["reason"], "interrupted")
                        else:
                            self.assertEqual((rows[-1]["test"], rows[-1]["class"]), ("later", "pass"))
                finally:
                    if pids.exists():
                        pid = int(pids.read_text())
                        if alive(pid):
                            os.kill(pid, signal.SIGKILL)
                        pids.unlink()

    def test_a_zombie_counts_as_an_ended_process(self):
        process = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
        try:
            self.assertTrue(alive(process.pid))
            process.stdin.write(b"\n")
            process.stdin.close()
            deadline = time.monotonic() + 15
            while alive(process.pid) and time.monotonic() < deadline:
                time.sleep(0.05)
            os.kill(process.pid, 0)  # nobody has asked for its status, so its number is still taken
            self.assertFalse(alive(process.pid))
        finally:
            process.kill()
            process.wait(timeout=15)

    def test_stop_signals_group_members_once_and_also_signals_escaped_children(self):
        with (patch("os.getpgid", side_effect=[10, 10, 30]), patch("os.killpg") as kill_group,
              patch("os.kill") as kill):
            send([10, 20, 30], 10, signal.SIGINT)
        kill_group.assert_called_once_with(10, signal.SIGINT)
        kill.assert_called_once_with(30, signal.SIGINT)

    def test_an_interrupt_and_sigterm_end_every_job_and_exit_with_130(self):
        for sig in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(signal=sig.name):
                pids = self.root / f"child-{sig.name}.pid"
                plan = self.plan(f"""
[plan]
name = "interrupt"

[[item]]
id = "HANG"

  [[item.test]]
  name = "hang"
  script = "scripts/stray.py"
  args = ["{pids}"]
  timeout = "60s"

  [[item.test]]
  name = "later"
  script = "scripts/stray.py"
  args = ["{pids}.later"]
  timeout = "60s"
""")
                out = self.root / f"out-{sig.name}"
                env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
                tool = subprocess.Popen([sys.executable, "-m", "kirimasim_regress", "run", str(plan), "--out",
                                         str(out), "-j", "1"], env=env, cwd=self.root, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, text=True)
                log = out / "runs/hang/unseeded/attempt-1/output.log"
                for _ in range(200):
                    if log.is_file() and log.stat().st_size:
                        break
                    time.sleep(0.05)
                tool.send_signal(sig)
                stdout, stderr = tool.communicate(timeout=30)
                self.assertEqual(tool.returncode, 130, stdout + stderr)
                record = json.loads((out / "regression.json").read_text(encoding="utf-8"))
                self.assertTrue(record["interrupted"])
                self.assertEqual({r["test"]: (r["class"], r["reason"]) for r in self.results(out)},
                                 {"hang": ("not run", "interrupted"), "later": ("not run", "interrupted")})
                self.assertTrue(pids.exists(), "the stop handler did not start its child")
                self.assertFalse(alive(int(pids.read_text())), "the child outlived the interrupt")

    def test_the_totals_of_junit_count_its_elements(self):
        (self.root / "scripts/end.py").write_text(
            "import sys, time\nif sys.argv[1] == 'hang':\n    time.sleep(60)\nsys.exit(int(sys.argv[1]))\n",
            encoding="utf-8")
        tests = "".join(f"""
  [[item.test]]
  name = "{name}"
  script = "scripts/end.py"
  args = ["{argument}"]
  timeout = "{limit}"
  {extra}
""" for name, argument, limit, extra in (
            ("good", "0", "15s", ""), ("bad", "1", "15s", ""), ("hang", "hang", "1s", ""),
            ("known", "1", "15s", 'known_issue = "#12"'), ("no-junit", "0", "15s", 'junit = "junit.xml"'),
            ("skipped", "0", "15s", 'skip = "no licence"')))
        plan = self.plan(f'[plan]\nname = "totals"\n[defaults]\nout_arg = ""\n\n[[item]]\nid = "ALL"\n{tests}')
        for options, expected in ((), ("6", "3", "1", "1")), (("--allow-known",), ("6", "2", "1", "2")):
            with self.subTest(options=options):
                out = self.root / f"out{len(options)}"
                self.run_cli("run", plan, "--out", out, "-j", 2, *options)
                suite = ET.parse(out / "junit.xml").getroot()
                totals = tuple(suite.get(name) for name in ("tests", "failures", "errors", "skipped"))
                elements = tuple(str(len(suite.findall(path))) for path in
                                 ("testcase", "testcase/failure", "testcase/error", "testcase/skipped"))
                self.assertEqual((totals, elements), (expected, expected))

    def test_the_summary_and_the_report_name_unselected_items_alike(self):
        plan = self.plan(PLAN.replace("seeds = [1, 2]", "seeds = [1]") + """
[[item]]
id = "FIFO-002"
refs = ["2.1"]

  [[item.test]]
  name = "left_out"
  script = "scripts/check.py"

[[item]]
id = "FIFO-003"
""")
        out = self.root / "out"
        code, stdout, error = self.run_cli("run", plan, "--out", out, "--test", "fifo_order")
        self.assertEqual(code, 0, stdout + error)
        summary = (out / "summary.md").read_text(encoding="utf-8")
        verdicts = {"FIFO-001": "pass", "FIFO-002": "not selected", "FIFO-003": "not run"}
        for item, verdict in verdicts.items():
            self.assertIn(f"| {item} | {verdict} |", summary)
        self.assertEqual(self.run_cli("report", out)[0], 0)
        book = openpyxl.load_workbook(out / "report.xlsx", read_only=True)
        self.addCleanup(book.close)
        rows = [row[:4] for row in book[REFERENCES].iter_rows(min_row=2, values_only=True)]
        self.assertEqual({item: result for _, item, _, result in rows}, verdicts)

    def test_settings_files_and_parameters_reach_the_test(self):
        (self.root / "regs").mkdir()
        (self.root / "regs/mode3.hex").write_text("00 01\n", encoding="utf-8")
        plan = self.plan(PLAN.replace("seeds = [1, 2]", "seeds = [1]") + """
  params = { MODE = 3 }
  inputs = { REGFILE = "regs/mode3.hex" }

  [[item.test]]
  name = "copied"
  script = "scripts/check.py"
  inputs = { REGFILE = "regs/mode3.hex" }
  input_copy = { REGFILE = "setting.hex" }

  [[item.test]]
  name = "missing"
  script = "scripts/check.py"
  inputs = { REGFILE = "regs/none.hex" }
""")
        plan.write_text(plan.read_text(encoding="utf-8").replace(
            'seed_arg = "--seed={seed}"', 'seed_arg = "--seed={seed}"\nparam_arg = "+{name}={value}"\n'
            'input_arg = "+{name}={path}"'), encoding="utf-8")
        out = self.root / "out"
        self.run_cli("run", plan, "--out", out, "-j", 2)
        rows = {r["test"]: r for r in self.results(out)}
        expected = __import__("hashlib").sha256(b"00 01\n").hexdigest()
        self.assertIn("+MODE=3", rows["fifo_order"]["command"])
        self.assertIn(f"+REGFILE={self.root / 'regs/mode3.hex'}", rows["fifo_order"]["command"])
        self.assertEqual(rows["fifo_order"]["params"], {"MODE": 3})
        self.assertEqual(rows["fifo_order"]["inputs"], {"REGFILE": {"path": "regs/mode3.hex", "sha256": expected}})
        self.assertFalse(any(arg.startswith("+REGFILE") for arg in rows["copied"]["command"]))
        self.assertEqual((out / "runs/copied/unseeded/attempt-1/setting.hex").read_text(encoding="utf-8"), "00 01\n")
        self.assertEqual((rows["missing"]["class"], rows["missing"]["reason"], rows["missing"]["command"]),
                         ("error", "settings file missing", []))

    def test_a_log_without_end_reaches_the_limit(self):
        (self.root / "kirimasim-regress.toml").write_text('[run]\ngrace = "1s"\nlog_limit = "64KiB"\n',
                                                          encoding="utf-8")
        plan = self.plan('[plan]\nname = "log"\n\n[[item]]\nid = "LOG"\n\n  [[item.test]]\n  name = "chatter"\n'
                         '  script = "scripts/chatter.py"\n  timeout = "30s"\n')
        out = self.root / "out"
        code, _, _ = self.run_cli("run", plan, "--out", out)
        self.assertEqual(code, 1)
        self.assertEqual([(r["class"], r["reason"]) for r in self.results(out)], [("error", "log limit")])

    def test_errors_before_any_job_starts(self):
        plan = self.plan(PLAN.replace("seeds = [1, 2]", "seeds = [1]\n  cpus = 4"))
        code, _, err = self.run_cli("run", plan, "--out", self.root / "out", "-j", 2)
        self.assertEqual(code, 2)
        self.assertIn("fifo_order need more places (cpus) than -j 2 gives", err)
        self.assertFalse((self.root / "out").exists())
        built = self.plan('[plan]\nname = "b"\n\n[[build]]\nname = "tb"\nsimulator = "verilator"\n\n[[item]]\n'
                          'id = "B"\n\n  [[item.test]]\n  name = "built"\n  build = "tb"\n  timeout = "5s"\n')
        code, _, _ = self.run_cli("run", built, "--out", self.root / "out-b")
        self.assertEqual(code, 1)
        self.assertEqual([(r["class"], r["reason"].split(":")[0]) for r in self.results(self.root / "out-b")],
                         [("error", "no adapter")])
        code, _, err = self.run_cli("run", plan, "--out", self.root / "out-b", "-j", 4)
        self.assertEqual(code, 2)
        self.assertIn("never writes over an earlier one", err)

    def test_one_and_several_places_give_the_same_classes(self):
        plan = self.plan(PLAN.replace("seeds = [1, 2]", "seeds = 4"))
        classes = []
        for jobs in (1, 3):
            out = self.root / f"out-{jobs}"
            self.run_cli("run", plan, "--out", out, "-j", jobs)
            classes.append(sorted((r["seed"], r["class"]) for r in self.results(out)))
        self.assertEqual(classes[0], classes[1])
        self.assertEqual(classes[0], [(1, "pass"), (2, "fail"), (3, "pass"), (4, "pass")])

    def test_wave_rerun_warns_once_per_selected_script_in_plan_order(self):
        text = PLAN.replace('id = "FIFO-001"', 'id = "FIFO-001"\npriority = 3') + """
  wave_arg = []
  [[item.test]]
  name = "configured"
  script = "scripts/check.py"
  [[item.test]]
  name = "skipped"
  script = "scripts/check.py"
  skip = "fixture"
  wave_arg = []
[[item]]
id = "SECOND"
priority = 1
  [[item.test]]
  name = "early"
  script = "scripts/check.py"
  wave_arg = []
"""
        plan = self.plan(text)
        out = self.root / "preview"
        listing = ("run", plan, "--list", "--out", out)
        code, plain, error = self.run_cli(*listing)
        self.assertEqual((code, error), (0, ""))
        code, listed, error = self.run_cli(*listing, "--wave-rerun")
        self.assertEqual((code, listed), (0, plain))
        self.assertFalse(out.exists())
        self.assertEqual([line.split(": ")[1] for line in error.splitlines()], ["fifo_order", "early"])
        self.assertIn("wave_arg", error)
        self.assertIn("[defaults]", error)
        self.assertEqual(self.run_cli(*listing, "--test", "configured", "--wave-rerun")[2], "")

    def test_wave_rerun_keeps_both_logs_and_the_original_failure_without_arguments(self):
        plan = self.plan(PLAN.replace('wave_arg = ["--wave"]', ""))
        for jobs in (1, 2):
            out = self.root / f"repeated-{jobs}"
            with self.subTest(jobs=jobs):
                code, _, warning = self.run_cli("run", plan, "--list", "--wave-rerun", "-j", jobs)
                self.assertEqual(code, 0)
                self.assertEqual(len(warning.splitlines()), 1)
                self.assertIn("warning: fifo_order: --wave-rerun", warning)
                code, stdout, error = self.run_cli("run", plan, "--out", out, "--wave-rerun", "-j", jobs)
                self.assertEqual((code, error), (1, warning))
                self.assertIn("pass 1  fail 2", stdout)
                rows = sorted((r for r in self.results(out) if r["seed"] == 2), key=lambda r: r["attempt"])
                self.assertEqual([(r["class"], r["wave"]) for r in rows], [("fail", False), ("fail", True)])
                for row in rows:
                    self.assertNotIn("--wave", row["command"])
                    self.assertTrue((out / row["directory"] / "output.log").is_file())
                self.assertIn("| FIFO-001 | fail |", (out / "summary.md").read_text(encoding="utf-8"))

    def test_wave_rerun_warns_before_a_pass_but_not_on_rejected_runs(self):
        plan = self.plan(PLAN.replace('wave_arg = ["--wave"]', "").replace("seeds = [1, 2]", "seeds = [1]"))
        out = self.root / "green"
        code, _, err = self.run_cli("run", plan, "--out", out, "--wave-rerun")
        self.assertEqual(code, 0)
        self.assertIn("warning: fifo_order: --wave-rerun", err)
        self.assertEqual(len(self.results(out)), 1)
        for args in ((), ("--out", out), ("--test", "absent", "--list"), ("--list", "-j", 0)):
            with self.subTest(args=args):
                code, _, err = self.run_cli("run", plan, "--wave-rerun", *args)
                self.assertEqual(code, 2)
                self.assertNotIn("wave_arg", err)

    def test_list_and_random_seeds(self):
        plan = self.plan(PLAN.replace("seeds = [1, 2]", "seeds = 2"))
        code, out, _ = self.run_cli("run", plan, "--list", "--random-seeds", "--master-seed", 5)
        self.assertEqual(code, 0)
        self.assertIn("grace = '1s'", out)
        seeds = [derive_seed(5, "fifo_order", k) for k in range(2)]
        self.assertEqual(seeds, [derive_seed(5, "fifo_order", k) for k in range(2)])
        for seed in seeds:
            self.assertIn(f"fifo_order/{seed}/attempt-1:", out)
            self.assertIn(f"--seed={seed}", out)


if __name__ == "__main__":
    unittest.main()
