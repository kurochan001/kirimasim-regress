# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of M1d: the TOML copy, plan check, plan dump and plan export --xlsx (docs/notes/m1d-proposal.md).

    python3 -m unittest discover -s tests
"""

import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.plan.check import Problems  # noqa: E402
from kirimasim_regress.plan.export import dump, to_toml, workbook_rows  # noqa: E402
from kirimasim_regress.plan.model import digest, to_json  # noqa: E402
from kirimasim_regress.plan.read import read_plan  # noqa: E402

needs_openpyxl = unittest.skipUnless(importlib.util.find_spec("openpyxl"), "openpyxl is not installed")

# A plan with every kind of value that the generic layout holds.
PLAN = """\
[plan]
name = "every kind"
source = { seed = 17, profile = "smoke" }

[defaults]
first_seed = 10
timeout = "10m"
pass.exit_codes = [0]
pass.forbid = ['^ERROR', '^UVM_ERROR(?! :)', 'a\\\\;b']
param_arg = "+{name}={value}"
input_arg = "+{name}={path}"
params = { UVM_VERBOSITY = "UVM_LOW" }
env = { LM_LICENSE_FILE = "1717@licence" }
input_copy = { MEMFILE = "mem.hex" }

[[build]]
name = "fifo_tb"
simulator = "kirimasim"
files = ["-f", "fifo tb.f"]
top = "tb"
fail_on_error = false

[[item]]
id = "FIFO-001"
title = "FIFO keeps order\\nunder back-pressure"
priority = 1
refs = ["SPEC-3.2", "SPEC-4"]
owner = "a team"
notes = "=starts like a formula"
coverage = { goals = "fifo_cg 100%" }

  [[item.test]]
  name = "fifo_order"
  build = "fifo_tb"
  args = ["+N=1000", "+NAME=a b"]
  seeds = 3
  tags = ["smoke", "nightly"]
  params = { MODE = 3, RATE = 1.5, FAST = true }
  inputs = { REGFILE = "regs/mode3.hex" }
  known_issue = "#12"
  known_error = "overflow"

  [[item.test]]
  name = "fifo_overflow"
  build = "fifo_tb"
  seeds = [4, 9]
  cpus = 2
  pass.exit_codes = [0, 3]
  skip = "waits for a fix"

[[item]]
id = "FIFO-002"
"""


class CopyTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name).resolve()

    def tearDown(self):
        self.directory.cleanup()

    def read(self, path):
        problems = Problems()
        plan = read_plan(path, problems)
        self.assertEqual([str(p) for p in problems.errors], [])
        return plan

    def source(self):
        path = self.root / "source.toml"
        path.write_text(PLAN, encoding="utf-8")
        return self.read(path)

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()

    def test_the_copy_reads_back_as_the_same_plan_and_is_deterministic(self):
        plan = self.source()
        copy = to_toml(plan.model, "plan.xlsx")
        self.assertEqual(copy, to_toml(plan.model, "plan.xlsx"))
        self.assertIn(f"# Digest of the plan: sha256:{digest(plan.model)}\n", copy)
        self.assertIn("# FIFO-001: FIFO keeps order under back-pressure\n[[item]]\n", copy)
        tomllib.loads(copy)
        path = self.root / "copy.toml"
        path.write_text(copy, encoding="utf-8")
        self.assertEqual(to_json(self.read(path).model), to_json(plan.model))

    @needs_openpyxl
    def test_a_workbook_from_the_copy_gives_the_copy_again(self):
        model = self.source().model
        path = self.root / "clean.toml"
        path.write_text(to_toml(model, "plan.xlsx"), encoding="utf-8")
        for headings in ("en", "ja"):
            with self.subTest(headings=headings):
                folder = self.root / f"clean-{headings}"
                folder.mkdir()
                code, _, err = self.cli("plan", "export", path, "--xlsx", folder / "plan.xlsx", "--headings", headings)
                self.assertEqual(code, 0, err)
                again = self.read(folder / "plan.xlsx")
                self.assertEqual(digest(again.model), digest(model))
                self.assertEqual(self.cli("plan", "export", folder / "plan.xlsx")[0], 0)
                self.assertEqual((folder / "plan.toml").read_text(encoding="utf-8"), path.read_text(encoding="utf-8"))
                self.assertEqual(dump(again.model), dump(model))

    @needs_openpyxl
    def test_a_blank_cell_cannot_clear_inherited_runner_arguments(self):
        plan, out = self.root / "waves.toml", self.root / "copy.xlsx"
        template = """[plan]
