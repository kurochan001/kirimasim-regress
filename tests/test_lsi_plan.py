# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of examples/lsi-verification-handbook/make_plan.py.

    python3 -m unittest discover -s tests

The tests of the workbook need openpyxl and are skipped without it.
"""

import contextlib
import importlib.util
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "make_plan", ROOT / "examples/lsi-verification-handbook/make_plan.py")
make_plan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_plan)

needs_openpyxl = unittest.skipUnless(importlib.util.find_spec("openpyxl"), "openpyxl is not installed")


def read_workbook(data):
    """The plan that a workbook of make_plan.py holds. The reader of M1a replaces this."""
    import openpyxl
    book = openpyxl.load_workbook(io.BytesIO(data))

    def table(name):
        rows = list(book[name].iter_rows(values_only=True))
        return rows[0], rows[1:]

    about, defaults = dict(table("about")[1]), dict(table("defaults")[1])
    plan = {"plan": {"name": about["name"],
                     "source": {key: about.get("source." + key) if key == "seed" else about.get("source." + key) or ""
                                for key in ("repository", "commit", "registry", "registry_sha256", "profile",
                                            "seed")}},
            "item": []}
    head, rows = table("plan")
    # English and Japanese headings name the same columns.
    keys = {heading: key for names in make_plan.HEADINGS.values() for key, heading in names.items()}
    head = [keys.get(heading, heading) for heading in head]
    for row in rows:
        cells = dict(zip(head, row))
        if cells["id"] is not None:
            item = {"id": cells["id"]}
            if cells["title"] is not None:
                item["title"] = cells["title"]
            plan["item"].append(dict(item, test=[]))
        if cells["test"] is None:
            continue
        test = {"name": cells["test"], "script": cells["script"], "args": shlex.split(cells["args"] or "")}
        fields(test, cells)
        plan["item"][-1]["test"].append(test)
    if defaults:
        plan["defaults"] = fields({}, defaults)
    return plan


def fields(target, cells):
    """The shared fields of a row or of the sheet defaults, as make_plan.py writes them."""
    for key in ("timeout", "out_arg", "timeout_arg", "command_timeout", "junit", "pass.exit_codes"):
        value = cells.get(key)
        if value is None:
            continue
        if key == "pass.exit_codes":
            target["pass"] = {"exit_codes": [int(code) for code in str(value).split(";")]}
        else:
            target[key] = value
    return target

REGISTRY = {
    "schema_version": 1,
    "examples": [
        {"id": "b-matrix", "script": "examples/b/run.py", "kind": "simulation",
         "profile": True, "options": ["timeout"], "tools": ["vvp", "iverilog"],
         "matrix": {"depth": [1, 3], "width": [8, 16]}},
        {"id": "a-plain", "script": "examples/a/run.py", "kind": "simulation",
         "profile": True, "options": ["child-timeout"], "tools": ["iverilog", "vvp"],
         "summary": "plain example"},
        {"id": "c-verilator", "script": "examples/c/run.py", "kind": "simulation",
         "profile": True, "options": ["timeout"], "tools": ["verilator"]},
        {"id": "d-formal", "script": "examples/d/run.py", "kind": "formal",
         "profile": False, "options": ["timeout"], "tools": ["iverilog", "vvp"]},
    ],
}


class MakePlanTests(unittest.TestCase):
    def plan(self, **kw):
        plan = make_plan.make_plan(
            kw.pop("registry", REGISTRY), profile=kw.pop("profile", "smoke"), seed=kw.pop("seed", 17),
            registry_sha256="0" * 64, commit="abc", **kw)
        return plan, *make_plan.counts(plan)

    def test_json_and_toml_hold_the_same_plan(self):
        plan, _, _ = self.plan()
        self.assertEqual(json.loads(make_plan.to_json(plan)), plan)
        self.assertEqual(tomllib.loads(make_plan.to_toml(plan)), plan)

    def test_record_seed_keeps_seed_zero_and_leaves_unseeded_runners_unseeded(self):
        runner = '''import argparse
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument("--profile")
parser.add_argument("--seed", type=int)
parser.add_argument("--out", type=Path)
args = parser.parse_args()
assert (args.profile, args.seed) in ((None, None), ("smoke", 0))
args.out.mkdir(parents=True, exist_ok=True)
(args.out / "junit.xml").write_text('<testsuite><testcase name="fixture"/></testsuite>')
'''
        entries = [dict(REGISTRY["examples"][1], profile=False, options=[]),
                   dict(REGISTRY["examples"][0], matrix={}, options=[])]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tools").mkdir()
            (root / "tools/regressions.json").write_text(json.dumps(dict(REGISTRY, examples=entries)), encoding="utf-8")
            for entry in entries:
                script = root / entry["script"]
                script.parent.mkdir(parents=True)
                script.write_text(runner, encoding="utf-8")
            plan_path = root / "plan.json"
            result = subprocess.run([sys.executable, make_plan.__file__, "--lsi", root, "--out", plan_path,
                                     "--record-seed", "--seed", "0"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            self.assertEqual(tomllib.loads(make_plan.to_toml(plan)), plan)
            plain, seeded = [item["test"][0] for item in plan["item"]]
            self.assertNotIn("seeds", plain)
            self.assertEqual((seeded["seeds"], seeded["seed_arg"], seeded["args"]),
                             ([0], "--seed={seed}", ["--profile", "smoke"]))
            config, out = root / "config.toml", root / "result"
            config.touch()
            env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
            result = subprocess.run([sys.executable, "-m", "kirimasim_regress", "run", plan_path,
                                     "--root", root, "--config", config, "--out", out],
                                    env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            rows = {row["test"]: row for line in (out / "results.jsonl").read_text().splitlines()
                    if (row := json.loads(line))["kind"] == "test"}
            self.assertIsNone(rows["a-plain"]["seed"])
            self.assertEqual(rows["b-matrix"]["seed"], 0)
            self.assertIn("--seed=0", rows["b-matrix"]["command"])

    @needs_openpyxl
    def test_record_seed_round_trips_from_each_workbook_heading_set(self):
        plan, _, _ = self.plan(record_seed=True, seed=0)
        self.assertEqual(plan["defaults"]["seeds"], [0])
        self.assertEqual(plan["defaults"]["seed_arg"], "--seed={seed}")
        entries = [dict(REGISTRY["examples"][1], profile=False, matrix={"depth": [1]}), REGISTRY["examples"][0]]
        mixed, _, _ = self.plan(registry=dict(REGISTRY, examples=entries), record_seed=True, seed=0)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}

            def read(path):
                result = subprocess.run([sys.executable, "-m", "kirimasim_regress", "plan", "export", path, "--json"],
                                        env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return json.loads(result.stdout)

            for name, value in (("shared", plan), ("mixed", mixed)):
                toml = root / f"{name}.toml"
                toml.write_text(make_plan.to_toml(value), encoding="utf-8")
                expected = read(toml)
                for language in ("en", "ja"):
                    with self.subTest(name=name, language=language):
                        workbook = root / f"{name}-{language}.xlsx"
                        workbook.write_bytes(make_plan.to_xlsx(value, language))
                        self.assertEqual(read(workbook), expected)

    def test_toml_preserves_empty_arrays(self):
        plan, _, _ = self.plan()
        plan["item"][0]["test"] = []
        self.assertEqual(tomllib.loads(make_plan.to_toml(plan)), plan)
        plan["item"] = []
        self.assertEqual(tomllib.loads(make_plan.to_toml(plan)), plan)

    def test_source_commit_belongs_to_the_requested_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", root], check=True)
            subprocess.run(["git", "-C", root, "-c", "user.name=Test",
                            "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false",
                            "commit", "--allow-empty", "-qm", "Fixture"], check=True)
            expected = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True)
            self.assertEqual(make_plan.source_commit(root), expected.strip())
            exported_corpus = root / "export"
            exported_corpus.mkdir()
            self.assertEqual(make_plan.source_commit(exported_corpus), "")
            linked = root / "linked"
            subprocess.run(["git", "-C", root, "worktree", "add", "-q", "--detach", linked], check=True)
            with patch.dict(os.environ, {"GIT_DIR": str(root / ".git"),
                                         "GIT_COMMON_DIR": str(root / "missing")}):
                self.assertEqual(make_plan.source_commit(exported_corpus), "")
                self.assertEqual(make_plan.source_commit(linked), expected.strip())

    def test_cli_preserves_input_registry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tools").mkdir()
            registry = root / "tools/regressions.json"
            original = json.dumps(REGISTRY).encode()
            registry.write_bytes(original)
            hardlink = root / "hardlink.json"
            hardlink.hardlink_to(registry)
            symlink = root / "symlink.json"
            symlink.symlink_to(registry)
            for out in (registry, hardlink, symlink):
                with self.subTest(out=out):
                    result = subprocess.run([sys.executable, make_plan.__file__, "--lsi", root,
                                             "--out", out], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("source registry", result.stderr)
                    self.assertEqual(registry.read_bytes(), original)

    def test_invalid_registry_preserves_existing_output(self):
        good = REGISTRY["examples"][1]
        no_script = {k: v for k, v in good.items() if k != "script"}
        expanded = dict(good, id="local-a", matrix={"w": [1]})
        plain = dict(good, id="local-a-w1")
        ambiguous = dict(good, id="local-b", matrix={"x": ["1", "1-y2"], "y": ["2-y3", "3"]})
        invalid_inputs = [
            (dict(REGISTRY, schema_version=2), "schema_version"),
            (dict(REGISTRY, schema_version=True), "schema_version"),
            (dict(REGISTRY, examples=[no_script]), "script"),
            (dict(REGISTRY, examples=[dict(good, matrix={"depth": "10"})]), "matrix"),
            (dict(REGISTRY, examples=[expanded, plain]), "duplicate test name: local-a-w1"),
            (dict(REGISTRY, examples=[ambiguous]), "duplicate test name: local-b-x1-y2-y3"),
            (dict(REGISTRY, examples=[dict(good, matrix={"mode": ["on/off"]})]), "on/off"),
            (dict(REGISTRY, examples=[dict(good, matrix={"bad/key": [1]})]), "bad/key"),
            (dict(REGISTRY, examples=[dict(good, id="..")]), "example id"),
            (dict(REGISTRY, examples=[dict(good, summary=["not text"])]), "summary"),
            (dict(REGISTRY, examples=[dict(good, summary="\ud800")]), "utf-8"),
            (dict(REGISTRY, examples=[dict(good, options=["timeout", "python"])]), "takes --python"),
            (dict(REGISTRY, examples=[REGISTRY["examples"][2]]), "no examples of the set 'icarus'"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tools").mkdir()
            for registry, message in invalid_inputs:
                (root / "tools/regressions.json").write_text(json.dumps(registry), encoding="utf-8")
                for fmt in ("json", "toml"):
                    with self.subTest(message=message, fmt=fmt):
                        out = root / f"saved.{fmt}"
                        out.write_bytes(b"# previous output\n")
                        result = subprocess.run([sys.executable, make_plan.__file__, "--lsi", root,
                                                 "--out", out], capture_output=True, text=True)
                        self.assertEqual(result.returncode, 2, result.stderr)
                        self.assertIn(message, result.stderr)
                        self.assertNotIn("Traceback", result.stderr)
                        self.assertEqual(out.read_bytes(), b"# previous output\n")

    def test_selects_pure_icarus_simulation_only(self):
        plan, examples, tests = self.plan()
        self.assertEqual([i["id"] for i in plan["item"]], ["a-plain", "b-matrix"])
        self.assertEqual((examples, tests), (2, 5))

    def test_matrix_expands_in_runner_order_and_names(self):
        plan, _, _ = self.plan()
        names = [t["name"] for t in plan["item"][1]["test"]]
        self.assertEqual(names, ["b-matrix-depth1-width8", "b-matrix-depth1-width16",
                                 "b-matrix-depth3-width8", "b-matrix-depth3-width16"])
        self.assertEqual(plan["item"][1]["test"][1]["args"],
                         ["--profile", "smoke", "--seed", "17", "--depth", "1", "--width", "16"])

    def test_matrix_preserves_valid_text_and_integer_arguments(self):
        entry = dict(REGISTRY["examples"][0], matrix={"bus-mode": ["AXI4_lite-v2"], "offset": [-1]})
        plan = make_plan.make_plan(dict(REGISTRY, examples=[entry]), profile="smoke", seed=17,
                                   registry_sha256="0" * 64, commit="abc")
        test = plan["item"][0]["test"][0]
        self.assertEqual(test["name"], "b-matrix-bus-modeAXI4_lite-v2-offset-1")
        self.assertEqual(test["args"][-4:], ["--bus-mode", "AXI4_lite-v2", "--offset", "-1"])

    def test_timeout_argument_only_when_supported(self):
        plan, _, _ = self.plan()
        self.assertNotIn("timeout_arg", plan["item"][0]["test"][0])
        self.assertEqual(plan["item"][1]["test"][0]["timeout_arg"], "--timeout")

    def test_time_limits_are_those_of_the_reference_runner_by_default(self):
        plan, _, _ = self.plan()
        tests = [test for item in plan["item"] for test in item["test"]]
        self.assertEqual(plan["defaults"]["timeout"], "10800s")
        self.assertFalse(any("timeout" in test or "command_timeout" in test for test in tests))
        self.assertNotIn("command_timeout", plan["defaults"])
        self.assertFalse(any("-timeout" in arg for test in tests for arg in test["args"]))

    def test_time_limits_of_a_reference_run(self):
        uvm = {"id": "u-build", "script": "examples/u/run.py", "kind": "simulation", "profile": True,
               "options": ["build-timeout", "timeout", "uvm-home"], "tools": ["verilator", "make", "c++"]}
        limits = dict(job_timeout=900, command_timeout=70, child_timeout=900, build_timeout=600)
        plan, _, _ = self.plan(**limits)
        plain, matrix = plan["item"][0]["test"][0], plan["item"][1]["test"][0]
        self.assertEqual(plan["defaults"]["timeout"], "900s")  # every test has it: it stands in the defaults
        # Only a runner that takes --timeout gets command_timeout, which the tool passes through it.
        self.assertNotIn("command_timeout", plain)
        self.assertEqual((matrix["timeout_arg"], matrix["command_timeout"]), ("--timeout", "70s"))
        # Other limits are the runner's own arguments, written as tools/run_regression.py writes them.
        self.assertEqual(plain["args"][-2:], ["--child-timeout", "900.0"])
        self.assertNotIn("--child-timeout", matrix["args"])
        uvm_plan, _, _ = self.plan(registry=dict(REGISTRY, examples=[uvm]), examples="uvm", **limits)
        self.assertEqual(uvm_plan["item"][0]["test"][0]["args"][-4:],
                         ["--uvm-home", "{uvm_home}", "--build-timeout", "600.0"])
        for name in ("plan", "uvm_plan"):
            with self.subTest(name):
                value = plan if name == "plan" else uvm_plan
                self.assertEqual(tomllib.loads(make_plan.to_toml(value)), value)
                self.assertEqual(json.loads(make_plan.to_json(value)), value)

    def test_cli_time_limits_must_be_positive_whole_seconds(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tools").mkdir()
            (root / "tools/regressions.json").write_text(json.dumps(REGISTRY), encoding="utf-8")
            out = root / "plan.json"
            result = subprocess.run([sys.executable, make_plan.__file__, "--lsi", root, "--out", out,
                                     "--job-timeout", "900", "--command-timeout", "70"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["item"][1]["test"][0]["command_timeout"],
                             "70s")
            for option, value in (("--job-timeout", "0"), ("--command-timeout", "-5"),
                                  ("--child-timeout", "1.5"), ("--build-timeout", "x")):
                with self.subTest(option=option, value=value):
                    out.write_bytes(b"previous")
                    result = subprocess.run([sys.executable, make_plan.__file__, "--lsi", root,
                                             "--out", out, option, value], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn(option, result.stderr)
                    self.assertEqual(out.read_bytes(), b"previous")

    def test_profile_seed_and_source_are_recorded(self):
        plan, _, _ = self.plan(profile="nightly", seed=5)
        self.assertEqual((plan["plan"]["source"]["profile"], plan["plan"]["source"]["seed"]), ("nightly", 5))
        self.assertEqual(plan["plan"]["source"]["commit"], "abc")
        self.assertEqual(plan["item"][0]["title"], "plain example")
        self.assertEqual(plan["defaults"]["pass"]["exit_codes"], [0])

    def test_summary_round_trips_in_both_formats(self):
        title = '検証🔬 "quoted" \\path ' + "".join(chr(n) for n in range(32)) + "\x7f"
        entry = dict(REGISTRY["examples"][1], summary=title)
        plan = make_plan.make_plan(dict(REGISTRY, examples=[entry]), profile="smoke", seed=17,
                                   registry_sha256="0" * 64, commit="abc")
        self.assertEqual(json.loads(make_plan.to_json(plan))["item"][0]["title"], title)
        self.assertEqual(tomllib.loads(make_plan.to_toml(plan))["item"][0]["title"], title)

    def test_cli_seed_bounds(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tools").mkdir()
            (root / "tools/regressions.json").write_text(json.dumps(REGISTRY), encoding="utf-8")
            for seed, accepted in [(0, True), (2147483644, True), (-1, False), (2147483645, False)]:
                with self.subTest(seed=seed):
                    out = root / f"plan-{seed}.json"
                    result = subprocess.run(
                        [sys.executable, make_plan.__file__, "--lsi", root,
                         "--seed", str(seed), "--out", out], capture_output=True, text=True)
                    if accepted:
                        self.assertEqual(result.returncode, 0, result.stderr)
                        plan = json.loads(out.read_text(encoding="utf-8"))
                        self.assertEqual(plan["plan"]["source"]["seed"], seed)
                        self.assertIn(str(seed), plan["item"][0]["test"][0]["args"])
                    else:
                        self.assertEqual(result.returncode, 2, result.stderr)
                        self.assertIn("--seed", result.stderr)
                        self.assertFalse(out.exists())

    @needs_openpyxl
    def test_workbook_holds_the_same_plan(self):
        varied, _, _ = self.plan()  # timeout_arg differs between the tests: a column of `plan`
        shared = make_plan.make_plan(dict(REGISTRY, examples=[REGISTRY["examples"][0]]), profile="nightly",
                                     seed=5, registry_sha256="0" * 64, commit="")
        emptied = json.loads(json.dumps(varied))
        emptied["item"][0]["test"] = []
        for name, plan in (("varied", varied), ("shared", shared), ("emptied", emptied)):
            with self.subTest(name):
                self.assertEqual(read_workbook(make_plan.to_xlsx(plan)), plan)
        sheets = make_plan.workbook_sheets(varied)
        self.assertEqual(sheets["plan"][0], ["ID", "Title", "Test", "Script", "Args", "timeout_arg"])
        self.assertEqual(sheets["defaults"][1:], [["timeout", "10800s"], ["out_arg", "--out"], ["junit", "junit.xml"],
                                                  ["pass.exit_codes", 0]])
        limited, _, _ = self.plan(job_timeout=900, command_timeout=70)  # command_timeout differs: a column
        self.assertEqual(read_workbook(make_plan.to_xlsx(limited)), limited)
        self.assertEqual(make_plan.workbook_sheets(limited)["plan"][0],
                         ["ID", "Title", "Test", "Script", "Args", "timeout_arg", "command_timeout"])
        self.assertEqual(make_plan.workbook_sheets(shared)["plan"][0], ["ID", "Title", "Test", "Script", "Args"])
        self.assertEqual([row[0] for row in make_plan.workbook_sheets(shared)["plan"][1:]],
                         ["b-matrix", None, None, None])

    @needs_openpyxl
    def test_workbook_headings_in_either_language_hold_the_same_plan(self):
        plan, _, _ = self.plan()
        plan = json.loads(json.dumps(plan))
        plan["item"][1]["test"][0]["pass"] = {"exit_codes": [0, 3]}  # one test's own: a column of `plan`
        for language in make_plan.HEADINGS:
            with self.subTest(language):
                self.assertEqual(read_workbook(make_plan.to_xlsx(plan, language)), plan)
        english, japanese = (make_plan.workbook_sheets(plan, language) for language in ("en", "ja"))
        self.assertEqual(english["plan"][0],
                         ["ID", "Title", "Test", "Script", "Args", "timeout_arg", "Pass exit codes"])
        self.assertEqual(japanese["plan"][0],
                         ["ID", "項目", "テスト", "スクリプト", "引数", "timeout_arg", "合格の終了コード"])
        self.assertEqual((english["defaults"][0], japanese["defaults"][0], japanese["about"][0]),
                         (["Field", "Value"], ["フィールド", "値"], ["フィールド", "値"]))
        self.assertEqual(english["plan"][1:], japanese["plan"][1:])
        self.assertEqual(english["about"][1:], japanese["about"][1:])

    def test_uvm_set_names_the_library_instead_of_a_path(self):
        uvm = {"script": "examples/u/run.py", "kind": "simulation", "profile": True,
               "options": ["build-timeout", "timeout", "uvm-home"], "tools": ["verilator", "make", "c++"]}
        registry = dict(REGISTRY, examples=REGISTRY["examples"] + [
            dict(uvm, id="u-plain"),
            dict(uvm, id="u-needs-another-python", options=uvm["options"] + ["rdl-python"]),
            dict(uvm, id="u-needs-a-solver", tools=uvm["tools"] + ["z3"]),
            dict(uvm, id="u-aggregate", kind="aggregate", tools=[]),
        ])
        common = dict(profile="smoke", seed=17, registry_sha256="0" * 64, commit="abc")
        plan = make_plan.make_plan(registry, examples="uvm", **common)
        self.assertEqual([item["id"] for item in plan["item"]], ["u-plain"])
        self.assertEqual(plan["item"][0]["test"][0]["args"],
                         ["--profile", "smoke", "--seed", "17", "--uvm-home", "{uvm_home}"])
        self.assertEqual(plan["plan"]["name"], "lsi-verification-handbook UVM examples on Verilator")
        self.assertEqual(tomllib.loads(make_plan.to_toml(plan)), plan)
        icarus = make_plan.make_plan(registry, **common)
        self.assertEqual([item["id"] for item in icarus["item"]], ["a-plain", "b-matrix"])
        self.assertNotIn("{uvm_home}", make_plan.to_json(icarus))

    def test_spice_set_takes_the_examples_that_run_ngspice(self):
        spice = {"script": "examples/s/run.py", "kind": "simulation", "profile": True, "options": ["timeout"]}
        registry = dict(REGISTRY, examples=REGISTRY["examples"] + [
            dict(spice, id="s-alone", tools=["lsi-ngspice-config"]),
            dict(spice, id="s-with-icarus", tools=["iverilog", "lsi-ngspice-config", "vvp"]),
            dict(spice, id="s-with-verilator", tools=["c++", "lsi-ngspice-config", "verilator"],
                 options=["build-timeout", "timeout"]),
            dict(spice, id="s-needs-a-solver", tools=["lsi-ngspice-config", "z3"]),
            dict(spice, id="s-formal", kind="formal", tools=["lsi-ngspice-config"]),
        ])
        common = dict(profile="smoke", seed=17, registry_sha256="0" * 64, commit="abc")
        plan = make_plan.make_plan(registry, examples="spice", build_timeout=600, **common)
        self.assertEqual([item["id"] for item in plan["item"]], ["s-alone", "s-with-icarus", "s-with-verilator"])
        self.assertEqual(plan["plan"]["name"], "lsi-verification-handbook examples with ngspice")
        self.assertEqual(plan["item"][2]["test"][0]["args"],
                         ["--profile", "smoke", "--seed", "17", "--build-timeout", "600.0"])
        self.assertEqual(tomllib.loads(make_plan.to_toml(plan)), plan)
        icarus = make_plan.make_plan(registry, **common)
        self.assertEqual([item["id"] for item in icarus["item"]], ["a-plain", "b-matrix"])

    def test_formal_set_runs_each_runner_through_the_manifest_writer(self):
        formal = {"script": "examples/f/run.py", "kind": "formal", "profile": False, "options": ["timeout"],
                  "tools": ["yowasp-sby", "yowasp-yosys", "yowasp-yosys-smtbmc", "yowasp-yosys-witness", "z3"]}
        registry = dict(REGISTRY, examples=REGISTRY["examples"] + [
            dict(formal, id="f-plain"),
            dict(formal, id="f-parent", options=["timeout", "formal-python", "child-timeout"],
                 children={"f-child": "tasks"}),
            dict(formal, id="f-child"),
            dict(formal, id="f-rdl", profile=True, options=["timeout", "formal-timeout", "rdl-python"]),
            dict(formal, id="f-oss", tools=["sby", "yosys", "yosys-abc"], options=["oss-home", "timeout"]),
            dict(formal, id="f-owned-by-an-aggregate"),
            {"id": "z-aggregate", "script": "examples/z/run.py", "kind": "aggregate", "profile": False,
             "options": [], "tools": [], "children": {"f-owned-by-an-aggregate": "f"}},
        ])
        common = dict(profile="smoke", seed=17, registry_sha256="0" * 64, commit="abc")
        plan = make_plan.make_plan(registry, examples="formal", child_timeout=60, **common)
        self.assertEqual([item["id"] for item in plan["item"]],
                         ["f-owned-by-an-aggregate", "f-parent", "f-plain", "f-rdl"])
        self.assertEqual(plan["plan"]["name"], "lsi-verification-handbook formal examples on YoWASP")
        self.assertEqual(plan["defaults"]["interpreter"], "{formal_python} {formal_manifest} --python {formal_python}")
        tests = {item["id"]: item["test"][0] for item in plan["item"]}
        self.assertEqual(tests["f-parent"]["args"], ["--formal-python", "{formal_python}", "--child-timeout", "60.0"])
        self.assertEqual(tests["f-rdl"]["args"], ["--profile", "smoke", "--seed", "17", "--rdl-python", "{rdl_python}"])
        self.assertTrue(all(test["formal"] == {"manifest": "formal.json"} for test in tests.values()))
        self.assertEqual(tomllib.loads(make_plan.to_toml(plan)), plan)
        self.assertEqual(make_plan.workbook_sheets(plan)["plan"][0][-1], "Formal")
        self.assertEqual(make_plan.workbook_sheets(plan, "ja")["plan"][0][-1], "フォーマル")
        icarus = make_plan.make_plan(registry, **common)
        self.assertEqual([item["id"] for item in icarus["item"]], ["a-plain", "b-matrix"])
        self.assertNotIn("formal", make_plan.to_json(icarus))

    @needs_openpyxl
    def test_formal_set_reads_back_the_same_from_toml_and_both_workbooks(self):
        formal = {"script": "examples/f/run.py", "kind": "formal", "profile": False, "options": ["timeout"],
                  "tools": ["yowasp-sby", "z3"]}
        registry = dict(REGISTRY, examples=[dict(formal, id="f-one", profile=True), dict(formal, id="f-two", matrix={"depth": [1]})])
        plan = make_plan.make_plan(registry, examples="formal", profile="smoke", seed=17,
                                   registry_sha256="0" * 64, commit="abc")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}

            def read(path):
                result = subprocess.run([sys.executable, "-m", "kirimasim_regress", "plan", "export", path, "--json"],
                                        env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return json.loads(result.stdout)

            # The project's file names the places that the plan writes as {formal_python} and {formal_manifest}.
            (root / "kirimasim-regress.toml").write_text(
                '[paths]\nformal_python = "venv/bin/python"\nformal_manifest = "formal_manifest.py"\n', encoding="utf-8")
            toml = root / "formal.toml"
            toml.write_text(make_plan.to_toml(plan), encoding="utf-8")
            expected = read(toml)
            self.assertEqual(expected["defaults"]["interpreter"], "{formal_python} {formal_manifest} --python {formal_python}")
            self.assertEqual(expected["item"][1]["test"][0]["formal"], {"manifest": "formal.json", "rules": []})
            for language in ("en", "ja"):
                with self.subTest(language=language):
                    workbook = root / f"formal-{language}.xlsx"
                    workbook.write_bytes(make_plan.to_xlsx(plan, language))
                    self.assertEqual(read(workbook), expected)

    def test_cli_headings_apply_to_a_workbook_only(self):
        result = subprocess.run([sys.executable, make_plan.__file__, "--lsi", ".", "--headings", "ja",
                                 "--out", "plan.json"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--headings applies to a workbook", result.stderr)

    @needs_openpyxl
    def test_workbook_keeps_text_as_text(self):
        import openpyxl
        entry = dict(REGISTRY["examples"][1], summary="=1+1")
        plan = make_plan.make_plan(dict(REGISTRY, examples=[entry]), profile="smoke", seed=17,
                                   registry_sha256="0" * 64, commit="abc")
        title = openpyxl.load_workbook(io.BytesIO(make_plan.to_xlsx(plan)))["plan"]["B2"]
        self.assertEqual((title.value, title.data_type), ("=1+1", "s"))

    @needs_openpyxl
    def test_cli_writes_a_workbook_and_keeps_the_output_on_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tools").mkdir()
            registry, out = root / "tools/regressions.json", root / "plan.xlsx"
            registry.write_text(json.dumps(REGISTRY), encoding="utf-8")
            command = [sys.executable, make_plan.__file__, "--lsi", root, "--out", out]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, f"2 examples, 5 tests -> {out}\n")
            written = out.read_bytes()
            self.assertEqual(read_workbook(written)["plan"]["source"]["seed"], 17)
            control = dict(REGISTRY["examples"][1], summary="bell\x07")
            registry.write_text(json.dumps(dict(REGISTRY, examples=[control])), encoding="utf-8")
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("control character", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(out.read_bytes(), written)

    @needs_openpyxl
    def test_cli_rejects_text_that_a_workbook_would_not_give_back(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tools").mkdir()
            registry, out = root / "tools/regressions.json", root / "plan.xlsx"
            out.write_bytes(b"previous")
            for summary, message in (("x\ufffe", "cannot hold this character"),
                                     ("\uffff", "cannot hold this character"),
                                     ("\ud800", "cannot hold this character"),
                                     ("a\rb", "cannot hold this control character"),
                                     ("x" * 32768, "at most 32767 characters")):
                with self.subTest(summary=summary[:8]):
                    entry = dict(REGISTRY["examples"][1], summary=summary)
                    registry.write_text(json.dumps(dict(REGISTRY, examples=[entry])), encoding="utf-8")
                    result = subprocess.run([sys.executable, make_plan.__file__, "--lsi", root, "--out", out],
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn(message, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertEqual(out.read_bytes(), b"previous")
            longest = dict(REGISTRY["examples"][1], summary="検" * 32767)
            plan = make_plan.make_plan(dict(REGISTRY, examples=[longest]), profile="smoke", seed=17,
                                       registry_sha256="0" * 64, commit="abc")
            self.assertEqual(read_workbook(make_plan.to_xlsx(plan)), plan)

    def test_workbook_needs_openpyxl(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tools").mkdir()
            (root / "tools/regressions.json").write_text(json.dumps(REGISTRY), encoding="utf-8")
            out, errors = root / "plan.xlsx", io.StringIO()
            with patch.dict(sys.modules, {"openpyxl": None}), contextlib.redirect_stderr(errors):
                with self.assertRaises(SystemExit) as stopped:
                    make_plan.main(["--lsi", str(root), "--out", str(out)])
            self.assertEqual(stopped.exception.code, 2)
            self.assertIn("needs openpyxl", errors.getvalue())
            self.assertFalse(out.exists())

    def test_cli_rejects_other_suffixes(self):
        result = subprocess.run([sys.executable, make_plan.__file__, "--lsi", ".", "--out", "plan.csv"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn(".xlsx, .json or .toml", result.stderr)


if __name__ == "__main__":
    unittest.main()
