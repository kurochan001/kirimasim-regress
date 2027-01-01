# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Functional manifest, gating, scopes and saved Excel evidence through the CLI."""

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
from kirimasim_regress.run.functional_coverage import FILE, MANIFEST_SCHEMA  # noqa: E402

PLAN = """
[plan]
name = "Functional coverage fixture"
[defaults]
seeds = [1, 2]
seed_arg = "--seed={seed}"
out_arg = "--out"
timeout = "10s"
[[item]]
id = "item"
refs = ["requirement"]
coverage = { goals = [
    {group = "sim.checks", percent = 100},
    {group = "sim.checks", percent = 100, over = "run"},
    {cover = "sim.ready", hits = 2, over = "test"},
    {goal = "ready"},
] }
[[item.test]]
name = "sample"
script = "runner.py"
log_coverage = { stdout = true }
functional_coverage = { manifest = "cases.json" }
"""

RUNNER = r'''
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--seed", type=int, required=True)
parser.add_argument("--problem", default="")
args = parser.parse_args()
args.out.mkdir()

def record(count, **fields):
    keys = "".join(f"\x01{key}\x02{value}" for key, value in fields.items())
    return f"C '{keys}' {count}\n"

cases = []
for configuration, diagnostic in (("A", False), ("B", False), ("B", True)):
    name = "fault" if diagnostic else "passing"
    database = f"{configuration}-{name}.dat"
    low = int(diagnostic or (configuration == "A" and args.seed == 2))
    text = "# SystemC::Coverage-3\n"
    for label, hits in (("low", low), ("high", 1 - low)):
        text += record(hits, t="covergroup", h=f"sim.checks.bin.{label}", B=label, f="sample.sv", l=4)
    text += record(1, t="user", h="sim.ready", o="ready", f="sample.sv", l=5)
    if not (args.problem == "missing" and name == "passing" and configuration == "B"):
        (args.out / database).write_text(text)
    fingerprint = "b" if args.problem == "different" and args.seed == 2 else "a"
    cases.append(dict(configuration=configuration, case=name, kind="diagnostic" if diagnostic else "functional",
                      result="pass", database=database, fingerprint=fingerprint * 64))
version = "Verilator 5.055" if args.problem == "unsupported" else "Verilator 5.054 demo"
(args.out / "cases.json").write_text(json.dumps(dict(schema=SCHEMA, simulator="verilator", version=version, cases=cases)))
print("COVER ready")
'''

MERGER = '''
from collections import Counter
from pathlib import Path
import sys

if sys.argv[1] == "--version":
    print("Verilator 5.054 fixture")
else:
    assert sys.argv[1] == "--write"
    counts = Counter()
    for source in sys.argv[3:]:
        for line in Path(source).read_text().splitlines()[1:]:
            point, value = line.rsplit(" ", 1)
            counts[point] += int(value)
    text = "# SystemC::Coverage-3\\n" + "".join(f"{point} {value}\\n" for point, value in counts.items())
    Path(sys.argv[2]).write_text(text)
'''


class FunctionalCoverageTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.config = self.root / "config.toml"
        self.plan = self.root / "plan.toml"
        self.directory = self.root / "regression"
        (self.root / "runner.py").write_text(f"SCHEMA = {MANIFEST_SCHEMA!r}\n" + RUNNER)
        merge = self.root / "merge"
        merge.write_text(f"#!{sys.executable}\n" + MERGER)
        merge.chmod(0o700)
        self.config.write_text('[simulator.verilator]\ncoverage_command = "./merge"\n')

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = cli.main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()

    def run_source(self, source, *extra):
        return self.invoke("run", source, "--config", self.config, "--out", self.directory, "-j", 2, *extra)

    def evidence(self):
        return json.loads((self.directory / FILE).read_bytes())

    def test_functional_measurements_reused_with_the_original_item_and_seed(self):
        goal = 'coverage = { goals = [{group = "sim.checks", percent = 100}] }'
        prefix = PLAN[:PLAN.index("coverage = ")]
        tests = PLAN[PLAN.index("[[item.test]]"):]
        for owner_goals, count in ((goal, 2), ("", 1)):
            self.directory = self.root / f"saved-{count}"
            self.plan.write_text(prefix + owner_goals + "\n" + tests + '[[item]]\nid = "second"\nuses = ["sample"]\n' + goal)
            status, _, error = self.run_source(self.plan, "--coverage", "--item", "second")
            self.assertIn(status, (0, 1), error)
            evidence = self.evidence()
            self.assertTrue(evidence["measurements"])
            self.assertEqual({row["item"] for row in evidence["observations"]}, {"item"})
            self.assertEqual(len(evidence["observations"]), 4)
            credited = [row for row in evidence["measurements"] if row["configuration"] == "A"]
            self.assertEqual(len(credited), count)
            self.assertEqual(credited[0]["evidence"], credited[-1]["evidence"])
            self.assertEqual(credited[-1]["item"], "second")

    def test_scope_and_reports_from_saved_functional_and_log_evidence(self):
        self.plan.write_text(PLAN)
        source = self.root / "plan.xlsx"
        code, _, error = self.invoke("plan", "export", self.plan, "--xlsx", source)
        self.assertEqual(code, 0, error)
        code, _, error = self.run_source(source, "--coverage")
        self.assertEqual(code, 1, error)
        evidence = self.evidence()
        goal = {(row["configuration"], row["selector"], row["over"], row["seed"]): row for row in evidence["goals"]}
        self.assertEqual((goal["A", "group", "item", None]["status"], goal["A", "group", "item", None]["total"]),
                         ("reached", 2))
        self.assertEqual(goal["B", "group", "item", None]["counted"], 1)
        self.assertEqual(goal["A", "group", "run", 1]["status"], "not reached")
        self.assertEqual(goal["A", "cover", "test", None]["counted"], 2)
        self.assertTrue(all(not case["eligible"] for row in evidence["observations"] for case in row["cases"]
                            if case["kind"] == "diagnostic"))
        self.assertIn("| item | fail |", (self.directory / "summary.md").read_text())
        for database in self.directory.rglob("*.dat"):
            database.unlink()
        code, _, error = self.invoke("report", self.directory, "--plan", source)
        self.assertEqual(code, 0, error)
        book = load_workbook(self.directory / "report.xlsx", read_only=True)
        self.addCleanup(book.close)
        self.assertEqual(list(book["Functional coverage"].values)[1][:4], (8, 3, 5, 0))
        self.assertEqual(list(book["Log coverage goals"].values)[1][:4], (1, 1, 0, 0))
        self.assertEqual(list(book["Regression references"].values)[1][3], "fail")
        self.assertEqual({json.loads(line)["class"] for line in (self.directory / "results.jsonl").read_text().splitlines()},
                         {"pass"})

    def test_unavailable_sources_and_incompatible_fingerprints_fail_only_with_coverage(self):
        for problem in ("missing", "unsupported", "different"):
            with self.subTest(problem=problem):
                source = PLAN.replace('script = "runner.py"', f'script = "runner.py"\nargs = ["--problem", "{problem}"]')
                self.plan.write_text(source)
                self.directory = self.root / problem
                code, _, error = self.run_source(self.plan, "--coverage")
                self.assertEqual(code, 1, error)
                found = self.evidence()
                self.assertIn("not measured", {goal["status"] for goal in found["goals"]})
                self.assertTrue(any(row["errors"] for row in found["observations"])
                                or any(row["error"] for row in found["measurements"]))
        self.directory = self.root / "opt-out"
        code, _, error = self.run_source(self.plan)
        self.assertEqual(code, 0, error)
        self.assertFalse((self.directory / FILE).exists())


if __name__ == "__main__":
    unittest.main()
