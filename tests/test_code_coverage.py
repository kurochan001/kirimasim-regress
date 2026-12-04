# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""RTL coverage goals in regressions and preserved plan and report forms."""

from contextlib import redirect_stderr, redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.run.code_coverage import FILE  # noqa: E402
from kirimasim_regress.run.rtl_counters import code_points  # noqa: E402
from test_rtl_counters import line  # noqa: E402
from test_verilator_coverage import database  # noqa: E402

RUNNER = '''
import argparse
import json
from pathlib import Path
import shutil

parser = argparse.ArgumentParser()
parser.add_argument("build")
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
args.out.mkdir()
cases = []
for kind in ("functional", "diagnostic"):
    source = f"{kind}.dat"
    shutil.copyfile(Path(__file__).with_name(source), args.out / source)
    cases.append(dict(configuration=args.build, case=kind, kind=kind, result="pass",
                      database=source, fingerprint="a" * 64))
(args.out / "code.json").write_text(json.dumps(dict(schema="kirimasim-regress.code-cases/1", simulator="verilator",
    version="Verilator 5.052", source_root="/design", cases=cases)))
'''


class CodeCoverageTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.plan = self.root / "plan.toml"
        self.out = self.root / "out"
        self.config = self.root / "config.toml"
        self.config.write_text("")
        (self.root / "runner.py").write_text(RUNNER)
        functional = database(self.root / "functional.dat", line(1), line(0, number=6))
        database(self.root / "diagnostic.dat", line(1), line(1, number=6))
        self.point = next(point.id for point in code_points(functional, "Verilator 5.052", "/design") if point.line == 6)
        self.plan.write_text(f'''
[plan]
name = "Code goal"
[defaults]
out_arg = "--out"
timeout = "15s"
[[coverage.code]]
build = "width8"
scope = "TOP.unit"
line = 100
[[coverage.code]]
build = "width16"
scope = "TOP.unit"
line = 100
[[coverage.exclude]]
build = "width8"
kind = "line"
point = "{self.point}"
reason = "Elaboration fixes the default"
evidence = "review.md"
approved_by = "owner"
[[item]]
id = "item"
refs = ["requirement"]
[[item.test]]
name = "eight"
script = "runner.py"
args = ["width8"]
code_coverage = {{ manifest = "code.json", builds = ["width8"] }}
[[item.test]]
name = "sixteen"
script = "runner.py"
args = ["width16"]
code_coverage = {{ manifest = "code.json", builds = ["width16"] }}
''')

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            result = cli.main([str(arg) for arg in args])
        return result, out.getvalue(), err.getvalue()

    def run_plan(self, source, *options):
        return self.invoke("run", source, "--config", self.config, "-j", 2, "--coverage", "--out", self.out, *options)

    def test_code_goals_gate_a_run_and_an_excel_report_uses_saved_points(self):
        workbook = self.root / "plan.xlsx"
        code, _, error = self.invoke("plan", "export", self.plan, "--xlsx", workbook)
        self.assertEqual(code, 0, error)
        self.assertEqual(self.invoke("plan", "export", self.plan, "--json")[1],
                         self.invoke("plan", "export", workbook, "--json")[1])
        status, _, error = self.run_plan(workbook)
        self.assertEqual(status, 1, error)
        evidence = json.loads((self.out / FILE).read_bytes())
        first, second = evidence["goals"]
        self.assertEqual((first["raw_counted"], first["raw_total"], first["counted"], first["total"], first["status"]),
                         (1, 2, 1, 1, "reached"))
        self.assertEqual((second["counted"], second["total"], second["status"]), (1, 2, "not reached"))
        self.assertEqual(second["missed"], [self.point])
        self.assertEqual({json.loads(line)["class"] for line in (self.out / "results.jsonl").read_text().splitlines()},
                         {"pass"})
        for path in self.out.rglob("*.dat"):
            path.unlink()
        status, _, error = self.invoke("report", self.out, "--plan", workbook)
        self.assertEqual(status, 0, error)
        book = load_workbook(self.out / "report.xlsx", read_only=True)
        self.addCleanup(book.close)
        rows = list(book["RTL coverage"].values)
        self.assertEqual(rows[1][:4], (2, 1, 1, 0))
        self.assertTrue(any(self.point in row and "Elaboration fixes the default" in row for row in rows))
        self.out = self.root / "partial"
        status, _, error = self.run_plan(self.plan, "--test", "eight")
        self.assertEqual(status, 0, error)
        self.assertEqual(json.loads((self.out / FILE).read_bytes())["unselected_builds"], ["width16"])

    def test_seed_advice_uses_saved_rtl_points_and_excludes_reviewed_hits(self):
        database(self.root / "functional.dat", line(1), line(1, number=6))
        status, _, error = self.run_plan(self.plan)
        self.assertEqual(status, 0, error)
        for path in self.out.rglob("*.dat"):
            path.unlink()
        status, out, error = self.invoke("seeds", self.out, "--json")
        self.assertEqual(status, 0, error)
        saved = json.loads(out)
        self.assertEqual([(row["test"], row["unique_units"]) for row in saved["ranked"]],
                         [("sixteen", 2), ("eight", 1)])
        self.assertIn(self.point, [point["label"] for point in saved["ranked"][0]["unique"]])
        self.assertNotIn(self.point, [point["label"] for point in saved["ranked"][1]["unique"]])
        self.assertEqual([(row["test"], row["fixed"]) for row in saved["candidate"]],
                         [("eight", True), ("sixteen", True)])

    def test_csv_sources_and_a_stale_exclusion_do_not_credit_coverage(self):
        source = self.root / "plan.csv"
        with source.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["ID", "Test", "Script", "Args", "out_arg", "Timeout", "Code coverage"])
            writer.writerow(["item", "eight", "runner.py", "width8", "--out", "15s",
                             json.dumps({"manifest": "code.json", "builds": ["width8"]})])
        (self.root / "about.csv").write_text("Field,Value\nname,RTL plan\n")
        (self.root / "coverage.csv").write_text("Build,Scope,Line\nwidth8,TOP.unit,100\n")
        (self.root / "exclusions.csv").write_text(f"Build,Kind,Point,Reason,Evidence,Approved by\n"
                                                 f"width8,line,{'b' * 64},review,review.md,owner\n")
        status, result, error = self.invoke("plan", "export", source, "--json")
        self.assertEqual(status, 0, error)
        self.assertEqual(json.loads(result)["coverage"]["code"][0]["line"], 100)
        status, _, error = self.run_plan(source)
        self.assertEqual(status, 1, error)
        evidence = json.loads((self.out / FILE).read_bytes())
        self.assertEqual(evidence["goals"][0]["status"], "not measured")
        self.assertIn("unknown line exclusion", evidence["measurements"][0]["error"])

        (self.root / "runner.py").write_text(RUNNER + '\n(args.out / "functional.dat").unlink()\n')
        self.out = self.root / "missing"
        status, _, error = self.run_plan(self.plan, "--test", "eight")
        self.assertEqual(status, 1, error)
        evidence = json.loads((self.out / FILE).read_bytes())
        self.assertEqual(evidence["goals"][0]["status"], "not measured")
        self.assertIn("missing file", evidence["observations"][0]["errors"][0])


if __name__ == "__main__":
    unittest.main()
