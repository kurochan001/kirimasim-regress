# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of examples/lsi-verification-handbook/formal_manifest.py (M8)."""

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
spec = importlib.util.spec_from_file_location(
    "formal_manifest", ROOT / "examples/lsi-verification-handbook/formal_manifest.py")
formal_manifest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(formal_manifest)

from kirimasim_regress.plan.formal_rules import source  # noqa: E402
from kirimasim_regress.run import formal  # noqa: E402


def task(name, mode, status, traces=(), **fields):
    return {"id": name, "configuration": "c", "category": "normal", "mode": mode, "outcome": "pass",
            "formal_status": status, "inventory": {}, "traces": list(traces), "returncode": 0, "seconds": 1.25,
            **fields}


class FormalManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "out"
        self.out.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def sby(self, name, depth, engine="smtbmc z3"):
        directory = self.out / name / "task"
        directory.mkdir(parents=True)
        (directory / "config.sby").write_text(
            f"[tasks]\nx\n\n[options]\nmode bmc\ndepth {depth}\n\n[engines]\n{engine}\n\n[script]\nprep\n", encoding="utf-8")

    def trace(self, path):
        (self.out / path).parent.mkdir(parents=True, exist_ok=True)
        (self.out / path).write_text("", encoding="utf-8")

    def test_each_form_of_task_becomes_the_check_that_its_mode_and_status_give(self):
        for name, depth in (("proof", 20), ("bmc", 12), ("mutation", 6), ("cover", 9), ("blocked", 9)):
            self.sby(name, depth)
        self.trace("mutation/task/engine_0/trace.vcd")
        self.trace("cover/task/engine_0/trace0.vcd")
        (self.out / "sby-version.log").write_text("\nunknown SBY version\n", encoding="utf-8")
        (self.out / "z3-version.log").write_text("Z3 version 4.15.3 - 64 bit\n", encoding="utf-8")
        summary = {"success": True, "results": [
            task("proof", "prove", "PASS"),
            task("bmc", "bmc", "PASS"),
            task("mutation", "bmc", "FAIL", ["mutation/task/engine_0/trace.vcd", "mutation/task/engine_0/trace.yw"]),
            task("cover", "cover", "PASS", ["cover/task/engine_0/trace0.vcd"]),
            task("blocked", "cover", "FAIL"),
            task("slow", "prove", "TIMEOUT"),
            task("odd", "bmc", "ERROR"),
            task("lost-trace", "bmc", "FAIL", ["lost-trace/task/engine_0/trace.vcd"]),
            task("outside", "bmc", "FAIL", ["../escape.vcd"]),
            {"id": "other-form", "status": "pass", "detail": "no mode"},
            task("no-mode", None, "PASS"),
        ]}
        (self.out / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
        manifest = formal_manifest.manifest(self.out)
        self.assertEqual(manifest["schema"], "kirimasim-regress.formal/1")
        self.assertEqual(manifest["tools"], [{"name": "sby", "version": "unknown SBY version"},
                                             {"name": "z3", "version": "Z3 version 4.15.3 - 64 bit"}])
        checks = {check["name"]: check for check in manifest["checks"]}
        self.assertEqual({name: check["status"] for name, check in checks.items()},
                         {"proof": "proven", "bmc": "bounded", "mutation": "violated", "cover": "reached",
                          "blocked": "unreached", "slow": "timeout", "odd": "error", "lost-trace": "violated",
                          "outside": "violated"})
        self.assertEqual((checks["bmc"]["depth"], checks["bmc"]["engine"], checks["bmc"]["seconds"]),
                         (12, "smtbmc z3", 1.25))
        self.assertEqual(checks["mutation"]["trace"], "mutation/task/engine_0/trace.vcd")
        self.assertEqual(checks["cover"]["kind"], "cover")
        self.assertNotIn("trace", checks["lost-trace"])
        self.assertNotIn("trace", checks["outside"])
        self.assertNotIn("depth", checks["slow"])

        # The manifest is one that the regression accepts, and a rule on the lost trace is an error.
        attempt = Path(self.tmp.name)
        (self.out / "formal.json").write_text(json.dumps(manifest), encoding="utf-8")
        rules = [{"check": "mutation", "expect": ["violated"]}, {"check": "bmc", "expect": ["bounded"], "min_depth": 12},
                 {"check": "lost-trace", "expect": ["violated"]}]
        evidence = formal.collect(attempt, attempt, source({"manifest": "formal.json", "rules": rules}))
        self.assertEqual(evidence["error"], "")
        verdicts = {entry["name"]: entry["verdict"] for entry in evidence["observations"] if entry["rule"]}
        self.assertEqual(verdicts, {"mutation": "pass", "bmc": "pass", "lost-trace": "error"})

    def test_the_wrapper_keeps_the_runner_exit_code_and_puts_the_python_first_in_path(self):
        runner = Path(self.tmp.name) / "runner.py"
        runner.write_text(textwrap.dedent('''
            import json, os, sys
            from pathlib import Path
            out = Path(sys.argv[sys.argv.index("--out") + 1])
            out.mkdir(exist_ok=True)
            (out / "path.txt").write_text(os.environ["PATH"].split(os.pathsep)[0])
            results = [{"id": "proof", "mode": "prove", "formal_status": "PASS", "traces": []}]
            (out / "summary.json").write_text(json.dumps({"success": False, "results": results}))
            raise SystemExit(3)
        '''), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            code = formal_manifest.main(["--python", sys.executable, str(runner), "--flag", "--out", str(self.out)])
        self.assertEqual(code, 3)
        self.assertEqual((self.out / "path.txt").read_text(), str(Path(sys.executable).absolute().parent))
        manifest = json.loads((self.out / "formal.json").read_text(encoding="utf-8"))
        self.assertEqual([check["status"] for check in manifest["checks"]], ["proven"])
        self.assertFalse((self.out / ".formal.json.tmp").exists())

    def test_no_summary_gives_no_manifest(self):
        runner = Path(self.tmp.name) / "silent.py"
        runner.write_text("raise SystemExit(0)\n", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(formal_manifest.main(["--python", sys.executable, str(runner), "--out", str(self.out)]), 0)
            self.assertFalse((self.out / "formal.json").exists())
            self.assertEqual(formal_manifest.main(["--python"]), 2)
        self.assertIn("no formal.json", errors.getvalue())
        self.assertEqual(os.path.isfile(self.out / "formal.json"), False)


if __name__ == "__main__":
    unittest.main()
