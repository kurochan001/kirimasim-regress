# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of M1a: reading, checking and exporting a plan (docs/notes/m1a-proposal.md).

    python3 -m unittest discover -s tests

The tests of workbooks need openpyxl and are skipped without it; tools/local_ci.py
fails on a skipped test.
"""

import csv
import datetime
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kirimasim_regress import cli, config  # noqa: E402
from kirimasim_regress.plan import values as v  # noqa: E402
from kirimasim_regress.plan.check import Problems  # noqa: E402
from kirimasim_regress.plan.export import to_toml, to_xlsx, workbook_rows  # noqa: E402
from kirimasim_regress.plan.model import check_model, seed_list, to_json  # noqa: E402
from kirimasim_regress.plan.read import read_plan  # noqa: E402

needs_openpyxl = unittest.skipUnless(importlib.util.find_spec("openpyxl"), "openpyxl is not installed")

# One plan, written below in every form: the generic workbook with English and Japanese
# headings, a team's layout through a mapping, CSV, TOML and JSON.
TOML = """\
[plan]
name = "fifo"

[plan.source]
seed = 17

[defaults]
first_seed = 10
timeout = "10m"
pass.exit_codes = [0]
pass.forbid = ['^ERROR']
param_arg = "+{name}={value}"
input_arg = "+{name}={path}"
params = { UVM_VERBOSITY = "UVM_LOW" }

[[build]]
name = "fifo_tb"
simulator = "kirimasim"
files = ["-f", "fifo_tb.f"]
top = "tb"

[[item]]
id = "FIFO-001"
title = "FIFO keeps order"
priority = 1
refs = ["SPEC-3.2"]

  [[item.test]]
  name = "fifo_order"
  build = "fifo_tb"
  args = ["+N=1000"]
  seeds = 3
  tags = ["smoke", "nightly"]
  params = { MODE = 3 }
  inputs = { REGFILE = "regs/mode3.hex" }

  [[item.test]]
  name = "fifo_overflow"
  build = "fifo_tb"
  seeds = [4, 9]
  cpus = 2
  params = { MODE = 5 }

[[item]]
id = "FIFO-002"
title = "FIFO in a script"

  [[item.test]]
  name = "fifo_script"
  script = "run.py"
  args = ["--uvm-home", "{uvm_home}"]
  timeout = "90s"