name = "waveform"
[defaults]
{defaults}
[[item]]
id = "A"
title = "One runner"
[[item.test]]
name = "probe"
script = "runner.py"
{override}
"""
        for key in ("args", "wave_arg"):
            default = f'{key} = ["--waves"]'
            for headings in ("en", "ja"):
                with self.subTest(key=key, headings=headings):
                    out.write_bytes(b"earlier workbook")
                    plan.write_text(template.format(defaults=default, override=f"{key} = []"), encoding="utf-8")
                    code, _, error = self.cli("plan", "export", plan, "--xlsx", out, "--headings", headings)
                    self.assertEqual(code, 2)
                    self.assertIn(f"test probe: {key}", error)
                    self.assertIn("defaults", error)
                    self.assertEqual(out.read_bytes(), b"earlier workbook")
                    self.assertFalse(list(self.root.glob("*.tmp.xlsx")))
            for defaults, override, expected in ((default, "", ["--waves"]), (default, f'{key} = ["--trace"]', ["--trace"]),
                                                 ("", f"{key} = []", [])):
                with self.subTest(key=key, override=override):
                    plan.write_text(template.format(defaults=defaults, override=override), encoding="utf-8")
                    code, _, error = self.cli("plan", "export", plan, "--xlsx", out)
                    self.assertEqual(code, 0, error)
                    model = self.read(out).model
                    test = model["item"][0]["test"][0]
                    self.assertEqual(test.get(key, model["defaults"].get(key, [])), expected)

    def test_values_that_the_generic_layout_cannot_hold(self):
        model = self.source().model
        model["item"][0]["test"][0]["env"] = {"X": "1"}
        with self.assertRaisesRegex(ValueError, "fifo_order: its own env cannot stand in a column"):
            workbook_rows(model)
        model["item"][0]["test"][0].pop("env")
        model["item"][0]["coverage"] = {"goals": [{"group": "fifo_cg", "percent": 101}]}
        with self.assertRaisesRegex(ValueError, "FIFO-001: its coverage cannot stand in a coverage goal cell"):
            workbook_rows(model)

    @needs_openpyxl
    def test_plan_check_and_a_stale_copy_at_run_time(self):
        model = self.source().model
        model["item"][0]["test"][0].pop("env", None)
        source = self.root / "plan.toml"
        source.write_text(to_toml(model, "plan.xlsx"), encoding="utf-8")
        workbook = self.root / "work" / "plan.xlsx"
        workbook.parent.mkdir()
        self.assertEqual(self.cli("plan", "export", source, "--xlsx", workbook)[0], 0)
        code, out, _ = self.cli("plan", "check", workbook)
        self.assertEqual((code, out), (1, f"{workbook.with_suffix('.toml')}: missing; run plan export plan.xlsx\n"))
        self.assertEqual(self.cli("plan", "export", workbook)[0], 0)
        self.assertEqual(self.cli("plan", "check", workbook)[0], 0)
        copy = workbook.with_suffix(".toml")
        copy.write_text(copy.read_text(encoding="utf-8").replace('timeout = "10m"', 'timeout = "20m"'),
                        encoding="utf-8")
        code, out, _ = self.cli("plan", "check", workbook)
        self.assertEqual(code, 1)
        self.assertIn("stale", out)
        (self.root / "work/.git").mkdir()
        code, _, err = self.cli("run", workbook, "--list")
        self.assertIn("warning: plan.toml is stale", err)
        broken = self.root / "broken.toml"
        broken.write_text(PLAN.replace("cpus = 2", "cpus = 0"), encoding="utf-8")
        self.assertEqual(self.cli("plan", "check", broken)[0], 2)

    def test_the_dump_orders_items_and_tests(self):
        lines = dump(self.source().model).splitlines()
        self.assertEqual(len(lines), 7)  # the plan, the defaults, one build, two items and two tests
        self.assertEqual(lines[0], "plan name='every kind' source.profile=smoke source.seed=17")
        self.assertEqual(lines[2], "build fifo_tb simulator=kirimasim files='-f '\"'\"'fifo tb.f'\"'\"'' top=tb "
                                   "fail_on_error=false")
        self.assertTrue(lines[3].startswith("item FIFO-001 'FIFO keeps order\\nunder back-pressure' priority=1"))
        self.assertEqual([line.split()[1] for line in lines if line.startswith("  test ")],
                         ["fifo_order", "fifo_overflow"])
        self.assertEqual(lines[6], "item FIFO-002")

    @needs_openpyxl
    def test_the_dump_is_git_text_conversion(self):
        model = self.source().model
        model["item"][0]["test"][0].pop("env", None)
        source = self.root / "plan.toml"
        source.write_text(to_toml(model, "plan.xlsx"), encoding="utf-8")
        repo = self.root / "repo"
        (repo / "plans").mkdir(parents=True)
        self.assertEqual(self.cli("plan", "export", source, "--xlsx", repo / "plans/plan.xlsx")[0], 0)
        env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
        tool = f"{sys.executable} -m kirimasim_regress plan dump"

        def git(*args):
            return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env={
                **env, "PYTHONPATH": str(ROOT / "src")}, check=True).stdout

        git("init", "-q")
        (repo / ".gitattributes").write_text("plans/*.xlsx diff=kirimasim-plan\n", encoding="utf-8")
        git("config", "diff.kirimasim-plan.textconv", tool)
        git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A")
        git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
            "commit", "-qm", "plan")
        model["item"][0]["test"][0]["seeds"] = 5
        source.write_text(to_toml(model, "plan.xlsx"), encoding="utf-8")
        self.assertEqual(self.cli("plan", "export", source, "--xlsx", repo / "plans/plan.xlsx")[0], 0)
        diff = git("diff")
        self.assertIn("-  test fifo_order", diff)
        self.assertIn("seeds=5", diff)


if __name__ == "__main__":
    unittest.main()
