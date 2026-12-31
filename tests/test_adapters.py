# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of M1c: the adapters of Icarus Verilog and kirimasim, and the six decisions of judging
(docs/notes/m1c-proposal.md). Small stand-ins of iverilog, vvp and kirimasim give the exit codes,
lines and result files of each row, so that no simulator is needed.

    python3 -m unittest discover -s tests
"""

import io
import json
import os
import sys
import tempfile
import textwrap
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kirimasim_regress import cli  # noqa: E402

# Each stand-in reads directives from the comments of its sources: "// exit: 1", "// print: <line>",
# "// stage: elaboration", "// kind: limit", "// message: <text>", "// noresult".
COMMON = """
import json, re, sys, pathlib
def directives(files):
    found = {"print": []}
    for f in files:
        for line in pathlib.Path(f).read_text().splitlines():
            m = re.match(r"\\s*// (\\w+):? ?(.*)", line)
            if m:
                key, value = m.groups()
                if key == "print":
                    found["print"].append(value)
                else:
                    found[key] = value
    return found
"""
STAND_INS = {
    "iverilog": COMMON + """
args = sys.argv[1:]
if args == ["-V"]:
    print("Icarus Verilog version stand-in"); sys.exit(0)
out = args[args.index("-o") + 1]
files = [a for a in args if a.endswith(".sv")]
d = directives(files)
if "broken" in d:
    print(files[0] + ":1: error: " + d["broken"]); sys.exit(1)
pathlib.Path(out).write_text(json.dumps({"files": files, "args": args}))
""",
    "vvp": COMMON + """
args = sys.argv[1:]
image = json.loads(pathlib.Path(args[args.index("-n") + 1]).read_text())
d = directives(image["files"])
for word in args[args.index("-n") + 2:]:
    print("ARG " + word)
for line in d["print"]:
    print(line)
sys.exit(int(d.get("exit", 0)))
""",
    "kirimasim": COMMON + """
args = sys.argv[1:]
if args == ["--version"]:
    print("kirimasim 0.3.0 (commit stand-in)"); sys.exit(0)
options = dict(a.split("=", 1) for a in args if a.startswith("--") and "=" in a)
if "parse" in args:
    pathlib.Path(options["--result"]).write_text(json.dumps({"stage": "elaboration"})); sys.exit(0)
files = [a for a in args if a.endswith(".sv")]
d = directives(files)
for word in args:
    print("ARG " + word)
for line in d["print"]:
    print(line)
code = int(d.get("exit", 0))
import os
first = {"kind": d["kind"], "message": d.get("message", ""), "file": os.path.relpath(files[0]), "line": 3} \
    if "kind" in d else None
if "noresult" not in d:
    pathlib.Path(options["--result"]).write_text(json.dumps({
        "schema": "kirimasim.result/1", "stage": d.get("stage", "simulation"), "exit_code": code,
        "end": {"reason": d.get("reason", "finish")}, "first_error": first}))
sys.exit(code)
""",
    "kirimasim-old": """
import sys
if any(a.startswith("--result") or a == "--fail-on-error" for a in sys.argv[1:]):
    print("kirimasim: error: unknown option '--result'", file=sys.stderr); sys.exit(2)