"""

PLAN_ROWS = [
    ["ID", "Title", "Priority", "Refs", "Test", "Build", "Script", "Args", "Seeds", "Tags", "CPUs", "Timeout",
     "MODE", "REGFILE"],
    ["FIFO-001", "FIFO keeps order", 1, "SPEC-3.2", "fifo_order", "fifo_tb", None, "+N=1000", 3, "smoke; nightly",
     None, None, 3, "regs/mode3.hex"],
    [None, None, None, None, "fifo_overflow", "fifo_tb", None, None, "[4; 9]", None, 2, None, 5, None],
    ["FIFO-002", "FIFO in a script", None, None, "fifo_script", None, "run.py", "--uvm-home '{uvm_home}'", None,
     None, None, "90s", None, None],
]
JA_HEADINGS = ["ID", "項目", "優先度", "参照", "テスト", "ビルド", "スクリプト", "引数", "種", "タグ", "CPU 数",
               "時間の上限", "MODE", "REGFILE"]
DEFAULT_ROWS = [["Field", "Value"], ["first_seed", 10], ["timeout", "10m"], ["pass.exit_codes", 0],
                ["pass.forbid", "^ERROR"], ["param_arg", "+{name}={value}"], ["input_arg", "+{name}={path}"],
                ["params.UVM_VERBOSITY", "UVM_LOW"], ["param_columns", "MODE"], ["input_columns", "REGFILE"]]
BUILD_ROWS = [["Name", "Simulator", "Files", "Top"], ["fifo_tb", "kirimasim", "-f fifo_tb.f", "tb"]]
ABOUT_ROWS = [["Field", "Value"], ["name", "fifo"], ["source.seed", 17]]


def write_workbook(path, sheets):
    import openpyxl
    book = openpyxl.Workbook()
    book.remove(book.active)
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
    book.save(path)
    return book


def generic_sheets(headings=None):
    plan = [list(row) for row in PLAN_ROWS]
    if headings:
        plan[0] = headings
    return {"plan": plan, "builds": BUILD_ROWS, "defaults": DEFAULT_ROWS, "about": ABOUT_ROWS}


def read(path, paths=None, **kw):
    problems = Problems()
    plan = read_plan(path, problems, kw.pop("mapping", None), kw.pop("encoding", None))
    check_model(plan, problems, {"uvm_home": "/opt/uvm"} if paths is None else paths, kw.pop("root", None))
    return plan, problems


def messages(problems, level="error"):
    return [f"{p.place}: {p.message}" for p in problems if p.level == level]


class ValueTests(unittest.TestCase):
    def test_seeds(self):
        self.assertEqual(v.seeds(20), 20)
        self.assertEqual(v.seeds("20"), 20)
        self.assertEqual(v.seeds("[17]"), [17])
        self.assertEqual(v.seeds("[4; 9]"), [4, 9])
        self.assertEqual(v.seeds("[4\n9]"), [4, 9])
        self.assertEqual(v.seeds([4, 9]), [4, 9])
        for value, message in (("4; 9", "needs brackets for a list: [4; 9]"), ("[4; 4]", "4 is written twice"),
                               ("[]", "may not be empty"), ([2**32], "out of its range"), (0, "out of its range"),
                               ("２０", "full-width"), ("[4; 9", "no closing bracket"), ("ten", "not a whole")):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, re.escape(message)):
                    v.seeds(value)

    def test_seed_list_from_a_count_starts_at_first_seed(self):
        self.assertEqual(seed_list({"seeds": 3}, {"first_seed": 10}), [10, 11, 12])
        self.assertEqual(seed_list({"seeds": 2}, {}), [1, 2])
        self.assertEqual(seed_list({}, {}), [None])
        self.assertEqual(seed_list({"seeds": [4, 9]}, {"first_seed": 10}), [4, 9])

    def test_names(self):
        for good in ("fifo_order", "a.b-c", "0x1", "x" * 100):
            self.assertEqual(v.name(good), good)
        for bad in (".hidden", "..", "-x", "a b", "x" * 101, "a/b", "ｆｉｆｏ"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                v.name(bad)

    def test_time_limits_exit_codes_and_patterns(self):
        self.assertEqual(v.duration("90s"), "90s")
        self.assertEqual(v.seconds("2h"), 7200)
        for bad in ("10", "0s", "1.5h", "１０m", "10 min"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                v.duration(bad)
        self.assertEqual(v.exit_codes("0; 3"), [0, 3])
        with self.assertRaisesRegex(ValueError, "out of its range"):
            v.exit_codes(256)
        with self.assertRaisesRegex(ValueError, "not a regular expression"):
            v.patterns("(")
        self.assertEqual(v.patterns(r"^UVM_ERROR(?! :); a\;b"), ["^UVM_ERROR(?! :)", r"a\;b"])

    def test_names_in_braces(self):
        self.assertEqual(v.brace_names("+{name}={value}"), ["name", "value"])
        self.assertEqual(v.brace_names("{{a,b}}"), [])
        self.assertEqual(v.fill("{uvm_home}/src {{x}}", {"uvm_home": "/opt/uvm"}), "/opt/uvm/src {x}")
        for bad in ("{a,b}", "{Upper}", "{open", "close}"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                v.brace_names(bad)

    def test_parameters_from_cells(self):
        self.assertEqual([v.cell_scalar(x) for x in ("3", "-2", "1.5", "TRUE", "false", "007", "0x1F", 4)],
                         [3, -2, 1.5, True, False, "007", "0x1F", 4])


class FormTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)

    def tearDown(self):
        self.directory.cleanup()

    def toml(self, text=TOML, name="plan.toml"):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_references_round_trip_without_adding_a_test_definition(self):
        source = '[[item]]\nid = "borrow"\nuses = ["FIFO_order", "fifo_script"]\n'
        plan, problems = read(self.toml(TOML.replace("[[item]]", source + "[[item]]", 1)))
        self.assertFalse(messages(problems))
        self.assertFalse(any("borrow" in note for note in messages(problems, "warning")))
        model = plan.model
        self.assertEqual(model["item"][0]["uses"], ["FIFO_order", "fifo_script"])
        self.assertEqual(model["item"][0]["test"], [])
        doc = self.root / "plan.json"
        doc.write_text(to_json(model), encoding="utf-8")
        paths = [doc, self.toml(to_toml(model, "copy"), "copy.toml"), self.write_csv(workbook_rows(model))]
        for language in ("en", "ja"):
            path = self.root / f"refs-{language}.xlsx"
            to_xlsx(model, path, headings=language)
            paths.append(path)
        for path in paths:
            with self.subTest(path=path.name):
                copy, errors = read(path)
                self.assertEqual(messages(errors), [])
                self.assertEqual(copy.model, model)

    def test_reference_validation(self):
        for value, problem in [('["fifo_order"]', "own test"), ('["unknown"]', "unknown test"),
                               ('["fifo_script", "FIFO_script"]', "twice"), ('["../foo"]', "not a name")]:
            with self.subTest(value=value):
                source = TOML.replace('id = "FIFO-001"', f'id = "FIFO-001"\nuses = {value}')
                _, errors = read(self.toml(source))
                self.assertIn(problem, " ".join(messages(errors)))

    def test_toml_reads_without_problems_and_names_lines(self):
        plan, problems = read(self.toml())
        self.assertEqual(problems.items, [])
        self.assertEqual(plan.model["item"][0]["test"][0]["params"], {"MODE": 3})
        _, problems = read(self.toml(TOML.replace("seeds = [4, 9]", "seeds = [4, 4]")))
        self.assertEqual(messages(problems), ["plan.toml:37: seeds: 4 is written twice"])
        _, problems = read(self.toml(TOML.replace("cpus = 2", "cpus = 2\n  colour = 'red'")))
        self.assertIn("plan.toml:37: test 2 of item 1: the key colour is not known", messages(problems, "warning"))
        _, problems = read(self.toml("[plan\n"))
        self.assertIn("the file cannot be read", messages(problems)[0])

    def test_json_names_paths_and_its_schema(self):
        data = json.loads(to_json(read(self.toml())[0].model))
        data["item"][1]["test"][0]["seeds"] = "4; 9"
        path = self.root / "plan.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        _, problems = read(path)
        self.assertEqual(messages(problems), ['plan.json:$.item[1].test[0]: seeds: "4; 9" needs brackets for a list:'
                                              ' [4; 9]'.replace('"4; 9"', "'4; 9'")])
        data["schema"] = "other/9"
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertIn("plan.json:$: the schema 'other/9' is not kirimasim-regress.plan/1", messages(read(path)[1]))

    def write_csv(self, sheets, encoding="utf-8-sig"):
        for sheet, rows in sheets.items():
            name = "plan.csv" if sheet == "plan" else f"{sheet}.csv"
            with open(self.root / name, "w", encoding=encoding, newline="") as handle:
                csv.writer(handle).writerows([["" if cell is None else cell for cell in row] for row in rows])
        return self.root / "plan.csv"

    def test_csv_reads_utf8_with_a_mark_and_names_the_option_for_another_encoding(self):
        path = self.write_csv(generic_sheets())
        plan, problems = read(path)
        self.assertEqual(problems.items, [])
        self.assertEqual(to_json(plan.model), to_json(read(self.toml())[0].model))
        sheets = generic_sheets()
        sheets["plan"][1][1] = "FIFO が順序を保つ"
        path = self.write_csv(sheets, encoding="cp932")
        self.assertIn("--encoding", messages(read(path)[1])[0])
        plan, problems = read(path, encoding="cp932")
        self.assertEqual(plan.model["item"][0]["title"], "FIFO が順序を保つ")

    @needs_openpyxl
    def test_the_same_plan_in_every_form_gives_the_same_json(self):
        expected = to_json(read(self.toml())[0].model)
        forms = {}
        write_workbook(self.root / "en.xlsx", generic_sheets())
        forms["English headings"] = self.root / "en.xlsx"
        write_workbook(self.root / "ja.xlsx", generic_sheets(JA_HEADINGS))
        forms["Japanese headings"] = self.root / "ja.xlsx"
        team = [["検証項目一覧"], [], ["項目番号", "検証内容", "優先", "参照", "テスト名", "ビルド", "実行スクリプト",
                                    "引数", "シード", "タグ", "CPU", "時間", "MODE", "REGFILE"]] + PLAN_ROWS[1:]
        columns = dict(zip(["id", "title", "priority", "refs", "name", "build", "script", "args", "seeds", "tags",
                            "cpus", "timeout"], team[2]))
        mapping = {"sheet": "検証項目", "header_row": 3, "columns": columns,
                   "sheets": {"builds": "ビルド", "defaults": "既定値", "about": "概要"}}
        team_sheets = {"表紙": [["FIFO"]], "検証項目": team, "ビルド": BUILD_ROWS, "既定値": DEFAULT_ROWS,
                       "概要": ABOUT_ROWS}
        write_workbook(self.root / "team.xlsx", team_sheets)
        lines = ["[mapping]", 'sheet = "検証項目"', "header_row = 3", "", "[mapping.columns]"]
        lines += [f'{field} = "{heading}"' for field, heading in columns.items()]
        lines += ["", "[mapping.sheets]", 'builds = "ビルド"', 'defaults = "既定値"', 'about = "概要"']
        (self.root / "mapping.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")
        rows = [["Field", "Value"], ["sheet", "検証項目"], ["header_row", 3]]
        rows += [[f"columns.{field}", heading] for field, heading in columns.items()]
        rows += [[f"sheets.{sheet}", name] for sheet, name in mapping["sheets"].items()]
        write_workbook(self.root / "team-sheet.xlsx", {**team_sheets, "mapping": rows})
        forms["mapping sheet"] = self.root / "team-sheet.xlsx"
        forms["CSV"] = self.write_csv(generic_sheets())
        forms["JSON"] = self.root / "plan.json"
        forms["JSON"].write_text(expected, encoding="utf-8")
        for name, path in list(forms.items()) + [("mapping file", self.root / "team.xlsx")]:
            with self.subTest(form=name):
                plan, problems = read(path, mapping=self.root / "mapping.toml" if name == "mapping file" else None)
                self.assertEqual(messages(problems, "error"), [])
                self.assertEqual(to_json(plan.model), expected)

    @needs_openpyxl
    def test_measurement_rules_round_trip_in_each_plan_format(self):
        declaration = ('measurements = { manifest = "results/measured.json", rules = ['
                       '{ name = "rise", unit = "s", min = "1.2e-8", max = "1.2e-8" }, '
                       '{ name = "delay", unit = "ns", target = "2.6", tolerance = "0.01" }] }\n')
        plan, problems = read(self.toml(TOML + declaration))
        self.assertEqual(messages(problems), [])
        model = plan.model
        self.assertEqual(model["item"][1]["test"][0]["measurements"]["rules"][0]["min"], "1.2e-8")
        paths = [self.toml(to_toml(model, "master.xlsx"), "copy.toml")]
        json_path = self.root / "plan.json"
        json_path.write_text(to_json(model), encoding="utf-8")
        paths.append(json_path)
        for language in ("en", "ja"):
            path = self.root / f"measurements-{language}.xlsx"
            to_xlsx(model, path, headings=language)
            paths.append(path)
        paths.append(self.write_csv(workbook_rows(model)))
        for path in paths:
            with self.subTest(path=path.name):
                loaded, issues = read(path)
                self.assertEqual(messages(issues), [])
                self.assertEqual(to_json(loaded.model), to_json(model))

    @needs_openpyxl
    def test_formal_rules_round_trip_in_each_plan_format(self):
        declaration = ('formal = { manifest = "proof/formal.json", rules = ['
                       '{ check = "depth4-proof/ap_data", expect = ["proven"] }, '
                       '{ check = "depth4-bmc", expect = ["proven", "bounded"], min_depth = 12 }, '
                       '{ check = "mutation1", expect = ["violated"] }] }\n')
        plan, problems = read(self.toml(TOML + declaration))
        self.assertEqual(messages(problems), [])
        model = plan.model
        self.assertEqual(model["item"][1]["test"][0]["formal"]["rules"][1]["min_depth"], 12)
        paths = [self.toml(to_toml(model, "master.xlsx"), "copy.toml")]
        json_path = self.root / "plan.json"
        json_path.write_text(to_json(model), encoding="utf-8")
        paths.append(json_path)
        for language in ("en", "ja"):
            path = self.root / f"formal-{language}.xlsx"
            to_xlsx(model, path, headings=language)
            paths.append(path)
        paths.append(self.write_csv(workbook_rows(model)))
        for path in paths:
            with self.subTest(path=path.name):
                loaded, issues = read(path)
                self.assertEqual(messages(issues), [])
                self.assertEqual(to_json(loaded.model), to_json(model))

    @needs_openpyxl
    def test_exit_codes_of_a_runner_round_trip_in_each_plan_format(self):
        plan, problems = read(self.toml(TOML + "error_exit_codes = [3]\nbuild_exit_codes = [4, 5]\n"))
        self.assertEqual(messages(problems), [])
        model = plan.model
        self.assertEqual(model["item"][1]["test"][0]["build_exit_codes"], [4, 5])
        paths = [self.toml(to_toml(model, "master.xlsx"), "copy.toml")]
        for language in ("en", "ja"):
            path = self.root / f"codes-{language}.xlsx"
            to_xlsx(model, path, headings=language)
            paths.append(path)
        paths.append(self.write_csv(workbook_rows(model)))
        for path in paths:
            with self.subTest(path=path.name):
                loaded, issues = read(path)
                self.assertEqual(messages(issues), [])
                self.assertEqual(to_json(loaded.model), to_json(model))

    def test_formal_rules_that_a_plan_refuses(self):
        cases = {
            '{ check = "a", expect = ["unknown"] }': "never satisfy a rule",
            '{ check = "a", expect = ["bounded"] }': "give min_depth",
            '{ check = "a", expect = ["proven"], min_depth = 3 }': "min_depth applies only",
            '{ check = "a", expect = ["bounded"], min_depth = -1 }': "whole number of at least 0",
            '{ check = "a", expect = [] }': "nonempty list",
            '{ check = "a", expect = ["proved"] }': "a status is one of",
            '{ check = "a/../b", expect = ["proven"] }': "is not a name",
            '{ check = "a", expect = ["proven"] }, { check = "a", expect = ["violated"] }': "duplicate formal rule",
        }
        for rules, message in cases.items():
            with self.subTest(rules=rules):
                _, problems = read(self.toml(TOML + f'formal = {{ manifest = "f.json", rules = [{rules}] }}\n'))
                self.assertTrue(any(message in text for text in messages(problems, "error")), messages(problems))
        _, problems = read(self.toml(TOML + 'formal = { manifest = "../f.json" }\n'))
        self.assertTrue(any("relative file path" in text for text in messages(problems, "error")))

    @needs_openpyxl
    def test_cells_by_the_rules_of_the_plan(self):
        sheets = generic_sheets()
        sheets["plan"][1][9] = "=1+1"                      # a formula without a stored value
        sheets["plan"][2][8] = datetime.datetime(2026, 1, 3)  # what Excel makes of 1-3
        sheets["plan"][2][1] = "Another title"               # an item's value that differs in a later row
        sheets["plan"].append([None, None, None, None, None, None, None, "+X=1"])  # a test without a name
        sheets["plan"][0].append("Colour")                    # a column that is not known
        write_workbook(self.root / "cells.xlsx", sheets)
        _, problems = read(self.root / "cells.xlsx")
        errors = messages(problems)
        self.assertIn("cells.xlsx:plan!J2: tags: the formula has no stored value; open the workbook in Excel and "
                      "save it", errors)
        self.assertIn("cells.xlsx:plan!I3: seeds: a date or time cell is not read (Excel turns text such as 1-3 "
                      "into a date)", errors)
        self.assertIn("cells.xlsx:plan!B3: title: the item's value differs from that of its first row", errors)
        self.assertIn("cells.xlsx:plan!A5: the row has values of a test but no test name", errors)
        self.assertIn("cells.xlsx:plan!O1: the column 'Colour' is not known; it is kept for the report",
                      messages(problems, "warning"))

    @needs_openpyxl
    def test_merged_and_hidden_rows_and_declared_columns(self):
        book = write_workbook(self.root / "merged.xlsx", generic_sheets())
        sheet = book["plan"]
        sheet.merge_cells("A2:A3")
        sheet.row_dimensions[3].hidden = True
        book.save(self.root / "merged.xlsx")
        plan, problems = read(self.root / "merged.xlsx")
        self.assertEqual(messages(problems), [])
        self.assertEqual([len(item["test"]) for item in plan.model["item"]], [2, 1])
        sheets = generic_sheets()
        sheets["defaults"] = DEFAULT_ROWS[:-1] + [["input_columns", "MEMFILE"]]
        write_workbook(self.root / "declared.xlsx", sheets)
        self.assertIn("declared.xlsx:plan: the sheet plan has no column 'MEMFILE'", messages(read(self.root /
                                                                                              "declared.xlsx")[1]))

    @needs_openpyxl
    def test_a_first_row_without_an_id_and_a_mapping_that_misses(self):
        sheets = generic_sheets()
        sheets["plan"][1][0] = None
        write_workbook(self.root / "noid.xlsx", sheets)
        self.assertIn("noid.xlsx:plan!A2: the row belongs to no item: the first row needs an ID",
                      messages(read(self.root / "noid.xlsx")[1]))
        (self.root / "bad.toml").write_text('[mapping]\nsheet = "none"\ncolour = 1\n', encoding="utf-8")
        self.assertIn("the mapping does not know colour", messages(read(self.root / "noid.xlsx",
                                                                        mapping=self.root / "bad.toml")[1])[0])
        write_workbook(self.root / "nosheet.xlsx", {"Sheet": [["x"]]})
        errors = messages(read(self.root / "nosheet.xlsx")[1])
        self.assertEqual([e for e in errors if "has no sheet" in e or "mapping names" in e],
                         ["nosheet.xlsx: the workbook has no sheet 'plan'"])
        (self.root / "bad.toml").write_text('[mapping]\nsheet = "none"\n', encoding="utf-8")
        self.assertIn("noid.xlsx: the mapping names the sheet 'none', which is not there",
                      messages(read(self.root / "noid.xlsx", mapping=self.root / "bad.toml")[1]))


class CheckTests(unittest.TestCase):
    def check(self, text, paths=None, root=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.toml"
            path.write_text(text, encoding="utf-8")
            return read(path, paths=paths, root=root)[1]

    def test_errors_across_the_plan(self):
        cases = [
            (TOML.replace('name = "fifo_overflow"', 'name = "FIFO_ORDER"'), "the test name FIFO_ORDER is used twice"),
            (TOML.replace('id = "FIFO-002"', 'id = "fifo-001"'), "the item ID fifo-001 is used twice"),
            (TOML.replace('script = "run.py"', 'script = "run.py"\n  build = "fifo_tb"'),
             "a test has either a build or a script"),
            (TOML.replace('build = "fifo_tb"\n  seeds = [4, 9]', 'build = "other"\n  seeds = [4, 9]'),
             "the build other is not defined"),
            (TOML.replace('name = "fifo"\n', ""), "plan: the plan needs a name"),
            (TOML.replace('"{uvm_home}"', '"{a,b}"'), "has a brace that does not make a name"),
            (TOML.replace('"{uvm_home}"', '"{seed}"'), "{seed} is filled by the tool only in seed_arg"),
            (TOML.replace('"{uvm_home}"', '"{oss_home}"'), "the configuration does not define the path {oss_home}"),
            (TOML.replace('timeout = "10m"', 'timeout = "10"'), "timeout: '10' is not a time limit"),
            (TOML.replace("cpus = 2", "cpus = 0"), "cpus: 0 is out of its range: 1 or more"),
            (TOML + "error_exit_codes = [3]\nbuild_exit_codes = [3]\n",
             "the exit code 3 stands in more than one of pass.exit_codes, error_exit_codes and build_exit_codes"),
            (TOML + "error_exit_codes = [0]\n", "the exit code 0 stands in more than one of"),
            (TOML.replace('build = "fifo_tb"\n  seeds = [4, 9]', 'build = "fifo_tb"\n  error_exit_codes = [3]'),
             "error_exit_codes is for runner scripts"),
        ]
        for text, message in cases:
            with self.subTest(message=message):
                self.assertTrue(any(message in m for m in messages(self.check(text))), messages(self.check(text)))

    def test_warnings(self):
        cases = [
            (TOML.replace('timeout = "10m"\n', "").replace('  timeout = "90s"\n', ""), "the test has no time limit"),
            (TOML + '\n[[item]]\nid = "FIFO-003"\n', "item FIFO-003: the item has no test"),
            (TOML.replace('param_arg = "+{name}={value}"\n', ""), "parameters and no rule to pass them"),
            (TOML.replace('input_arg = "+{name}={path}"\n', ""), "the settings files REGFILE have no rule"),
            (TOML.replace('timeout = "90s"', 'timeout = "90s"\n  skip = "no licence"\n  known_issue = "#12"'),
             "the test has both skip and known_issue; skip wins"),
            (TOML.replace('priority = 1', 'priority = 1\ncoverage = { goals = [] }'), "coverage has no goals"),
        ]
        for text, message in cases:
            with self.subTest(message=message):
                self.assertTrue(any(message in m for m in messages(self.check(text), "warning")))
        with tempfile.TemporaryDirectory() as directory:
            self.assertTrue(any("the settings file REGFILE (regs/mode3.hex) does not exist yet" in m
                                for m in messages(self.check(TOML, root=directory), "warning")))


class ConfigTests(unittest.TestCase):
    def test_places_order_and_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            (root / "plans").mkdir()
            (root / "kirimasim-regress.toml").write_text('[run]\njobs = 4\n[paths]\nuvm_home = "third_party/uvm"\n',
                                                         encoding="utf-8")
            personal = root / "personal.toml"
            personal.write_text('[run]\njobs = 8\n[paths]\nuvm_home = "/opt/uvm"\n', encoding="utf-8")
            plan = root / "plans/plan.toml"
            settings = config.load(plan, environ={})
            self.assertEqual(settings.get("run.jobs"), 4)
            self.assertEqual(settings.paths["uvm_home"], str(root.resolve() / "third_party/uvm"))
            settings = config.load(plan, environ={config.ENVIRONMENT: str(personal)})
            self.assertEqual((settings.get("run.jobs"), settings.paths["uvm_home"]), (8, "/opt/uvm"))
            other = root / "other.toml"
            other.write_text("[run]\njobs = 2\n", encoding="utf-8")
            settings = config.load(plan, str(other), {"run.jobs": 16}, environ={config.ENVIRONMENT: str(personal)})
            self.assertEqual(settings.get("run.jobs"), 16)
            self.assertIn("run.jobs = 16  (argument)", settings.lines())
            for text, message in (("[run]\ncolour = 1\n", "the key run.colour is not known"),
                                  ("[colour]\nx = 1\n", "the key colour is not known"),
                                  ('[paths]\nseed = "/x"\n', "{seed} is reserved"),
                                  ('[paths]\nroot = "/x"\n', "{root} is a name of the tool"),
                                  ('[paths]\nout = "/x"\n', "{out} is a name of the tool"),
                                  ("[run]\njobs = 0\n", "run.jobs: 0 is out of its range")):
                other.write_text(text, encoding="utf-8")
                with self.subTest(message=message), self.assertRaisesRegex(config.ConfigError, message):
                    config.load(plan, str(other), environ={})
            with self.assertRaisesRegex(config.ConfigError, "does not exist"):
                config.load(plan, str(root / "missing.toml"), environ={})

    def test_the_search_stops_at_the_top_of_the_work_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "kirimasim-regress.toml").write_text("[run]\njobs = 4\n", encoding="utf-8")
            (root / "repo/.git").mkdir(parents=True)
            self.assertIsNone(config.project_file(root / "repo"))
            self.assertEqual(config.project_file(root), root.resolve() / "kirimasim-regress.toml")


class CommandTests(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(list(map(str, args)))
        return code, out.getvalue(), err.getvalue()

    def test_validate_and_export(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            (root / "kirimasim-regress.toml").write_text('[paths]\nuvm_home = "/opt/uvm"\n', encoding="utf-8")
            plan = root / "plan.toml"
            plan.write_text(TOML, encoding="utf-8")
            old = os.environ.pop(config.ENVIRONMENT, None)
            try:
                code, out, _ = self.run_cli("plan", "validate", plan, "--settings", "--config", root /
                                            "kirimasim-regress.toml")
                self.assertEqual(code, 0, out)
                self.assertIn("paths.uvm_home = '/opt/uvm'", out)
                self.assertTrue(out.endswith("plan.toml: 2 items, 3 tests, 6 runs; 0 errors, 1 warning\n"), out)
                code, _, err = self.run_cli("plan", "export", plan)
                self.assertEqual((code, err.strip()),
                                 (2, "error: the TOML copy is written from a workbook; for another form give "
                                     "--json or --xlsx"))
                code, _, _ = self.run_cli("plan", "export", plan, "--json", "--out", root / "plan.json")
                self.assertEqual(code, 0)
                self.assertEqual((root / "plan.json").read_text(encoding="utf-8"),
                                 to_json(read(plan)[0].model))
                plan.write_text(TOML.replace("cpus = 2", "cpus = 0"), encoding="utf-8")
                code, out, _ = self.run_cli("plan", "validate", plan)
                self.assertEqual(code, 2)
                code, _, err = self.run_cli("plan", "export", plan, "--json", "--out", root / "bad.json")
                self.assertEqual(code, 2)
                self.assertFalse((root / "bad.json").exists())
            finally:
                if old is not None:
                    os.environ[config.ENVIRONMENT] = old

    def test_the_installed_command_runs_plan_validate(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
        result = subprocess.run([sys.executable, "-m", "kirimasim_regress", "plan", "validate", "missing.toml"],
                                capture_output=True, text=True, env=env, cwd=ROOT)
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing.toml: error: the plan does not exist", result.stdout)


if __name__ == "__main__":
    unittest.main()
