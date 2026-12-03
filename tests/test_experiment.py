# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Run evidence is recorded only from declared sources and confined manifests."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from test_adapters import STAND_INS  # noqa: E402

RUNNER_PLAN = """
[plan]
name = "Script identity fixture"
[defaults]
out_arg = "--out"
timeout = "15s"
[[item]]
id = "i"
[[item.test]]
name = "runner"
script = "runner.py"
seeds = [7]
experiment = "identity.json"
"""

RUNNER = '''
import argparse
from hashlib import sha256
import json
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
args.out.mkdir()
path = args.out / "identity.json"
if Path("escape").exists():
    path.symlink_to(Path("version.txt").resolve())
else:
    path.write_text(json.dumps(dict(schema="kirimasim-regress.experiment/1", simulator="fixture",
                                    simulator_version=Path("version.txt").read_text(),
                                    design_fingerprint=sha256(Path("design.txt").read_bytes()).hexdigest())))
raise SystemExit(0 if Path("pass").exists() else 1)
'''


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.plan = self.root / "plan.toml"
        self.config = self.root / "config.toml"
        self.config.write_text("")

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = cli.main(list(map(str, args)))
        return code, out.getvalue(), err.getvalue()

    def run_plan(self, output, expect):
        status, _, error = self.invoke("run", self.plan, "--config", self.config, "--out", output, "-j", 1)
        self.assertEqual(status, expect, error)

    def test_runner_evidence_is_seen_by_diff_without_changing_attempt_verdicts(self):
        self.plan.write_text(RUNNER_PLAN)
        (self.root / "runner.py").write_text(RUNNER)
        (self.root / "design.txt").write_text("declared source inputs")
        (self.root / "version.txt").write_text("Simulator 1.0")
        earlier, later, version, escaped = (self.root / name for name in ("earlier", "later", "version", "escaped"))
        self.run_plan(earlier, 1)
        (self.root / "pass").touch()
        self.run_plan(later, 0)
        status, text, error = self.invoke("diff", earlier, later, "--json")
        self.assertEqual(status, 0, error)
        result = json.loads(text)["verdict_changes"][0]
        self.assertTrue(result["same_seed_discrepancy"])
        (self.root / "version.txt").write_text("Simulator 1.1")
        self.run_plan(version, 0)
        result = json.loads(self.invoke("diff", earlier, version, "--json")[1])["verdict_changes"][0]
        self.assertEqual(result["reasons"], ["simulator version"])
        (self.root / "escape").touch()
        self.run_plan(escaped, 0)
        row = json.loads((escaped / "results.jsonl").read_bytes())
        self.assertIn("outside", row["experiment_error"])
        self.assertNotIn("design_fingerprint", row)
        self.assertEqual(row["class"], "pass")
        self.assertEqual(self.invoke("report", escaped)[0], 0)

    def test_direct_build_records_declared_inputs_and_missing_evidence(self):
        for command in ("iverilog", "vvp"):
            program = self.root / command
            program.write_text(f"#!{sys.executable}\n" + STAND_INS[command])
            program.chmod(0o700)
        self.config.write_text('[simulator.icarus]\ncommand = "./iverilog"\n')
        source = self.root / "declared inputs.svh"
        source.write_text("data\n")
        (self.root / "top.sv").write_text("// print: pass\n")
        self.plan.write_text('''
[plan]
name = "Direct design"
[[build]]
name = "design"
simulator = "icarus"
files = ["top.sv"]
design_inputs = ["top.sv", "declared inputs.svh"]
[[item]]
id = "i"
[[item.test]]
name = "simulation"
build = "design"
timeout = "15s"
''')
        workbook = self.root / "plan.xlsx"
        self.assertEqual(self.invoke("plan", "export", self.plan, "--xlsx", workbook)[0], 0)
        self.assertEqual(self.invoke("plan", "export", self.plan, "--json")[1],
                         self.invoke("plan", "export", workbook, "--json")[1])
        first, second, missing = (self.root / name for name in ("first", "second", "missing"))
        self.run_plan(first, 0)
        original = json.loads((first / "regression.json").read_bytes())["design_fingerprints"]["design"]
        source.write_text("changed\n")
        self.run_plan(second, 0)
        updated = json.loads((second / "regression.json").read_bytes())["design_fingerprints"]["design"]
        self.assertNotEqual(original, updated)
        source.unlink()
        self.run_plan(missing, 0)
        metadata = json.loads((missing / "regression.json").read_bytes())
        self.assertNotIn("design_fingerprints", metadata)
        self.assertIn("declared inputs.svh", metadata["experiment_notes"][0]["message"])


if __name__ == "__main__":
    unittest.main()
