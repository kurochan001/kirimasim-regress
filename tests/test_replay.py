# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Replay saved test/seed pairs through the normal runner and report."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.run.regression import derive_seed  # noqa: E402

PLAN = """
[plan]
name = "Replay fixture"
[defaults]
seed_arg = "--seed={seed}"
wave_arg = ["--wave"]
input_arg = "+{name}={path}"
timeout = "15s"
[[item]]
id = "item"
[[item.test]]
name = "alpha"
script = "runner.py"
args = ["{ALPHA}"]
inputs = { DATA = "settings.txt" }
seeds = 2
[[item.test]]
name = "beta"
script = "runner.py"
args = ["{BETA}"]
seeds = 2
known_issue = "case-11"
[[item.test]]
name = "unseeded"
script = "missing.py"
inputs = { DATA = "missing-input.txt" }
[[item.test]]
name = "skipped"
script = "runner.py"
skip = "fixture"
"""

RUNNER = '''
import argparse
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument("fail_seed", type=int)
parser.add_argument("--seed", type=int)
parser.add_argument("--wave", action="store_true")
args, _ = parser.parse_known_args()
raise SystemExit(int(args.seed == args.fail_seed and not args.wave and not Path("fixed").exists()))
'''


class ReplayTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.plan = self.root / "plan.toml"
        self.config = self.root / "config.toml"
        self.earlier = self.root / "earlier"
        self.alpha, self.beta = derive_seed(29, "alpha", 0), derive_seed(29, "beta", 1)
        self.plan.write_text(PLAN.replace("{ALPHA}", str(self.alpha)).replace("{BETA}", str(self.beta)))
        self.config.write_text("")
        (self.root / "settings.txt").write_text("original\n")
        (self.root / "runner.py").write_text(RUNNER)
        status, _, error = self.invoke("run", self.plan, "--random-seeds", "--master-seed", 29, "--wave-rerun",
                                       "--out", self.earlier, "-j", 2)
        self.assertEqual(status, 1, error)

    def invoke(self, *args):
        command = list(map(str, args))
        if command[0] == "run":
            command.extend(["--config", str(self.config)])
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            status = cli.main(command)
        return status, out.getvalue(), err.getvalue()

    def test_saved_random_seeds_and_an_unseeded_error_replay_as_exact_pairs(self):
        source = self.earlier / "results.jsonl"
        previous = source.read_bytes()
        before = [json.loads(line) for line in previous.splitlines()]
        self.assertIn(("alpha", "pass", True), [(row["test"], row["class"], row["wave"]) for row in before])
        self.assertIn(("unseeded", "error", None), [(row["test"], row["class"], row["seed"]) for row in before])
        (self.root / "fixed").touch()
        (self.root / "missing.py").write_text("print('available')\n")
        (self.root / "missing-input.txt").write_text("available\n")
        out = self.root / "replay"
        status, _, error = self.invoke("run", "--rerun", self.earlier, "--root", self.root, "--out", out, "-j", 2)
        self.assertEqual(status, 0, error)
        self.assertEqual(source.read_bytes(), previous)
        meta = json.loads((out / "regression.json").read_bytes())
        self.assertEqual(meta["replay"]["results_sha256"], sha256(previous).hexdigest())
        expected = {("alpha", self.alpha), ("beta", self.beta), ("unseeded", None)}
        rows = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
        self.assertEqual({(entry["test"], entry["seed"]) for entry in meta["replay"]["attempts"]}, expected)
        self.assertEqual({(row["test"], row["seed"]) for row in rows}, expected)
        self.assertTrue(all(row["class"] == "pass" for row in rows))
        self.assertEqual(self.invoke("report", out)[0], 0)
        book = load_workbook(out / "report.xlsx", read_only=True)
        self.addCleanup(book.close)
        tests = {row[1]: row for row in list(book["Tests"].values)[1:]}
        self.assertEqual(tests["alpha"][3], str(self.alpha))
        self.assertEqual(tests["beta"][3], str(self.beta))
        self.assertEqual(tests["skipped"][2], "not selected")

    def test_wave_rerun_warning_uses_replayable_tests_of_the_saved_plan(self):
        earlier = self.root / "without-waves"
        plan = self.plan.read_text().replace('wave_arg = ["--wave"]', "")
        self.plan.write_text(plan + """
[[item.test]]
name = "green"
script = "runner.py"
seeds = 1
args = ["-1"]
""")
        status, _, _ = self.invoke("run", self.plan, "--out", earlier, "--random-seeds", "--master-seed", 29)
        self.assertEqual(status, 1)
        self.plan.unlink()
        status, _, error = self.invoke("run", "--rerun", earlier, "--root", self.root, "--wave-rerun",
                                       "--list", "--test", "alpha", "--test", "green")
        self.assertEqual(status, 0, error)
        warnings = [line for line in error.splitlines() if "--wave-rerun" in line]
        self.assertEqual(len(warnings), 1)
        self.assertIn("warning: alpha: --wave-rerun", warnings[0])
        (self.root / "settings.txt").write_text("changed")
        status, _, error = self.invoke("run", "--rerun", earlier, "--root", self.root, "--wave-rerun",
                                       "--list", "--test", "alpha")
        self.assertEqual(status, 2)
        self.assertNotIn("wave_arg", error)

    def test_triage_uses_the_replayed_pair_instead_of_the_plan_count(self):
        retry = self.root / "pair"
        (self.root / "fixed").touch()
        status, _, error = self.invoke("run", self.plan, "--rerun", self.earlier, "--out", retry, "--test", "alpha")
        self.assertEqual(status, 0, error)
        status, _, error = self.invoke("triage", retry, "--json")
        self.assertEqual(status, 0, error)
        path = retry / "regression.json"
        data = json.loads(path.read_bytes())
        data["replay"]["attempts"][0]["seed"] = self.alpha + 1
        path.write_text(json.dumps(data))
        status, output, error = self.invoke("triage", retry, "--json")
        self.assertEqual((status, output[:40]), (2, ""))
        self.assertIn("unexpected seed", error)

    def test_replay_checks_the_plan_settings_and_filters_before_starting(self):
        out = self.root / "partial"
        (self.root / "fixed").touch()
        status, _, error = self.invoke("run", self.plan, "--rerun", self.earlier, "--out", out, "--test", "alpha")
        self.assertEqual(status, 0, error)
        meta = json.loads((out / "regression.json").read_bytes())
        self.assertEqual(len(meta["replay"]["attempts"]), 1)
        self.assertEqual(meta["replay"]["attempts"][0]["seed"], self.alpha)

        target = self.root / "blocked"
        original = self.plan.read_text()
        self.plan.write_text(original.replace("Replay fixture", "Changed plan"))
        status, _, error = self.invoke("run", self.plan, "--rerun", self.earlier, "--out", target)
        self.assertEqual(status, 2)
        self.assertIn("plan digest", error)
        self.plan.write_text(original)
        (self.root / "settings.txt").write_text("changed\n")
        status, _, error = self.invoke("run", self.plan, "--rerun", self.earlier, "--out", target)
        self.assertEqual(status, 2)
        self.assertIn("does not match the saved SHA-256", error)
        status, _, error = self.invoke("run", self.plan, "--rerun", self.earlier, "--master-seed", 1, "--out", target)
        self.assertEqual(status, 2)
        self.assertIn("uses the saved seeds", error)
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
