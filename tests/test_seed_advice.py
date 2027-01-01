# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Seed advice preserves cumulative credit, fixed tests and primary failures."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402

PLAN = """
[plan]
name = "Seed advice"
[defaults]
seed_arg = "--seed {seed}"
wave_arg = ["--wave"]
timeout = "15s"
[[item]]
id = "root"
coverage.goals = [{goal = "depth", hits = 3}, {goal = "overlap"}]
[[item.test]]
name = "sample"
script = "runner.py"
seeds = 4
log_coverage.stdout = true
[[item.test]]
name = "stress"
script = "runner.py"
seeds = [7]
log_coverage.stdout = true
"""
RUNNER = """
import argparse
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument("--seed", type=int)
parser.add_argument("--wave", action="store_true")
args = parser.parse_args()
for goal in {1: ("depth", "overlap"), 2: ("depth", "depth"), 3: ("overlap",)}.get(args.seed, ()):
    print("COVER", goal)
if args.seed == 1 and not args.wave and Path("fail").exists():
    print("first failure")
    raise SystemExit(1)
"""


class SeedAdviceTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.plan = self.root / "plan.toml"
        self.plan.write_text(PLAN, encoding="utf-8")
        self.config = self.root / "config.toml"
        self.config.touch()
        (self.root / "runner.py").write_text(RUNNER, encoding="utf-8")
        self.out = self.root / "run"

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = cli.main(list(map(str, args)))
        return code, out.getvalue(), err.getvalue()

    def run_plan(self, expected):
        status, _, error = self.invoke("run", self.plan, "--out", self.out, "--config", self.config,
                                       "--coverage", "--wave-rerun", "-j", 4)
        self.assertEqual(status, expected, error)

    def advice(self):
        status, out, error = self.invoke("seeds", self.out, "--json")
        self.assertEqual(status, 0, error)
        return json.loads(out)

    def test_shared_goals_keep_the_owner_seed_and_one_measurement(self):
        self.plan.write_text(PLAN + '''
[[item]]
id = "shared"
uses = ["sample", "stress"]
coverage.goals = [{goal = "depth", hits = 3}, {goal = "overlap"}]
''', encoding="utf-8")
        self.run_plan(0)
        evidence = json.loads((self.out / "coverage/coverage.json").read_bytes())
        self.assertEqual(len(evidence["observations"]), 5)
        self.assertEqual(len(evidence["goals"]), 4)
        self.assertEqual(evidence["goals"][0]["evidence"], evidence["goals"][2]["evidence"])
        saved = self.advice()
        self.assertEqual(len(saved["ranked"]), 5)
        self.assertEqual([(row["item"], row["seed"]) for row in saved["candidate"]], [("root", 7), ("root", 1), ("root", 2)])

    def test_candidate_keeps_cumulative_hits_and_fixed_stress(self):
        self.run_plan(0)
        results = (self.out / "results.jsonl").read_bytes()
        saved = self.advice()
        self.assertEqual(saved["schema"], "kirimasim-regress.seeds/1")
        self.assertEqual([(row["seed"], row["unique_units"]) for row in saved["ranked"]],
                         [(2, 2), (1, 1), (3, 0), (4, 0), (7, 0)])
        self.assertEqual([(row["seed"], row["fixed"]) for row in saved["candidate"]],
                         [(7, True), (1, False), (2, False)])
        self.assertEqual(results, (self.out / "results.jsonl").read_bytes())
        coverage = self.out / "coverage/coverage.json"
        data = json.loads(coverage.read_bytes())
        data["goals"] = [goal for goal in data["goals"] if goal["goal"] != "depth"]
        coverage.write_text(json.dumps(data), encoding="utf-8")
        saved = self.advice()
        self.assertIsNone(saved["candidate"])
        self.assertIn("some required log coverage goals are missing or unmet", saved["notes"])

    def test_passing_diagnostic_gives_no_credit_for_failed_seed(self):
        (self.root / "fail").touch()
        self.run_plan(1)
        saved = self.advice()
        self.assertIsNone(saved["candidate"])
        self.assertEqual([(row["seed"], row["class"]) for row in saved["failed"]], [(1, "fail")])
        self.assertIn("first failure", saved["failed"][0]["first_error"])
        self.assertEqual([(row["seed"], row["unique_units"]) for row in saved["ranked"]],
                         [(2, 2), (3, 1), (4, 0), (7, 0)])
        self.assertIn("some primary attempts did not pass", saved["notes"])


if __name__ == "__main__":
    unittest.main()
