"""Tests of examples/lsi-verification-method/make_plan.py (standard library only).

    python3 -m unittest discover -s tests
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "make_plan", ROOT / "examples/lsi-verification-method/make_plan.py")
make_plan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_plan)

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
            REGISTRY, profile=kw.get("profile", "smoke"), seed=kw.get("seed", 17),
            registry_sha256="0" * 64, commit="abc")
        return plan, *make_plan.counts(plan)

    def test_json_and_toml_hold_the_same_plan(self):
        plan, _, _ = self.plan()
        self.assertEqual(json.loads(make_plan.to_json(plan)), plan)
        self.assertEqual(tomllib.loads(make_plan.to_toml(plan)), plan)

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

    def test_profile_seed_and_source_are_recorded(self):
        plan, _, _ = self.plan(profile="nightly", seed=5)
        self.assertEqual((plan["plan"]["profile"], plan["plan"]["seed"]), ("nightly", 5))
        self.assertEqual(plan["plan"]["source"]["commit"], "abc")
        self.assertEqual(plan["item"][0]["title"], "plain example")
        self.assertEqual(plan["item"][0]["test"][0]["pass"]["exit_codes"], [0])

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
                        self.assertEqual(plan["plan"]["seed"], seed)
                        self.assertIn(str(seed), plan["item"][0]["test"][0]["args"])
                    else:
                        self.assertEqual(result.returncode, 2, result.stderr)
                        self.assertIn("--seed", result.stderr)
                        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
