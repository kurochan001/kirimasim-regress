# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of examples/kirimasim-tests/make_plan.py, on a small suite of their own.

    python3 -m unittest discover -s tests

The suite here has the shape of kirimasim-tests: tests/<dir>/test_*.sv with a
metadata comment, and tools/run_kirimasim.py with tools/suite_results.py. Its
runner is written below and only keeps the contract of the real one: one line
for a test that does not match, which starts with FAIL, UNSUPPORTED or KNOWN,
and the exit code 1 for FAIL and UNSUPPORTED, 0 otherwise.
"""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from kirimasim_regress import cli

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("kirimasim_tests_plan", ROOT / "examples/kirimasim-tests/make_plan.py")
make_plan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_plan)

SUITE_RESULTS = '''
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def find_tests(root=ROOT):
    return sorted((root / "tests").rglob("test_*.sv"))
'''

RUNNER = '''
import sys
from pathlib import Path

import suite_results


def simulation_tests(tests):
    return [t for t in tests if ":type: formal" not in t.read_text()]


def main():
    args = sys.argv[1:]
    assert args[0] == "--kirimasim" and Path(args[1]).is_file(), args
    test = Path(args[2])
    outcome = test.read_text().split(":outcome:")[1].split()[0]
    if outcome != "pass":
        print(f"{outcome.upper()} {test}: as the test says")
    print("summary")
    return 1 if outcome in ("fail", "unsupported") else 0


if __name__ == "__main__":
    sys.exit(main())
'''

TESTS = {
    "tests/ch10/test_assign.sv": "pass",
    "tests/ch10/test_late.sv": "fail",
    "tests/ch11/test_assign.sv": "unsupported",  # the same file name in another directory
    "tests/gen/ch11/test_add.sv": "known",
    "tests/ch16/test_property.sv": "formal",
    "tests/ch10/helper.sv": "pass",  # a source that a test names, not a test
}


class KirimasimTestsPlanTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.suite = self.root / "suite"
        (self.suite / "tools").mkdir(parents=True)
        (self.suite / "tools/suite_results.py").write_text(textwrap.dedent(SUITE_RESULTS), encoding="utf-8")
        (self.suite / "tools/run_kirimasim.py").write_text(textwrap.dedent(RUNNER), encoding="utf-8")
        for path, outcome in TESTS.items():
            (self.suite / path).parent.mkdir(parents=True, exist_ok=True)
            kind = "formal" if outcome == "formal" else "simulation"
            (self.suite / path).write_text(f"/*\n:type: {kind}\n:outcome: {outcome}\n*/\nmodule t; endmodule\n",
                                           encoding="utf-8")
        self.addCleanup(lambda: [sys.modules.pop(name, None) for name in ("suite_results",)])

    def write_plan(self):
        out = self.root / "plan.json"
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(make_plan.main(["--suite", str(self.suite), "--out", str(out)]), 0)
        self.assertEqual(stdout.getvalue().split(" ->")[0], "3 directories, 4 tests")
        return out, json.loads(out.read_text(encoding="utf-8"))

    def test_the_runner_selects_and_each_directory_is_an_item(self):
        _, plan = self.write_plan()
        self.assertEqual([item["id"] for item in plan["item"]], ["ch10", "ch11", "gen/ch11"])
        self.assertEqual([test["name"] for item in plan["item"] for test in item["test"]],
                         ["ch10.test_assign", "ch10.test_late", "ch11.test_assign", "gen.ch11.test_add"])
        test = plan["item"][2]["test"][0]
        self.assertEqual(test, {"name": "gen.ch11.test_add", "script": "tools/run_kirimasim.py",
                                "args": ["--kirimasim", "{kirimasim}", "tests/gen/ch11/test_add.sv"]})
        self.assertEqual(plan["defaults"], {"timeout": "300s", "pass": {"exit_codes": [0], "forbid": ["^KNOWN "]}})
        self.assertEqual(plan["plan"]["source"]["repository"], "https://github.com/kurochan001/kirimasim-tests")

    def test_names_that_differ_only_in_case_are_refused(self):
        with self.assertRaisesRegex(ValueError, "duplicate test name: ch10.test_assign"):
            make_plan.make_plan([Path("tests/ch10/test_assign.sv"), Path("tests/ch10/Test_assign.sv")], commit="")

    def test_only_json_is_written(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            make_plan.main(["--suite", str(self.suite), "--out", str(self.root / "plan.toml")])
        self.assertFalse((self.root / "plan.toml").exists())

    def test_a_known_difference_is_not_a_pass(self):
        plan, _ = self.write_plan()
        binary = self.root / "kirimasim"
        binary.write_text("not run\n", encoding="utf-8")
        config = self.root / "config.toml"
        config.write_text(f'[paths]\nkirimasim = "{binary.as_posix()}"\n', encoding="utf-8")
        out = self.root / "out"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(["run", str(plan), "--config", str(config), "--root", str(self.suite),
                             "--out", str(out), "-j", "2"])
        self.assertEqual(code, 1)
        rows = {json.loads(line)["test"]: json.loads(line)
                for line in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()}
        self.assertEqual({name: row["class"] for name, row in rows.items()},
                         {"ch10.test_assign": "pass", "ch10.test_late": "fail", "ch11.test_assign": "fail",
                          "gen.ch11.test_add": "fail"})
        self.assertIn("KNOWN", rows["gen.ch11.test_add"]["first_error"])


if __name__ == "__main__":
    unittest.main()
