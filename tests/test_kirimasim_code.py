# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The code coverage of kirimasim: the rows that count, the sources of a goal, exclusions, and the saved evidence.

The files are written here by hand after kirimasim's ASSERTION_COVERAGE_SPEC. No simulator runs.
"""

from contextlib import redirect_stderr, redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS.parent / "src"), str(TESTS)]
from kirimasim_files import code, document, row  # noqa: E402
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.plan.rtl_goals import source_pattern  # noqa: E402
from kirimasim_regress.run import kirimasim_coverage as kc  # noqa: E402
from kirimasim_regress.run.code_coverage import FILE, LISTED  # noqa: E402
from test_code_coverage import RUNNER as VERILATOR_RUNNER  # noqa: E402
from test_rtl_counters import line  # noqa: E402
from test_verilator_coverage import database  # noqa: E402

SOURCES = ["rtl/unit.sv", "tb/checker.sv", ""]
VERSION = "kirimasim 0.7.1 (commit e7a1e0c8ec14)"

PLAN = """
[plan]
name = "kirimasim code fixture"
[defaults]
seeds = [1, 2]
seed_arg = "--seed={seed}"
out_arg = "--out"
timeout = "20s"
[[coverage.code]]
build = "small"
scope = "top.u"
sources = ["rtl/**"]
line = 100
toggle = 75
[[coverage.code]]
build = "small"
scope = "top.u"
line = 100
expr = 50
[[item]]
id = "item"
refs = ["requirement"]
coverage = { goals = [{group = "top.watch::seen", percent = 100}] }
[[item.test]]
name = "sample"
script = "runner.py"
args = ["--problem", "PROBLEM"]
functional_coverage = { manifest = "cases.json" }
code_coverage = { manifest = "cases.json", builds = ["small"] }
"""

RUNNER = f'''
import sys
sys.path.insert(0, {str(TESTS)!r})
''' + '''
import argparse
import json
from pathlib import Path

from kirimasim_files import bins, code, document, instance, row, save

parser = argparse.ArgumentParser()
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--seed", type=int, required=True)
parser.add_argument("--problem", default="none")
args = parser.parse_args()
args.out.mkdir()
second, problem = args.seed == 2, args.problem
cases = []
for case, kind in (("run", "functional"), ("fault", "diagnostic")):
    hit = [1, 1] if kind == "diagnostic" else [int(not second), int(second)]
    points = [row("line", "", hit[0], line=3), row("line", "", hit[1], line=4), row("line", "", 0, line=9, source=1),
              row("toggle", "rise@0", 2**64 - 1), row("toggle", "fall@0", hit[1]),
              *(row("toggle", f"{edge}@{bit}", 0, line=line) for line in range(100, 130) for bit in (0, 1) for edge in ("rise", "fall")
                if problem == "many"),
              row("expression", "true@0", 1), row("expression", "true-masked@0", 1), row("expression", "false@0", 0)]
    if problem == "points" and second:
        points.pop()
    section = code(points, unmeasured=[("line", "top.u", "continuous"), ("line", "top.u.x", "continuous"), ("line", "top", "initializer")])
    data = document([instance(0)], bins(0, hit), design="b" if problem == "design" and second else "a",
                    sources=["rtl/unit.sv", "tb/checker.sv"], code=section)
    if problem == "no code" and second:
        del data["code"]
    result = save(args.out, data, f"{case}.json", version="0.7.2" if problem == "version" and second else "0.7.1")
    cases.append(dict(configuration="other" if problem == "build" else "small", case=case, kind=kind, result="pass", run=result))
(args.out / "cases.json").write_text(json.dumps(dict(schema="kirimasim-regress.kirimasim-cases/1", cases=cases)))
raise SystemExit(int(problem == "failure" and second))
'''


def read(points, **extra):
    """The points, their counts and what was measured, as a file with this code section gives them."""
    files, found = kc.Files(functional=False), {}
    data = kc.document(json.dumps(document([], [], sources=SOURCES, code=code(points, **extra))))
    found["number"], found["counts"] = files.points("code", data)
    return files.sets["code"].rows[found["number"]], found["counts"], files.sets["code"].measured[found["number"]]


def judge(found, kind, scope="top.u", required=100, excluded=(), **fields):
    points, counts, measured = found
    return kc.score(points, counts, measured, {"kind": kind, "scope": scope, "required": required, **fields}, excluded)


def numbers(result):
    return result["status"], result["counted"], result["total"]


class ReaderTests(unittest.TestCase):
    ROWS = (row("line", "", 4), row("line", "", 0, ordinal=1), row("branch", "true", 1), row("branch", "false", 2),
            row("toggle", "rise@0", 1), row("toggle", "fall@0", 0), row("expression", "true@0", 1), row("expression", "false@0", 0),
            row("expression", "true-masked@0", 5), row("expression", "false-masked@0", 0), row("expression", "unknown@0", 1),
            row("expression", "skipped@1", 0), row("fsm", "state@0", 1), row("fsm", "state@1", 0), row("fsm", "state@other", 0),
            row("fsm", "state@unknown", 1), row("fsm", "arc@0-1", 1), row("fsm", "arc@other", 1))

    def test_each_kind_counts_the_rows_that_the_plan_describes(self):
        found = read(self.ROWS)
        self.assertEqual({kind: numbers(judge(found, kind, required=50)) for kind in ("line", "branch", "toggle", "expr", "fsm_state", "fsm_arc")},
                         {"line": ("reached", 1, 2), "branch": ("reached", 2, 2), "toggle": ("reached", 1, 2), "expr": ("reached", 1, 2),
                          "fsm_state": ("reached", 1, 2), "fsm_arc": ("reached", 1, 1)})
        self.assertEqual(judge(found, "expr")["apart"], {"true-masked": [1, 1], "false-masked": [0, 1], "unknown": [1, 1], "skipped": [0, 1]})
        self.assertEqual(judge(found, "fsm_state")["apart"], {"other": [0, 1], "unknown": [1, 1]})
        self.assertEqual(judge(found, "fsm_arc")["apart"], {"other": [1, 1]})
        self.assertEqual(numbers(judge(found, "line", required=50.1)), ("not reached", 1, 2))

    def test_a_goal_takes_the_points_of_its_scope_and_sources(self):
        found = read([row("line", "", 1), row("line", "", 0, source=1), row("line", "", 0, instance="top.u.x"),
                      row("line", "", 0, instance="top.u2")], scopes=["top.u", "top.u2"],
                     unmeasured=[("line", "top.u", "continuous"), ("line", "top.u.x", "continuous"), ("line", "top.u2", "initializer"),
                                 ("line", "", "no-instance")])
        self.assertEqual(numbers(judge(found, "line")), ("not reached", 1, 3))
        self.assertEqual(judge(found, "line")["unmeasured"], {"continuous": 2})
        self.assertEqual(numbers(judge(found, "line", sources=["rtl/**"])), ("not reached", 1, 2))
        self.assertEqual(numbers(judge(found, "line", sources=["rtl/*", "tb/checker.sv"])), ("not reached", 1, 3))
        self.assertEqual(numbers(judge(found, "line", scope="top.u.x")), ("not reached", 0, 1))
        for fields, note in ((dict(sources=["lib/**"]), "no point lies in the scope and the sources"),
                             (dict(scope="top.u.y"), "no point lies in the scope and the sources"),
                             (dict(scope="top"), "the runs measured only top.u, top.u2")):
            result = judge(found, "line", **fields)
            self.assertEqual((numbers(result), result["note"]), (("not measured", 0, 0), note))
        self.assertEqual(judge(read([row("line", "", 1)], kinds=["line"]), "expr")["note"], "the runs did not measure expr")

    def test_an_excluded_point_leaves_the_denominator_only(self):
        found = read(self.ROWS)
        missed = next(point["id"] for point in found[0] if point["kind"] == "line" and point["id"] and point["label"] == "statement")
        ids = [point["id"] for point in found[0] if point["kind"] == "line"]
        self.assertEqual((missed, len(set(ids))), (ids[0], 2))
        result = judge(found, "line", excluded={ids[1]})
        self.assertEqual((numbers(result), result["raw_counted"], result["raw_total"], result["excluded"]), (("reached", 1, 1), 1, 2, [ids[1]]))
        result = judge(found, "line", excluded=set(ids))
        self.assertEqual((numbers(result), result["note"]), (("not measured", 0, 0), "every point is excluded"))

    def test_a_point_keeps_its_identifier_in_another_file(self):
        first, second = (read(rows)[0] for rows in (self.ROWS, [row("line", "", 0, line=1), *self.ROWS]))
        self.assertEqual([point["id"] for point in first], [point["id"] for point in second][1:])
        self.assertEqual(len({point["id"] for point in second}), len(second))

    def test_incomplete_or_unknown_sections_are_refused(self):
        good = row("line", "", 1)
        for message, section in {
            "no code coverage. Run kirimasim with --code-coverage": None,
            "unknown code coverage definitions 'code-9'": code([good], definitions="code-9"),
            "invalid kinds or scopes": code([good], kinds=["line", "path"]),
            "invalid code point": code([row("toggle", "rise@0", 1)], kinds=["line"]),
            "invalid code points": code([{"kind": "line"}]),
            "a code point is listed twice": code([good, good]),
            "invalid count of a code point": code([dict(good, count=2**64)]),
            "the source of top.u has no name. Run kirimasim with --coverage-root": code([dict(good, source=[2, 1, 1])]),
            "no code points": code([]),
        }.items():
            data = kc.document(json.dumps(document([], [], sources=SOURCES, **({"code": section} if section else {}))))
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                kc.Files().points("code", data)

    def test_a_source_pattern_follows_directories(self):
        for pattern, name, fits in (("rtl/**", "rtl/a.sv", True), ("rtl/**", "rtl/x/a.sv", True), ("rtl/**", "rtl2/a.sv", False),
                                    ("rtl/*.sv", "rtl/a.sv", True), ("rtl/*.sv", "rtl/x/a.sv", False), ("**/a.sv", "a.sv", True),
                                    ("**/a.sv", "rtl/x/a.sv", True), ("rtl/?.sv", "rtl/a.sv", True), ("rtl/a.sv", "rtl/aXsv", False)):
            with self.subTest(pattern=pattern, name=name):
                self.assertEqual(bool(source_pattern(pattern).fullmatch(name)), fits)


class RegressionTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.config = self.root / "config.toml"
        self.config.touch()
        (self.root / "runner.py").write_text(RUNNER, encoding="utf-8")

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            status = cli.main([str(arg) for arg in args])
        return status, out.getvalue(), err.getvalue()

    def regress(self, name, problem="none", jobs=2, plan=PLAN):
        source, directory = self.root / f"{name}.toml", self.root / name
        source.write_text(plan.replace("PROBLEM", problem), encoding="utf-8")
        status, _, error = self.invoke("run", source, "--root", self.root, "--config", self.config, "--out", directory,
                                       "-j", jobs, "--coverage")
        self.assertEqual(error, "")
        return directory, status, json.loads((directory / FILE).read_bytes())

    def sheet(self, directory):
        status, _, error = self.invoke("report", directory)
        self.assertEqual(status, 0, error)
        book = load_workbook(directory / "report.xlsx", read_only=True)
        self.addCleanup(book.close)
        return [tuple(cells) for cells in book["RTL coverage"].values]

    def test_one_manifest_serves_both_kinds_and_the_reports_use_the_saved_file(self):
        directory, status, evidence = self.regress("night")
        self.assertEqual(status, 1)
        self.assertEqual((evidence["schema"], len(evidence["point_sets"])), ("kirimasim-regress.code-coverage/2", 1))
        self.assertEqual([(goal.get("sources"), goal["kind"], *numbers(goal)) for goal in evidence["goals"]],
                         [(["rtl/**"], "line", "reached", 2, 2), (["rtl/**"], "toggle", "reached", 2, 2),
                          (None, "line", "not reached", 2, 3), (None, "expr", "reached", 1, 2)])
        self.assertEqual({(goal["simulator"], goal["version"]) for goal in evidence["goals"]}, {("kirimasim", VERSION)})
        self.assertEqual(max(evidence["measurements"][0]["counts"]), 2**64 - 1)
        functional = json.loads((directory / "coverage/functional.json").read_bytes())
        self.assertEqual(functional["goals"][0]["status"], "reached")
        summary = (directory / "summary.md").read_text(encoding="utf-8")
        for text in ("- small / top.u (rtl/**) / line — reached, 2/2 applicable, 2/2 raw", "  - Unreached at tb/checker.sv:9:5 in top.u: statement",
                     "  - Shown apart: true-masked 1/1", "  - Not measured by kirimasim: continuous 2"):
            self.assertIn(text, summary.splitlines())
        self.assertNotIn("false@0", summary)
        self.assertEqual((self.regress("one-job", jobs=1)[0] / FILE).read_bytes(), (directory / FILE).read_bytes())

        for path in directory.rglob("out/*.json"):
            path.unlink()
        rows = self.sheet(directory)
        self.assertEqual(rows[1][:4], (4, 3, 1, 0))
        self.assertEqual(rows[3][11:15], ("Sources", "Shown apart", "Not measured by kirimasim", "Note"))
        points = rows[next(index for index, cells in enumerate(rows) if "Hierarchy" in cells) + 1:]
        self.assertEqual([(cells[2], cells[4], cells[5], cells[6], cells[9]) for cells in points],
                         [("line", "tb/checker.sv", 9, "statement", "not reached"), ("expr", "rtl/unit.sv", 3, "false@0", "not reached")])

    def test_an_approved_exclusion_changes_the_denominator_by_one(self):
        _, _, evidence = self.regress("before")
        missed = next(point["id"] for point in evidence["point_sets"][0] if point["source"] == "tb/checker.sv")
        entry = f'''[[coverage.exclude]]
build = "small"
kind = "KIND"
point = "{missed}"
reason = "The checker never sees this case"
evidence = "review.md"
approved_by = "owner"
'''
        plan = PLAN.replace("[[item]]\n", entry + "[[item]]\n")
        directory, status, evidence = self.regress("after", plan=plan.replace("KIND", "line"))
        self.assertEqual(status, 0)
        self.assertEqual([(goal["raw_counted"], goal["raw_total"], goal["counted"], goal["total"]) for goal in evidence["goals"]][2], (2, 3, 2, 2))
        self.assertIn(("excluded", "The checker never sees this case"), [cells[9:11] for cells in self.sheet(directory)])
        alone = plan.replace("KIND", "line").replace('scope = "top.u"\nline = 100\nexpr = 50', 'scope = "top.u"\nsources = ["tb/**"]\nline = 100')
        directory, status, evidence = self.regress("nothing-left", plan=alone)
        self.assertEqual((status, evidence["goals"][2]["note"]), (1, "every point is excluded"))
        self.assertIn(("excluded", "The checker never sees this case"), [cells[9:11] for cells in self.sheet(directory)])
        _, _, evidence = self.regress("wrong", plan=plan.replace("KIND", "branch"))
        self.assertEqual({goal["status"] for goal in evidence["goals"]}, {"not measured"})
        self.assertIn("unknown branch exclusion", evidence["measurements"][0]["error"])

    def test_seeds_and_diff_read_the_counts(self):
        plan = PLAN.replace("[[coverage.code]]\nbuild = \"small\"\nscope = \"top.u\"\nline = 100\nexpr = 50\n", "")
        first, status, _ = self.regress("first", plan=plan.replace("[1, 2]", "[1, 2, 3]"))
        self.assertEqual(status, 0)
        status, output, error = self.invoke("seeds", first, "--json")
        self.assertEqual(status, 0, error)
        advice = json.loads(output)
        self.assertEqual(advice["notes"], [])
        unique = {entry["seed"]: {unit["label"] for unit in entry["unique"] if unit["kind"] == "code"} for entry in advice["ranked"]}
        self.assertEqual(unique, {1: set(), 3: set(), 2: {"top.u line statement (rtl/unit.sv:4:5)", "top.u toggle fall@0 (rtl/unit.sv:3:5)"}})
        second, _, _ = self.regress("second", plan=plan.replace("[1, 2]", "[1, 3]"))
        for later, comparison, result in ((first, "same", "reached"), (second, "same", "not reached"),
                                          (self.regress("design", "design", plan=plan)[0], "unverified", "not measured")):
            status, output, error = self.invoke("diff", first, later, "--json")
            self.assertEqual(status, 0, error)
            goal = next(entry for entry in json.loads(output)["coverage"] if entry["kind"] == "code" and entry["metric"] == "line")
            self.assertEqual((goal["sources"], goal["comparison"], goal["later"]["status"]), ("rtl/**", comparison, result), goal)

    def test_evidence_that_does_not_fit_together_is_not_added(self):
        for problem, message in {
            "design": "different designs or measuring options in the scope",
            "points": "the runs measured different kinds, scopes or points",
            "version": f"different versions for this build: {VERSION}, {VERSION.replace('0.7.1', '0.7.2')}",
            "no code": "run: the file has no code coverage. Run kirimasim with --code-coverage",
            "build": "the manifest names the build other, which code_coverage does not declare",
        }.items():
            with self.subTest(problem=problem):
                directory, status, evidence = self.regress(problem.replace(" ", "-"), problem)
                self.assertEqual((status, {goal["status"] for goal in evidence["goals"]}), (1, {"not measured"}))
                self.assertIn(message, (directory / "summary.md").read_text(encoding="utf-8"))
                self.sheet(directory)
        _, _, evidence = self.regress("failure", "failure")
        self.assertEqual(numbers(evidence["goals"][0]), ("not reached", 1, 2))
        plan = PLAN.replace('builds = ["small"]', 'builds = ["small", "large"]') + PLAN[PLAN.index("[[coverage.code]]"):PLAN.index("line = 100")].replace("small", "large") + "line = 1\n"
        _, _, evidence = self.regress("missing", plan=plan)
        self.assertEqual([goal["status"] for goal in evidence["goals"] if goal["build"] == "large"], ["not measured"])
        self.assertIn("no case is present for this declared build", [error for entry in evidence["observations"] for error in entry["errors"]])

    def test_builds_of_two_simulators_stand_side_by_side(self):
        runner = VERILATOR_RUNNER.replace('add_argument("build")', 'add_argument("build")\nparser.add_argument("--seed")')
        (self.root / "native.py").write_text(runner, encoding="utf-8")
        for name in ("functional.dat", "diagnostic.dat"):
            database(self.root / name, line(1), line(0, number=6))
        native = """
