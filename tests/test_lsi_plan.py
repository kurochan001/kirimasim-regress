"""Tests of examples/lsi-verification-method/make_plan.py (standard library only).

    python3 -m unittest discover -s tests
"""

import importlib.util
import json
import tomllib
import unittest
from pathlib import Path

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

    def test_rejects_control_characters(self):
        with self.assertRaises(ValueError):
            make_plan.toml_string("a\nb")


if __name__ == "__main__":
    unittest.main()
