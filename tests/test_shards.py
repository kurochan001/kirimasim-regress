# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The primary test and seed pair is the scheduling unit on independent workers."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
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

    def combine(self, name, *parts, expected=0):
        destination = self.root / name
        code, _, error = self.invoke("merge", *parts, "--out", destination)
        self.assertEqual(code, expected, error)
        if expected == 2:
            self.assertFalse(destination.exists())
        return destination

    def test_merge_every_job_or_withhold_a_pass(self):
        ordinary = self.start("ordinary")
        for size in (1, 2, 5):
            parts = [self.start(f"w-{size}-{i}", "--shard", f"{i}/{size}") for i in range(1, size + 1)]
            saved = [(out / "results.jsonl").read_bytes() for out in parts]
            if size > 1:
                missing = self.combine(f"absent-{size}", parts[0], expected=1)
                document = json.loads((missing / "regression.json").read_bytes())
                self.assertFalse(document["finished"])
                self.assertIn(2, document["merge"]["missing"])
                self.assertIn("| user | not run |", (missing / "summary.md").read_text(encoding="utf-8"))
                self.assertEqual(self.invoke("report", missing)[0], 0)
            joined = self.combine(f"combined-{size}", *reversed(parts))
            rows = self.rows(joined)
            self.assertEqual(len(rows), 4)
            self.assertCountEqual([(r["test"], r["seed"], r["class"]) for r in rows],
                                  [(r["test"], r["seed"], r["class"]) for r in self.rows(ordinary)])
            for row in rows:
                self.assertIn(row["source_shard"], range(1, size + 1))
                self.assertIn("PASS", (joined / row["directory"] / "output.log").read_text(encoding="utf-8"))
            self.assertEqual(self.invoke("report", joined)[0], 0)
            self.assertEqual(self.invoke("triage", joined)[0], 0)
            self.assertEqual(self.invoke("diff", ordinary, joined, "--json")[0], 0)
            self.assertEqual([(out / "results.jsonl").read_bytes() for out in parts], saved)

    def test_merge_credits_coverage_again_and_replays_the_original_failure(self):
        sample = PLAN.replace('id = "owner"', 'id = "owner"\ncoverage.goals = [{goal = "tick", hits = 3}]')
        sample = sample.replace('name = "multi"', 'name = "multi"\nlog_coverage.stdout = true')
        self.plan.write_text(sample, encoding="utf-8")
        script = self.root / "runner.py"
        script.write_text("print('COVER tick')\n", encoding="utf-8")
        parts = [self.start(f"w{i}", "--shard", f"{i}/2", "--coverage") for i in (1, 2)]
        combined = self.combine("whole", *parts)
        reference = self.start("reference", "--coverage")
        for out in [combined, reference]:
            data = json.loads((out / "coverage/coverage.json").read_bytes())
            self.assertEqual([g["counted"] for g in data["goals"]], [3])
            self.assertEqual(len(data["observations"]), 3)
        script.write_text("import sys\nraise SystemExit(int('--seed=7' in sys.argv))\n", encoding="utf-8")
        bad = self.start("bad", "--shard", "2/2", "--coverage", expected=1)
        good = self.start("good", "--shard", "1/2", "--coverage")
        failed = self.combine("failed", bad, good, expected=1)
        replay = self.root / "again"
        code, _, error = self.invoke("run", "--rerun", failed, "--root", self.root, "--config", self.config, "--out", replay)
        self.assertEqual(code, 1, error)
        self.assertEqual([(r["test"], r["seed"]) for r in self.rows(replay)], [("multi", 7)])

    def test_refuse_mixed_or_repeated_parts_and_redirected_artifacts(self):
        first = self.start("part1", "--shard", "1/2")
        second = self.start("part2", "--shard", "2/2")
        self.combine("duplicate", first, first, expected=2)
        self.combine("wrong", first, self.start("altered", "--shard", "2/3"), expected=2)
        self.combine("policy", first, self.start("policy1", "--shard", "2/2", "--allow-skipped"), expected=2)
        self.combine("ordinary", first, self.start("plain"), expected=2)
        path = second / "regression.json"
        old = json.loads(path.read_bytes())
        for field, value in (("simulators", {"kirimasim": "changed"}), ("master_seed", 1)):
            path.write_text(json.dumps({**old, field: value}), encoding="utf-8")
            self.combine(f"wrong-{field}", first, second, expected=2)
        path.write_text(json.dumps(old), encoding="utf-8")
        self.assertEqual(self.invoke("merge", first, second, "--out", first)[0], 2)
        data = second / self.rows(second)[0]["directory"] / "out"
        data.mkdir(exist_ok=True)
        (data / "bad").symlink_to(self.config)
        self.combine("linked", first, second, expected=2)

    def test_different_runner_bytes_are_refused_even_if_the_plan_names_match(self):
        first = self.start("initial", "--shard", "1/2")
        (self.root / "runner.py").write_text("print('new build')", encoding="utf-8")
        other = self.start("second", "--shard", "2/2")
        self.combine("stale", first, other, expected=2)

    def test_native_goals_are_scored_from_primary_cases_with_original_thresholds(self):
        from test_kirimasim_code import PLAN as native_plan, RUNNER

        (self.root / "runner.py").write_text(RUNNER, encoding="utf-8")
        self.plan.write_text(native_plan.replace("PROBLEM", "none"), encoding="utf-8")
        series = [self.start(f"s{i}", "--shard", f"{i}/2", "--coverage") for i in (1, 2)]
        ordinary = self.start("direct", "--coverage", expected=1)
        combined = self.combine("united", *series, expected=1)
        for kind in ("functional", "code"):
            evidence = [json.loads((out / f"coverage/{kind}.json").read_bytes()) for out in (ordinary, combined)]
            self.assertEqual(evidence[0]["goals"], evidence[1]["goals"])
            self.assertEqual(len(evidence[0]["observations"]), len(evidence[1]["observations"]))
        self.assertEqual(self.invoke("report", combined)[0], 0)

    def test_interruption_marks_only_absent_attempts_and_never_certifies_the_merge(self):
        first = self.start("part-a", "--shard", "1/2")
        second = self.start("part-b", "--shard", "2/2")
        meta = first / "regression.json"
        meta.write_text(json.dumps({**json.loads(meta.read_bytes()), "finished": False, "interrupted": True}), encoding="utf-8")
        rows = self.rows(first)
        (first / "results.jsonl").write_text(json.dumps(rows[0]) + "\n", encoding="utf-8")
        merged = self.combine("lost", first, second, expected=1)
        saved = json.loads((merged / "regression.json").read_bytes())
        self.assertEqual(saved["merge"]["unfinished"], [1])
        self.assertEqual(saved["merge"]["received"], 3)
        self.assertFalse(saved["finished"])
        for command in ("triage", "report"):
            self.assertEqual(self.invoke(command, merged)[0], 0)
        self.assertNotIn("| user | pass |", (merged / "summary.md").read_text(encoding="utf-8"))

    def test_reject_a_job_assigned_to_the_other_machine_and_mismatched_versions(self):
        first = self.start("a", "--shard", "1/2")
        second = self.start("b", "--shard", "2/2")
        for part, version in ((first, "0.7.2"), (second, "0.7.3")):
            file = part / "regression.json"
            metadata = json.loads(file.read_bytes())
            metadata["simulators"] = {"kirimasim": version}
            file.write_text(json.dumps(metadata), encoding="utf-8")
        self.combine("versions", first, second, expected=2)
        row = self.rows(second)[0]
        row["seed"] = 1
        file = second / "results.jsonl"
        file.write_text(json.dumps(row) + "\n", encoding="utf-8")
        self.assertEqual(self.invoke("report", second)[0], 2)
        self.combine("wrong-job", second, expected=2)

    def test_settings_bytes_must_match_after_transfer_between_workspaces(self):
        plan = PLAN.replace('name = "multi"', 'name = "multi"\ninputs = { Profile = "config.txt" }')
        plan = plan.replace('name = "basic"', 'name = "basic"\ninputs = { Profile = "other.txt" }')
        plan = plan.replace('[defaults]', '[defaults]\ninput_arg = "--profile={path}"')
        runner = """from pathlib import Path
import sys
print(Path(next(arg for arg in sys.argv if arg.startswith("--profile=")).split("=", 1)[1]).read_text())
"""

        def transfer(index, flavor, name):
            with TemporaryDirectory(dir=self.root) as area:
                root = Path(area)
                (root / "plan.toml").write_text(plan, encoding="utf-8")
                (root / "runner.py").write_text(runner, encoding="utf-8")
                (root / "config.txt").write_text(flavor, encoding="utf-8")
                (root / "other.txt").write_text("distinct", encoding="utf-8")
                saved = root / "results"
                code, _, error = self.invoke("run", root / "plan.toml", "--config", self.config, "--out", saved, "--shard", f"{index}/2")
                self.assertEqual(code, 0, error)
                destination = self.root / name
                shutil.copytree(saved, destination)
            self.assertFalse(root.exists())
            return destination

        first = transfer(1, "temperature-A", "left")
        second = transfer(2, "temperature-A", "right")
        partial = self.combine("partial", first, expected=1)
        self.assertEqual(len(self.rows(partial)), 2)
        consistent = self.combine("pass", second, first)
        self.assertEqual(len(self.rows(consistent)), 4)
        self.assertEqual(self.invoke("report", consistent)[0], 0)
        changed = transfer(2, "temperature-B", "changed")
        before = [(p / "results.jsonl").read_bytes() for p in (first, changed)]
        for i, parts in enumerate(((first, changed), (changed, first))):
            target = self.root / f"bad-{i}"
            status, _, message = self.invoke("merge", *parts, "--out", target)
            self.assertEqual(status, 2, message)
            self.assertIn("multi", message)
            self.assertIn("Profile", message)
            self.assertFalse(target.exists())
        self.assertEqual([(p / "results.jsonl").read_bytes() for p in (first, changed)], before)

    def test_missing_or_invalid_recorded_inputs_cannot_certify_one_shard(self):
        self.plan.write_text(PLAN.replace("[defaults]", '[defaults]\ninputs = { MODE = "mode" }\ninput_arg = "--cfg={path}"'))
        (self.root / "mode").write_text("same", encoding="utf-8")
        part = self.start("part", "--test", "multi", "--shard", "1/1")
        intact = self.rows(part)
        self.assertEqual(len(intact), 3)
        self.assertEqual(len(self.rows(self.combine("combined", part))), 3)
        for n, replacement in enumerate((None, [], {}, {"MODE": {}}, {"MODE": {"sha256": "short"}},
                                         {"MODE": {"sha256": "a" * 64}}, {"other": {"sha256": "b" * 64}})):
            with self.subTest(replacement=replacement):
                first = dict(intact[0], inputs=replacement)
                content = "".join(json.dumps(row) + "\n" for row in [first, *intact[1:]])
                (part / "results.jsonl").write_text(content, encoding="utf-8")
                self.combine(f"altered-{n}", part, expected=2)

    def test_diagnostic_cannot_credit_another_settings_revision(self):
        case = PLAN.replace('name = "multi"', 'name = "multi"\ninputs = { DATA = "mode" }\ninput_arg = "+{name}={path}"')
        self.plan.write_text(case.replace("[defaults]", '[defaults]\nwave_arg = ["--diagnostic"]'), encoding="utf-8")
        (self.root / "mode").write_text("alpha", encoding="utf-8")
        script = "import sys\nraise SystemExit(int('--seed=7' in sys.argv and '--diagnostic' not in sys.argv))\n"
        (self.root / "runner.py").write_text(script, encoding="utf-8")
        part = self.start("diagnostic", "--wave-rerun", "--shard", "1/1", expected=1)
        self.combine("complete", part, expected=1)
        rows = self.rows(part)
        wave, = [row for row in rows if row["wave"]]
        wave["inputs"]["DATA"]["sha256"] = "f" * 64
        (part / "results.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        self.combine("altered", part, expected=2)

    def test_absent_input_on_a_skipped_test_preserves_the_skip(self):
        plan = PLAN.replace('name = "basic"', 'name = "basic"\nskip = "later"\ninputs = { MODE = "absent" }')
        self.plan.write_text(plan, encoding="utf-8")
        slot = self.start("skip", "--shard", "1/1", "--allow-skipped")
        joined = self.combine("done", slot)
        self.assertTrue(any(r["reason"].startswith("skipped") for r in self.rows(joined)))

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
