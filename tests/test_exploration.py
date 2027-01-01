# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Bounded seed rounds retain deterministic choices, coverage and first verdicts."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.run.exploration import derive_seed  # noqa: E402

PLAN = """
[plan]
name = "Bounded seed fixture"
[defaults]
seed_arg = "--seed {{seed}}"
timeout = "20s"
[coverage]
explore_rounds = {rounds}
explore_seeds = {seeds}
explore_time = "{wall}"
[[item]]
id = "i"
coverage.goals = [{{goal = "done", hits = {goal}}}]
[[item.test]]
name = "sample"
script = "runner.py"
args = ["sample"]
seeds = 2
log_coverage.stdout = true
[[item.test]]
name = "fixed"
script = "runner.py"
args = ["fixed"]
seeds = [3]
log_coverage.stdout = true
"""
RUNNER = """
import argparse
from pathlib import Path
import time
parser = argparse.ArgumentParser()
parser.add_argument("name")
parser.add_argument("--seed", type=int)
args = parser.parse_args()
if args.name == "sample":
    Path("started").touch()
    if Path("delay").exists():
        time.sleep(float(Path("delay").read_text()))
print("COVER done", flush=True)
if Path("fail").exists() and args.seed == int(Path("fail").read_text()):
    raise SystemExit(1)
"""
FLAGS = ("--random-seeds", "--master-seed", "123", "--coverage", "--until-goals")


class ExplorationTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.plan = self.root / "plan.toml"
        self.config = self.root / "config.toml"
        self.config.write_text('[run]\ngrace = "1s"\n', encoding="utf-8")
        (self.root / "runner.py").write_text(RUNNER, encoding="utf-8")

    def write_plan(self, *, rounds=4, seeds=8, wall="1h", goal=5):
        self.plan.write_text(PLAN.format(rounds=rounds, seeds=seeds, wall=wall, goal=goal), encoding="utf-8")

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = cli.main(list(map(str, args)))
        return code, out.getvalue(), err.getvalue()

    def arguments(self, output, jobs):
        return ("run", self.plan, "--config", self.config, "--out", output, "-j", jobs, *FLAGS)

    def run_plan(self, output, jobs, expected):
        status, _, error = self.invoke(*self.arguments(output, jobs))
        self.assertEqual(status, expected, error)
        return self.read_exploration(output)

    def read_exploration(self, output):
        return json.loads((output / "regression.json").read_bytes())["exploration"]

    def test_rounds_are_deterministic_and_stop_on_cumulative_coverage(self):
        self.write_plan()
        workbook = self.root / "plan.xlsx"
        self.assertEqual(self.invoke("plan", "export", self.plan, "--xlsx", workbook)[0], 0)
        self.assertEqual(self.invoke("plan", "export", self.plan, "--json")[1],
                         self.invoke("plan", "export", workbook, "--json")[1])
        expected = [{"sample": [derive_seed(123, "sample", i) for i in range(k, k + 2)]} for k in (0, 2)]
        for jobs in (1, 4):
            with self.subTest(jobs=jobs):
                output = self.root / f"run-{jobs}"
                saved = self.run_plan(output, jobs, 0)
                self.assertEqual(saved["stop"], "goals reached")
                self.assertEqual([round_["seeds"] for round_ in saved["rounds"]], expected)
                self.assertEqual(saved["seeds_scheduled"], 4)
                self.assertEqual([round_["goals"]["reached"] for round_ in saved["rounds"]], [0, 1])
                rows = [json.loads(line) for line in (output / "results.jsonl").read_bytes().splitlines()]
                self.assertEqual([row["seed"] for row in rows if row["test"] == "fixed"], [3])
                status, _, error = self.invoke("report", output)
                self.assertEqual(status, 0, error)
                self.assertTrue((output / "report.xlsx").is_file())

    def test_triage_checks_the_saved_rounds_including_later_seeds(self):
        self.write_plan()
        out = self.root / "explored"
        self.run_plan(out, 2, 0)
        status, _, error = self.invoke("triage", out, "--json")
        self.assertEqual(status, 0, error)
        file = out / "regression.json"
        data = json.loads(file.read_bytes())
        data["exploration"]["rounds"][-1]["seeds"]["sample"][0] += 1
        file.write_text(json.dumps(data))
        status, output, error = self.invoke("triage", out, "--json")
        self.assertEqual((status, output[:40]), (2, ""))
        self.assertIn("seed", error)

    def test_budgets_and_first_failure(self):
        for index, (limits, reason) in enumerate((
            ({"rounds": 1}, "round budget"), ({"seeds": 3}, "seed budget"), ({"wall": "1s"}, "wall-time budget"),
        )):
            with self.subTest(reason=reason):
                self.write_plan(**limits)
                if reason == "wall-time budget":
                    (self.root / "delay").write_text("1.1", encoding="utf-8")
                saved = self.run_plan(self.root / f"budget-{index}", 4, 1)
                self.assertEqual(saved["stop"], reason)
                self.assertEqual(saved["seeds_scheduled"], 2)
                self.assertEqual(len(saved["rounds"]), 1)
        (self.root / "delay").unlink()
        failed = derive_seed(123, "sample", 0)
        (self.root / "fail").write_text(str(failed), encoding="utf-8")
        self.write_plan()
        output = self.root / "with-failure"
        saved = self.run_plan(output, 4, 1)
        self.assertEqual(saved["stop"], "goals reached")
        self.assertEqual(saved["seeds_scheduled"], 6)
        status, _, error = self.invoke("report", output)
        self.assertEqual(status, 0, error)
        replay = self.root / "replay"
        status, _, error = self.invoke("run", self.plan, "--out", replay, "--rerun", output, "--config", self.config)
        self.assertEqual(status, 1, error)
        row = json.loads((replay / "results.jsonl").read_bytes())
        self.assertEqual((row["test"], row["seed"], row["class"]), ("sample", failed, "fail"))

    def test_rejects_too_small_an_initial_budget_before_creating_output(self):
        self.write_plan(seeds=1)
        output = self.root / "too-small"
        status, _, error = self.invoke(*self.arguments(output, 4))
        self.assertEqual(status, 2)
        self.assertIn("initial round needs 2", error)
        self.assertFalse(output.exists())

    def test_interrupt_stops_after_the_scheduled_round(self):
        self.write_plan()
        (self.root / "delay").write_text("60", encoding="utf-8")
        output = self.root / "interrupted"
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
        with subprocess.Popen([sys.executable, "-m", "kirimasim_regress", *map(str, self.arguments(output, 4))],
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
            try:
                until = time.monotonic() + 20
                while not (self.root / "started").exists() and process.poll() is None and time.monotonic() < until:
                    time.sleep(0.05)
                self.assertTrue((self.root / "started").exists())
                process.send_signal(signal.SIGINT)
                # The macOS process-list scan can be slow on a busy runner.
                _, error = process.communicate(timeout=60)
                self.assertEqual(process.returncode, 130, error.decode())
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.communicate(timeout=15)
        saved = self.read_exploration(output)
        self.assertEqual(saved["stop"], "interrupted")
        self.assertEqual(saved["seeds_scheduled"], 2)
        self.assertEqual(len(saved["rounds"]), 1)
        status, _, error = self.invoke("report", output)
        self.assertEqual(status, 0, error)


if __name__ == "__main__":
    unittest.main()
