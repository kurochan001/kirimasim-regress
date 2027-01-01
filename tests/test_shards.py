# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The primary test and seed pair is the scheduling unit on independent workers."""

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
name = "Divided"
[defaults]
seed_arg = "--seed={seed}"
timeout = "15s"
[[item]]
id = "owner"
priority = 2
[[item.test]]
name = "multi"
script = "runner.py"
seeds = [5, 1, 7]
[[item]]
id = "user"
priority = 1
uses = ["multi"]
[[item.test]]
name = "basic"
script = "runner.py"
"""


class ShardTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.plan = self.root / "plan.toml"
        self.plan.write_text(PLAN, encoding="utf-8")
        self.config = self.root / "empty.toml"
        self.config.touch()
        (self.root / "runner.py").write_text("print('PASS')\n", encoding="utf-8")

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as output, redirect_stderr(StringIO()) as errors:
            status = cli.main([str(arg) for arg in args])
        return status, output.getvalue(), errors.getvalue()

    def start(self, name, *args, expected=0):
        out = self.root / name
        status, _, error = self.invoke("run", self.plan, "--config", self.config, "--out", out, "-j", 2, *args)
        self.assertEqual(status, expected, error)
        return out

    @staticmethod
    def rows(out):
        return [json.loads(line) for line in (out / "results.jsonl").read_bytes().splitlines()]

    def test_parts_follow_priority_then_plan_order_without_duplicate_credit(self):
        expected = [[("basic", None), ("multi", 1)], [("multi", 5), ("multi", 7)]]
        for index, pairs in enumerate(expected, 1):
            out = self.start(f"part{index}", "--item", "user", "--shard", f"{index}/2")
            jobs = json.loads((out / "regression.json").read_bytes())["shard"]
            self.assertEqual((jobs["index"], jobs["count"], jobs["total"]), (index, 2, 4))
            self.assertEqual([(row["test"], row["seed"]) for row in jobs["jobs"]], pairs)
            self.assertCountEqual([(row["test"], row["seed"]) for row in self.rows(out)], pairs)
            lines = (out / "summary.md").read_text(encoding="utf-8")
            self.assertIn("| user | not run |", lines)
            self.assertIn("| owner | not run |", lines)
            self.assertEqual(self.invoke("report", out)[0], 0)
            self.assertEqual(self.invoke("triage", out)[0], 0)

    def test_empty_slot_and_explicit_master(self):
        out = self.start("empty", "--shard", "6/6")
        self.assertEqual(self.rows(out), [])
        self.assertEqual(self.invoke("report", out)[0], 0)
        self.plan.write_text(PLAN.replace("[5, 1, 7]", "3"), encoding="utf-8")
        args = ("--random-seeds", "--master-seed", 23)
        ordinary = self.start("one", *args)
        trials = [self.start(f"part{i}", *args, "--shard", f"{i}/3") for i in range(1, 4)]
        self.assertCountEqual([(r["test"], r["seed"]) for x in trials for r in self.rows(x)],
                              [(r["test"], r["seed"]) for r in self.rows(ordinary)])
        self.assertNotIn("shard", json.loads((ordinary / "regression.json").read_bytes()))

    def test_invalid_choices_and_stale_assignments_are_rejected(self):
        for args in [("0/2",), ("3/2",), ("2",), ("2/0",), ("1/2", "--random-seeds"),
                     ("1/2", "--until-goals"), ("1/2", "--rerun", "absent")]:
            code, _, error = self.invoke("run", self.plan, "--config", self.config, "--list", "--shard", *args)
            self.assertEqual(code, 2, args)
            self.assertIn("shard", error)
        out = self.start("saved", "--shard", "1/2")
        file = out / "regression.json"
        metadata = json.loads(file.read_bytes())
        metadata["shard"]["jobs"][1]["seed"] = 7
        file.write_text(json.dumps(metadata), encoding="utf-8")
        self.assertEqual(self.invoke("report", out)[0], 2)


if __name__ == "__main__":
    unittest.main()