[[item.test]]
name = "native"
script = "native.py"
args = ["BUILD"]
seeds = [1]
code_coverage = { manifest = "code.json", builds = ["BUILD"] }
"""
        goal = '[[coverage.code]]\nbuild = "width8"\nscope = "TOP.unit"\nsources = ["*.sv"]\nline = 50\n[[item]]\n'
        directory, _, evidence = self.regress("both", plan=PLAN.replace("[[item]]\n", goal) + native.replace("BUILD", "width8"))
        last = evidence["goals"][-1]
        self.assertEqual((last["build"], *numbers(last), "simulator" in last), ("width8", "reached", 1, 2, False))
        self.assertEqual([row["simulator"] for row in evidence["observations"]], ["kirimasim", "kirimasim", "verilator"])
        self.assertEqual({cells[1] for cells in self.sheet(directory) if "not reached" in cells and isinstance(cells[0], int)}, {"small", "width8"})
        _, _, evidence = self.regress("mixed", plan=PLAN + native.replace("BUILD", "small"))
        self.assertEqual({goal["status"] for goal in evidence["goals"]}, {"not measured"})
        self.assertEqual(evidence["measurements"][0]["error"], "different simulators for this build")

    def test_the_summary_names_a_part_of_many_missed_points(self):
        directory, _, evidence = self.regress("many", "many")
        goal = evidence["goals"][1]
        self.assertEqual(numbers(goal), ("not reached", 2, 122))
        lines = (directory / "summary.md").read_text(encoding="utf-8").splitlines()
        self.assertIn("  - Unreached at rtl/unit.sv:100:5 in top.u: rise@0, fall@0, rise@1 and 1 more", lines)
        self.assertEqual(sum("Unreached at rtl/unit.sv" in line for line in lines), LISTED)
        self.assertIn(f"  - {30 - LISTED} more places in the sheet RTL coverage of the report", lines)
        self.assertEqual(sum("toggle" in cells for cells in self.sheet(directory)), 121)

    def test_sources_stay_the_same_in_every_form_of_the_plan(self):
        source = self.root / "plan.toml"
        source.write_text(PLAN.replace('["rtl/**"]', '["rtl/**", "ip/*.sv"]'), encoding="utf-8")
        saved = json.loads(self.invoke("plan", "export", source, "--json")[1])
        self.assertEqual(saved["coverage"]["code"][0]["sources"], ["rtl/**", "ip/*.sv"])
        for language in ("en", "ja"):
            workbook = self.root / f"{language}.xlsx"
            status, _, error = self.invoke("plan", "export", source, "--xlsx", workbook, "--headings", language)
            self.assertEqual(status, 0, error)
            self.assertEqual(json.loads(self.invoke("plan", "export", workbook, "--json")[1]), saved)
        with (self.root / "plan.csv").open("w", newline="") as stream:
            csv.writer(stream).writerows([["ID", "Test", "Script", "Code coverage"],
                                          ["item", "sample", "runner.py", '{"manifest": "cases.json", "builds": ["small"]}']])
        (self.root / "about.csv").write_text("Field,Value\nname,fixture\n")
        (self.root / "coverage.csv").write_text("Build,Scope,Sources,Line\nsmall,top.u,rtl/**; ip/*.sv,100\n")
        status, output, error = self.invoke("plan", "export", self.root / "plan.csv", "--json")
        self.assertEqual(status, 0, error)
        self.assertEqual(json.loads(output)["coverage"]["code"][0]["sources"], ["rtl/**", "ip/*.sv"])
        for change, message in (('["/rtl/**"]', "sources: /rtl/"), ("[]", "sources: give at least one pattern"), ('["../rtl/**"]', "sources: ../rtl/")):
            source.write_text(PLAN.replace('["rtl/**"]', change), encoding="utf-8")
            status, output, error = self.invoke("plan", "validate", source)
            self.assertNotEqual(status, 0)
            self.assertIn(message, output + error)
        source.write_text(PLAN.replace("scope = \"top.u\"\nline = 100\nexpr", "scope = \"top.u\"\nsources = [\"rtl/**\"]\nline = 100\nexpr"), encoding="utf-8")
        self.assertIn("duplicate small / top.u / rtl/** / line", "".join(self.invoke("plan", "validate", source)[1:]))

    def test_damaged_counts_are_refused(self):
        directory, _, evidence = self.regress("damaged")
        for change in (lambda data: data["measurements"][0]["counts"].pop(), lambda data: data["point_sets"].clear(),
                       lambda data: data["point_sets"][0][0].pop("id"), lambda data: data.update(schema="kirimasim-regress.code-coverage/1")):
            damaged = json.loads(json.dumps(evidence))
            change(damaged)
            (directory / FILE).write_text(json.dumps(damaged), encoding="utf-8")
            status, _, error = self.invoke("report", directory)
            self.assertNotEqual(status, 0)
            self.assertIn(FILE, error)


if __name__ == "__main__":
    unittest.main()