""",
}


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name).resolve()
        (self.root / ".git").mkdir()
        (self.root / "bin").mkdir()
        for name, text in STAND_INS.items():
            path = self.root / "bin" / name
            path.write_text(f"#!{sys.executable}\n" + textwrap.dedent(text), encoding="utf-8")
            path.chmod(0o755)
        self.configure()
        self.environment = os.environ.pop("KIRIMASIM_REGRESS_CONFIG", None)

    def tearDown(self):
        if self.environment is not None:
            os.environ["KIRIMASIM_REGRESS_CONFIG"] = self.environment
        self.directory.cleanup()

    def configure(self, kirimasim="kirimasim"):
        (self.root / "kirimasim-regress.toml").write_text(
            f'[run]\ngrace = "1s"\n\n[simulator.icarus]\ncommand = "{self.root}/bin/iverilog"\n\n'
            f'[simulator.kirimasim]\ncommand = "{self.root}/bin/{kirimasim}"\n', encoding="utf-8")

    def source(self, name, *directives):
        (self.root / name).write_text("".join(f"// {d}\n" for d in directives) + "module tb; endmodule\n",
                                      encoding="utf-8")

    def run_plan(self, text, *options):
        (self.root / "plan.toml").write_text(text, encoding="utf-8")
        out = self.root / f"out{len(list(self.root.glob('out*')))}"
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = cli.main(["run", str(self.root / "plan.toml"), "--out", str(out), "-j", "2", *options])
        rows = [json.loads(line) for line in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()] \
            if (out / "results.jsonl").exists() else []
        return code, {r["test"] if r["kind"] == "test" else r["test"] + "/build": r for r in rows}, out, \
            stdout.getvalue() + stderr.getvalue()

    def plan(self, simulator, tests, defaults='timeout = "30s"'):
        builds = {}
        for name, _ in tests:
            builds[name] = f'[[build]]\nname = "{name}_tb"\nsimulator = "{simulator}"\nfiles = ["{name}.sv"]\n' \
                           f'top = "tb"\n'
        items = "".join(f'\n[[item]]\nid = "{name.upper()}"\n\n  [[item.test]]\n  name = "{name}"\n'
                        f'  build = "{name}_tb"\n{extra}' for name, extra in tests)
        return f'[plan]\nname = "adapters"\n\n[defaults]\n{defaults}\n\n' + "\n".join(builds.values()) + items

    def test_icarus_rows(self):
        self.source("finish.sv", "print: finish.sv:1: $finish called at 0 (1s)")
        self.source("fatal.sv", "print: FATAL: fatal.sv:1: bad", "exit: 1")
        self.source("error.sv", "print: ERROR: error.sv:1: oops", "print: error.sv:1: $finish called at 0 (1s)")
        self.source("broken.sv", "broken: Could not find variable x")
        code, rows, out, _ = self.run_plan(self.plan("icarus", [(n, "") for n in ("finish", "fatal", "error",
                                                                                  "broken")]))
        self.assertEqual(code, 1)
        found = {n: (rows[n]["class"], rows[n]["reason"], rows[n]["first_error"])
                 for n in ("finish", "fatal", "error", "broken")}
        self.assertEqual(found["finish"], ("pass", "", ""))
        self.assertEqual(found["fatal"], ("fail", "exit code 1", "FATAL: fatal.sv:1: bad"))
        self.assertEqual(found["error"], ("fail", "error message", "ERROR: error.sv:1: oops"))
        self.assertEqual(found["broken"][:2], ("fail", "build failed"))
        self.assertIn("error: Could not find variable x", found["broken"][2])
        self.assertEqual(rows["broken_tb/build"]["class"], "fail")
        cases = {c.get("name"): c for c in ET.parse(out / "junit.xml").getroot().iter("testcase")}
        self.assertEqual(cases["broken_tb/build"][0].tag, "failure")
        self.assertEqual(rows["finish"]["command"][1], "-n")

    def test_a_build_launch_error_reaches_the_test_waiting_for_it(self):
        self.source("blocked.sv")
        (self.root / "bin" / "iverilog").chmod(0o644)
        code, rows, out, _ = self.run_plan(self.plan("icarus", [("blocked", "")]))
        self.assertEqual(code, 1)
        build, test = rows["blocked_tb/build"], rows["blocked"]
        self.assertEqual((build["class"], build["exit_code"]), ("error", None))
        self.assertIn("iverilog", build["first_error"])
        self.assertEqual((test["class"], test["exit_code"]), ("error", None))
        self.assertFalse((out / test["directory"]).exists())
        self.assertEqual(test["first_error"], build["first_error"])

    def test_wave_rerun_warning_only_applies_to_scripts(self):
        self.source("finish.sv")
        code, _, _, text = self.run_plan(self.plan("icarus", [("finish", "")]), "--wave-rerun")
        self.assertEqual(code, 0, text)
        self.assertNotIn("wave_arg", text)

    def test_icarus_plusargs(self):
        self.source("args.sv")
        code, rows, out, _ = self.run_plan(self.plan("icarus", [("args", '  seeds = [7]\n  params = { MODE = 3 }\n')],
                                                     'timeout = "30s"\nseed_arg = "+seed={seed}"\n'
                                                     'param_arg = "+{name}={value}"'))
        self.assertEqual(code, 0)
        log = (out / "runs/args/7/attempt-1/output.log").read_text(encoding="utf-8")
        self.assertIn("ARG +seed=7", log)
        self.assertIn("ARG +MODE=3", log)

    def test_kirimasim_rows(self):
        rows_of_table = {
            "finish": (["exit: 0"], ("pass", "")),
            "fatal": (["exit: 1", "kind: fatal", "message: bad"], ("fail", "fatal")),
            "elaboration": (["exit: 2", "stage: elaboration", "kind: input", "message: undeclared x"],
                            ("fail", "build")),
            "limit": (["exit: 2", "stage: elaboration", "kind: limit", "message: hierarchy"], ("fail", "limit")),
            "unsupported": (["exit: 2", "stage: lowering", "kind: unsupported"], ("fail", "unsupported")),
            "runtime": (["exit: 2", "stage: simulation", "kind: runtime"], ("fail", "run-time error")),
            "native": (["exit: 2", "stage: native_build", "kind: native_build"], ("error", "native_build")),
            "internal": (["exit: 3", "stage: lowering", "kind: internal"], ("error", "internal")),
            "wall": (["exit: 4", "reason: wall_time_limit"], ("timeout", "wall_time_limit")),
            "zero": (["exit: 5", "reason: zero_time_limit"], ("timeout", "zero_time_limit")),
            "resource": (["exit: 6", "reason: resource_limit", "kind: limit"], ("fail", "resource limit")),
            "noresult": (["exit: 0", "noresult"], ("error", "no result file")),
        }
        for name, (directives, _) in rows_of_table.items():
            self.source(f"{name}.sv", *directives)
        code, rows, _, output = self.run_plan(self.plan("kirimasim", [(n, "  seeds = [5]\n") for n in rows_of_table]))
        self.assertEqual(code, 1)
        for name, (_, expected) in rows_of_table.items():
            with self.subTest(row=name):
                self.assertEqual((rows[name]["class"], rows[name]["reason"]), expected, output)
        # kirimasim names the file from the directory it ran in; the record names it from the plan's root.
        self.assertEqual(rows["elaboration"]["first_error"], "elaboration.sv:3: undeclared x")
        command = rows["finish"]["command"]
        self.assertIn("--fail-on-error", command)
        self.assertIn("--seed=5", command)
        self.assertIn("--max-wall-time=30", command)
        self.assertIn("--top=tb", command)
        self.assertFalse(any(name.endswith("/build") for name in rows), "kirimasim has no build step")

    def test_kirimasim_without_p10_m1_starts_no_test(self):
        self.configure(kirimasim="kirimasim-old")
        self.source("finish.sv", "exit: 0")
        code, rows, _, _ = self.run_plan(self.plan("kirimasim", [("finish", "")]))
        self.assertEqual(code, 1)
        self.assertEqual((rows["finish"]["class"], rows["finish"]["command"]), ("error", []))
        self.assertTrue(rows["finish"]["reason"].startswith("kirimasim without P10 M1"))

    def test_fail_on_error_can_be_turned_off(self):
        self.source("finish.sv", "exit: 0")
        text = self.plan("kirimasim", [("finish", "")]).replace('top = "tb"\n', 'top = "tb"\nfail_on_error = false\n')
        _, rows, _, _ = self.run_plan(text)
        self.assertNotIn("--fail-on-error", rows["finish"]["command"])

    def test_known_failures_and_skipped_tests(self):
        self.source("known.sv", "exit: 1", "kind: fatal", "message: FIFO overflow")
        self.source("other.sv", "exit: 1", "kind: fatal", "message: something else")
        self.source("skipped.sv", "exit: 0")
        known = '  known_issue = "#12"\n  known_error = "overflow"\n'
        text = self.plan("kirimasim", [("known", known), ("other", known)])
        code, rows, out, _ = self.run_plan(text)
        self.assertEqual((rows["known"]["known"], rows["other"]["known"]), (True, False))
        self.assertEqual(code, 1)
        code, rows, out, _ = self.run_plan(self.plan("kirimasim", [("known", known)]), "--allow-known")
        self.assertEqual(code, 0)
        case = next(ET.parse(out / "junit.xml").getroot().iter("testcase"))
        self.assertEqual((case[0].tag, case[0].get("message")), ("skipped", "known failure (#12): fatal"))
        skipped = self.plan("kirimasim", [("skipped", '  skip = "no licence"\n')])
        self.assertEqual(self.run_plan(skipped)[0], 1)
        self.assertEqual(self.run_plan(skipped, "--allow-skipped")[0], 0)


class RunnerRuleTests(unittest.TestCase):
    """The UVM rules of the plan and the first error of a runner script, with a runner that prints a log."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name).resolve()
        (self.root / ".git").mkdir()
        (self.root / "kirimasim-regress.toml").write_text('[run]\ngrace = "1s"\n', encoding="utf-8")
        (self.root / "say.py").write_text(textwrap.dedent("""
            import pathlib, sys
            out = pathlib.Path(sys.argv[sys.argv.index("--out") + 1]); out.mkdir()
            for line in sys.argv[1:sys.argv.index("--out")]:
                print(line)
            (out / "sub").mkdir()
            (out / "sub" / "b.log").write_text("compiling\\nverifier error: writes outside the write set\\n")
            failed = any("FAIL" in a for a in sys.argv)
            case = '<testcase name="c"><error message="build failed; see b.log"/></testcase>' if failed \\
                else '<testcase name="c"/>'
            (out / "junit.xml").write_text("<testsuite>" + case + "</testsuite>")
            sys.exit(1 if failed else 0)
        """), encoding="utf-8")

    def tearDown(self):
        self.directory.cleanup()

    def run_lines(self, *tests):
        items = "".join(f'\n  [[item.test]]\n  name = "{name}"\n  script = "say.py"\n  args = {json.dumps(lines)}\n'
                        for name, lines in tests)
        (self.root / "plan.toml").write_text(textwrap.dedent("""\
            [plan]
            name = "uvm"

            [defaults]
            timeout = "30s"
            out_arg = "--out"
            junit = "junit.xml"
            pass.require = ['^--- UVM Report Summary ---']
            pass.forbid = ['^UVM_ERROR(?! :)', '^UVM_FATAL(?! :)']

            [[item]]
            id = "UVM"
            """) + items, encoding="utf-8")
        out = self.root / f"out{len(list(self.root.glob('out*')))}"
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            cli.main(["run", str(self.root / "plan.toml"), "--out", str(out)])
        return {json.loads(line)["test"]: json.loads(line)
                for line in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()}

    def test_the_uvm_rules(self):
        summary = ["UVM_INFO @ 0: reporter [RNTST] Running test", "--- UVM Report Summary ---",
                   "UVM_ERROR :    0", "UVM_FATAL :    0"]
        rows = self.run_lines(("clean", summary),
                              ("error", ["UVM_ERROR tb.sv(12) @ 50: env [CMP] mismatch"] + summary),
                              ("early", ["UVM_INFO @ 0: reporter [RNTST] Running test"]))
        self.assertEqual(rows["clean"]["class"], "pass")
        self.assertEqual((rows["error"]["class"], rows["error"]["first_error"]),
                         ("fail", "UVM_ERROR tb.sv(12) @ 50: env [CMP] mismatch"))
        self.assertEqual((rows["early"]["class"], rows["early"]["reason"]), ("fail", "required pattern missing"))

    def test_the_first_error_follows_a_file_named_with_see(self):
        rows = self.run_lines(("cordic", ["FAIL"]))
        self.assertEqual(rows["cordic"]["first_error"],
                         "c: build failed; see b.log; verifier error: writes outside the write set")


if __name__ == "__main__":
    unittest.main()
