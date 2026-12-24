# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Exercise the command against actual Git histories and small simulator stand-ins."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from test_adapters import STAND_INS, cli

PLAN = """
[plan]
name = "Bisect fixture"
[defaults]
timeout = "10s"
input_arg = "+{name}={path}"
seed_arg = "+seed={seed}"
[[build]]
name = "rtl"
simulator = "icarus"
top = "tb"
files = ["tb.sv"]
[[item]]
id = "item"
[[item.test]]
name = "smoke"
build = "rtl"
inputs = { DATA = "settings.txt" }
seeds = [7]
"""

PASS = "// print: tb.sv:1: $finish called at 0 (1s)"
FAIL = "// print: FATAL: tb.sv:1: bad\n// exit: 1"
BROKEN = "// broken: invalid source"


class BisectTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.repo, self.plan = self.base / "repo", self.base / "plan.toml"
        self.config, self.saved = self.base / "config.toml", self.base / "saved"
        self.out = self.base / "bisected"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        for name in ("iverilog", "vvp"):
            path = self.base / name
            path.write_text(f"#!{sys.executable}\n" + STAND_INS[name], encoding="utf-8")
            path.chmod(0o755)
        self.plan.write_text(PLAN, encoding="utf-8")
        self.config.write_text(f'[simulator.icarus]\ncommand = "{self.base}/iverilog"\n', encoding="utf-8")

    def git(self, *args):
        return subprocess.run(["git", "-C", self.repo, "-c", "user.name=Fixture", "-c",
                               "user.email=fixture@example.invalid", "-c", "commit.gpgSign=false",
                               "-c", f"core.hooksPath={os.devnull}", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, name, source, settings="original\n"):
        (self.repo / "tb.sv").write_text(f"{source}\n// revision: {name}\nmodule tb; endmodule\n", encoding="utf-8")
        (self.repo / "settings.txt").write_text(settings, encoding="utf-8")
        self.git("add", "tb.sv", "settings.txt")
        self.git("commit", "-qm", name)
        return self.git("rev-parse", "HEAD")

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = cli.main([*map(str, args), "--config", str(self.config)])
        return code, out.getvalue(), err.getvalue()

    def archive(self):
        code, stdout, stderr = self.invoke("run", self.plan, "--root", self.repo, "--out", self.saved)
        self.assertEqual(code, 1, stdout + stderr)

    def bisect(self, good, bad):
        return self.invoke("bisect", self.plan, "--repo", self.repo, "--good", good, "--bad", bad,
                           "--failed", self.saved, "--test", "smoke", "--seed", 7, "--out", self.out)

    def read_report(self):
        return json.loads((self.out / "bisect.json").read_text(encoding="utf-8"))

    def test_locates_transition_and_keeps_the_callers_checkout(self):
        good = self.commit("good", PASS)
        self.commit("another pass", PASS)
        broken = self.commit("broken", BROKEN)
        self.commit("later pass", PASS)
        first = self.commit("first failure", FAIL)
        bad = self.commit("known failure", FAIL)
        self.archive()
        worktrees = self.git("worktree", "list", "--porcelain")
        (self.repo / "tb.sv").write_text("caller edit\n", encoding="utf-8")
        (self.repo / "untracked.txt").touch()
        dirty = self.git("status", "--porcelain")

        code, stdout, stderr = self.bisect(good, bad)
        self.assertEqual(code, 0, stdout + stderr)
        found = self.read_report()
        self.assertEqual((found["status"], found["first_failing"], found["candidates"]), ("identified", first, [first]))
        self.assertEqual(found["pair"], {"item": "item", "seed": 7, "test": "smoke"})
        self.assertEqual({trial["commit"]: trial["outcome"] for trial in found["trials"]}[broken], "skip")
        replay = self.out / "trials" / first / "regression.json"
        self.assertEqual(json.loads(replay.read_bytes())["replay"]["attempts"],
                         [{"item": "item", "test": "smoke", "seed": 7, "settings_verified": True}])
        self.assertEqual(self.git("worktree", "list", "--porcelain"), worktrees)
        self.assertEqual(self.git("status", "--porcelain"), dirty)
        self.assertEqual(self.git("rev-parse", "HEAD"), bad)

    def test_settings_mismatch_and_build_error_leave_candidates(self):
        good = self.commit("good", PASS)
        changed = self.commit("settings changed", FAIL, "different\n")
        broken = self.commit("broken", BROKEN)
        bad = self.commit("known failure", FAIL)
        self.archive()

        code, stdout, stderr = self.bisect(good, bad)
        self.assertEqual(code, 1, stdout + stderr)
        found = self.read_report()
        self.assertEqual((found["status"], found["first_failing"], found["candidates"]),
                         ("ambiguous", None, [changed, broken, bad]))
        reasons = {trial["commit"]: trial["reason"] for trial in found["trials"] if trial["outcome"] == "skip"}
        self.assertIn("does not match the saved SHA-256", reasons[changed])
        self.assertIn("invalid source", reasons[broken])
        self.assertFalse((self.out / "trials" / changed).exists())

    def test_kirimasim_compiles_in_each_run_and_a_commit_it_cannot_compile_is_skipped(self):
        simulator = self.base / "kirimasim"
        simulator.write_text(f"#!{sys.executable}\n" + STAND_INS["kirimasim"], encoding="utf-8")
        simulator.chmod(0o755)
        self.config.write_text(f'[simulator.kirimasim]\ncommand = "{simulator}"\n', encoding="utf-8")
        self.plan.write_text(PLAN.replace('"icarus"', '"kirimasim"'), encoding="utf-8")
        failing = "// exit: 1\n// kind: error\n// message: x is 2"
        good = self.commit("good", "// exit: 0")
        for stage, kind in (("elaboration", "input"), ("elaboration", "limit"), ("lowering", "unsupported")):
            self.commit(f"does not compile, {kind}", f"// exit: 2\n// stage: {stage}\n// kind: {kind}\n// message: no")
        self.commit("corrected", "// exit: 0")
        first = self.commit("bug", failing)
        bad = self.commit("later", failing)
        self.archive()
        code, stdout, stderr = self.bisect(good, bad)
        self.assertEqual(code, 0, stdout + stderr)
        found = self.read_report()
        self.assertEqual((found["status"], found["first_failing"]), ("identified", first))
        self.assertIn("skip", [trial["outcome"] for trial in found["trials"]])

    def test_a_runner_script_names_its_failed_build(self):
        runner = "import sys\nprint({text!r})\nsys.exit({code})\n"
        self.plan.write_text('''
[plan]
name = "Bisect a runner"
[defaults]
timeout = "10s"
build_exit_codes = [4]
[[item]]
id = "item"
[[item.test]]
name = "smoke"
script = "run.py"
seed_arg = "--seed={seed}"
seeds = [7]
''', encoding="utf-8")

        def commit(text, code):
            (self.repo / "run.py").write_text(runner.format(text=text, code=code), encoding="utf-8")
            self.git("add", "run.py")
            self.git("commit", "-qm", text)
            return self.git("rev-parse", "HEAD")

        good = commit("good", 0)
        broken = commit("the build tb failed", 4)
        commit("corrected", 0)
        first = commit("one mismatch", 1)
        self.archive()
        code, stdout, stderr = self.bisect(good, first)
        self.assertEqual(code, 0, stdout + stderr)
        found = self.read_report()
        self.assertEqual((found["status"], found["first_failing"]), ("identified", first))
        outcomes = {trial["commit"]: (trial["outcome"], trial["reason"]) for trial in found["trials"]}
        self.assertEqual(outcomes[broken], ("skip", "the build tb failed"))

    def test_rejects_a_good_commit_on_a_secondary_parent(self):
        self.commit("base", PASS)
        self.git("switch", "-qc", "other")
        other = self.commit("other branch", PASS)
        self.git("switch", "-q", "main")
        self.git("merge", "--no-ff", "-qm", "merge", other)
        bad = self.commit("known failure", FAIL)
        self.archive()

        code, _, stderr = self.bisect(other, bad)
        self.assertEqual(code, 2)
        self.assertIn("first-parent", stderr)
        self.assertFalse(self.out.exists())
