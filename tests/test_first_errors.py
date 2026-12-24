# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The simulator's first error in the results, the groups and the reports of runner scripts."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kirimasim_regress import cli, first_errors  # noqa: E402
from kirimasim_regress.failure_signatures import BUILT_IN  # noqa: E402

try:
    from openpyxl import load_workbook
except ImportError:
    load_workbook = None

# Writes the files of a UVM runner: the JUnit message, and a result file with its exit code and first error.
RUNNER = '''
import json, pathlib, sys
from xml.sax.saxutils import quoteattr
given = json.loads(pathlib.Path("cases.json").read_text())[sys.argv[1]]
seed = next(word for word in sys.argv if word.startswith("--seed="))[7:]
out = pathlib.Path(sys.argv[sys.argv.index("--out") + 1])
out.mkdir()
message = given.get("junit")
failure = f"<failure message={quoteattr(message)}/>" if message else ""
(out / "junit.xml").write_text(f'<testsuite><testcase name="{sys.argv[1]} seed {seed}">{failure}</testcase></testsuite>')
if "result" in given:
    code, first = given["result"]
    (out / "result.json").write_text(json.dumps({
        "schema": "kirimasim.result/1", "exit_code": code, "first_error": first, "end": {"reason": "finish"}}))
if "measured" in given:
    (out / "measurements.json").write_text(json.dumps({"schema": "kirimasim-regress.measurements/1", "values": [
        {"name": "delay", "value": given["measured"], "unit": "ns"}]}))
print("FAIL")
sys.exit(1 if message else 0)
'''


def asserted(scope, line, message="Assertion failed"):
    return {"kind": "error", "message": message, "file": "rtl/queue.sv", "line": line, "column": 3, "scope": scope,
            "time": {"steps": "8435000", "precision": "1ps", "text": "8435 ns"}}


EXIT = "the exit code is 1"
UVM = "1 UVM_ERROR message(s), the first: UVM_ERROR tb/board.svh(96) @ {}: env.board [WORD] word 0 is {} instead of {}"
TESTS = {
    "first": {"junit": EXIT, "result": [1, asserted("tb.dut.u_cq", 150)]},
    "second": {"junit": EXIT, "result": [1, asserted("tb.dut.u_cq", 152)]},
    "other": {"junit": EXIT, "result": [1, asserted("tb.dut.u_wr", 225)]},
    "word": {"junit": UVM.format(595000, "3dbae4b1", "bfb4684f"), "result": [0, None]},
    "again": {"junit": UVM.format(12500, "00c0ffee", "32'h1111_beef"), "result": [0, None]},
    "accepted": {"junit": "a report line is missing", "result": [0, asserted("tb.dut.u_cq", 150)]},
    "slow": {"measured": "9.5", "result": [1, asserted("tb.dut.u_cq", 150)]},
}


class FirstErrorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        (self.root / ".git").mkdir()
        (self.root / "run.py").write_text(RUNNER, encoding="utf-8")

    def invoke(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = cli.main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()

    def regression(self, cases, name="out", extra=""):
        tests = "".join(f"[[item.test]]\nname = \"{test}\"\nscript = \"run.py\"\n"
                        f"args = [\"{test}\"]\n"
                        + ('measurements = { manifest = "measurements.json", rules = ['
                           '{ name = "delay", unit = "ns", max = "5" }] }\n' if "measured" in given else "")
                        for test, given in cases.items())
        (self.root / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
        plan = self.root / f"{name}.toml"
        plan.write_text(textwrap.dedent("""\
            [plan]
            name = "first errors"
            [defaults]
            timeout = "30s"
            out_arg = "--out"
            junit = "junit.xml"
            seed_arg = "--seed={seed}"
            seeds = 1
            """) + extra + '[[item]]\nid = "item"\n' + tests, encoding="utf-8")
        out = self.root / name
        code, stdout, stderr = self.invoke("run", plan, "--root", self.root, "--out", out)
        self.assertEqual(code, 1, stdout + stderr)
        return out

    def rows(self, out):
        return {row["test"]: row for row in map(json.loads, (out / "results.jsonl").read_text(encoding="utf-8").splitlines())}

    def groups(self, out, *args):
        code, stdout, stderr = self.invoke("triage", out, "--json", *args)
        self.assertEqual(code, 0, stderr)
        return json.loads(stdout)["groups"]

    def test_the_row_keeps_the_simulators_error_beside_the_text_of_the_runner(self):
        out = self.regression(TESTS)
        rows = self.rows(out)
        self.assertEqual(rows["first"]["first_error"], "first seed 1: the exit code is 1")
        self.assertEqual(rows["first"]["first_error_case"], "first seed 1")
        error = rows["first"]["simulator_error"]
        self.assertEqual((error["scope"], error["file"], error["line"], error["time"]["steps"]),
                         ("tb.dut.u_cq", "rtl/queue.sv", 150, "8435000"))
        self.assertIsNone(rows["word"]["simulator_error"])
        self.assertIsNone(rows["accepted"]["simulator_error"], "the simulator ended with 0")
        self.assertEqual((rows["slow"]["class"], rows["slow"]["simulator_error"]), ("fail", None),
                         "the measurement failed, not the simulation")
        summary = (out / "summary.md").read_text(encoding="utf-8")
        self.assertIn("  Simulator: tb.dut.u_cq: Assertion failed (rtl/queue.sv:150, 8435 ns)\n", summary)

    def test_one_symptom_is_one_group_and_two_modules_are_two(self):
        out = self.regression(TESTS)
        found = {frozenset(member["test"] for member in group["members"]): group for group in self.groups(out)}
        self.assertEqual(set(found), {frozenset(names) for names in (
            {"first", "second"}, {"other"}, {"word", "again"}, {"accepted"}, {"slow"})})
        queue = found[frozenset({"first", "second"})]
        self.assertEqual(queue["signature"], "tb.dut.u_cq: Assertion failed")
        self.assertEqual(queue["positions"], [{"position": "rtl/queue.sv:150", "count": 1},
                                              {"position": "rtl/queue.sv:152", "count": 1}])
        self.assertEqual(found[frozenset({"word", "again"})]["positions"], [{"position": "tb/board.svh:96", "count": 2}])
        code, stdout, _ = self.invoke("triage", out)
        self.assertEqual(code, 0)
        self.assertIn("  At rtl/queue.sv:150 (1), rtl/queue.sv:152 (1)\n", stdout)
        self.assertIn("  Simulator: tb.dut.u_wr: Assertion failed (rtl/queue.sv:225, 8435 ns)\n", stdout)

    def test_a_line_that_the_plan_selects_comes_first(self):
        out = self.regression({name: TESTS[name] for name in ("first", "other")}, extra='first_error_pattern = "^FAIL"\n')
        self.assertEqual([(group["count"], group["signature"]) for group in self.groups(out)], [(2, "FAIL")])
        self.assertEqual(self.rows(out)["first"]["simulator_error"]["scope"], "tb.dut.u_cq")

    def test_an_older_regression_is_completed_from_its_files(self):
        out = self.regression(TESTS)
        expected = {group["id"]: group["count"] for group in self.groups(out)}
        older = self.root / "older"
        shutil.copytree(out, older)
        lines = [{key: value for key, value in row.items() if key not in ("simulator_error", "first_error_case")}
                 for row in self.rows(out).values()]
        (older / "results.jsonl").write_text("".join(json.dumps(row) + "\n" for row in lines), encoding="utf-8")
        self.assertEqual({group["id"]: group["count"] for group in self.groups(older)}, expected)
        self.assertEqual({group["first_seen"]["directory"] for group in self.groups(out, "--earlier", older)}, {str(older)})
        for path in older.glob("runs/*/*/*/out"):
            shutil.rmtree(path)
        self.assertEqual({group["signature"] for group in self.groups(older) if "exit code" in group["signature"]},
                         {f"{name} seed <number>: the exit code is <number>" for name in ("first", "second", "other")})

    def test_literals_and_words_of_data_are_numbers_and_unknown_values_stay(self):
        def normalized(message):
            for pattern, replacement in BUILT_IN:
                message = pattern.sub(replacement, message)
            return message
        for message, expected in (
            ("got 32'hdead_beef, not 8'd12 or 'h1f", "got <number>, not <number> or <number>"),
            ("got 8'hxx and 4'b1z0x", "got <number>'hxx and <number>'b1z0x"),
            ("data 00c0ffee 85a0 1234567c 12345678", "data <number> <number> <number> <number>"),
            ("a dead face in the facade", "a dead face in the facade"),
            ("bus abc12 in fifo8 of core0", "bus abc12 in fifo8 of core0"),
        ):
            with self.subTest(message=message):
                self.assertEqual(normalized(message), expected)

    def test_a_result_file_that_cannot_be_used_is_no_error(self):
        attempt = self.root / "attempt"
        (attempt / "out").mkdir(parents=True)
        for content in ("{", "[]", '{"schema": "other/1"}', '{"schema": "kirimasim.result/1", "exit_code": 1}',
                        '{"schema": "kirimasim.result/1", "exit_code": 1, "first_error": {"message": 3}}'):
            with self.subTest(content=content):
                (attempt / "out" / "result.json").write_text(content, encoding="utf-8")
                self.assertIsNone(first_errors.simulator_error(attempt))

    @unittest.skipUnless(load_workbook, "openpyxl is not installed")
    def test_the_excel_report_shows_the_simulators_error(self):
        out = self.regression({name: TESTS[name] for name in ("first", "word")})
        code, _, stderr = self.invoke("report", out)
        self.assertEqual(code, 0, stderr)
        book = load_workbook(out / "report.xlsx")
        rows = list(book["Regression failures"].iter_rows(values_only=True))
        column = rows[0].index("Simulator error")
        self.assertEqual({row[rows[0].index("Test")]: row[column] for row in rows[1:]},
                         {"first": "tb.dut.u_cq: Assertion failed (rtl/queue.sv:150, 8435 ns)", "word": None})


if __name__ == "__main__":
    unittest.main()
