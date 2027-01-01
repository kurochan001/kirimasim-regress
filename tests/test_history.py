# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Saved regression comparisons preserve original attempt and coverage evidence."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.plan.model import digest, to_json  # noqa: E402
from kirimasim_regress.run import code_coverage, functional_coverage, log_coverage  # noqa: E402

PLAN = {"plan": {"name": "Saved evidence"}, "defaults": {}, "build": [{"name": "dut", "simulator": "icarus"}],
        "item": [{"id": "ITEM", "test": [{"name": "test", "build": "dut", "seeds": [1, 2, 3, 4]}]}]}


def attempt(seed, result, fingerprint="a", *, diagnostic=False):
    return {"schema": "kirimasim-regress.results/1", "kind": "test", "item": "ITEM", "test": "test", "seed": seed,
            "attempt": 2 if diagnostic else 1, "class": result, "known": False, "wave": diagnostic,
            "first_error": "", "reason": "", "command": ["test"], "directory": None,
            "design_fingerprint": fingerprint, "inputs": {"settings": {"sha256": "b" * 64}}}


def saved(root, attempts, *, partial=False):
    root.mkdir()
    metadata = {"schema": "kirimasim-regress.regression/1", "finished": True, "interrupted": False,
                "plan": {"digest": digest(PLAN), "file": "plan.toml"}, "selection": {"not_selected": int(partial)},
                "simulators": {"icarus": "Icarus Verilog fixture"}}
    (root / "regression.json").write_text(json.dumps(metadata))
    (root / "plan.json").write_text(to_json(PLAN))
    (root / "results.jsonl").write_text("".join(json.dumps(record) + "\n" for record in attempts))
    (root / "coverage").mkdir()
    return root


def document(schema, kind):
    return {"schema": schema, "kind": kind, "plan_digest": digest(PLAN), "partial": False, "interrupted": False,
            "goals": [], "measurements": [], "observations": []}


def code_point(identifier, hits):
    return {"kind": "line", "source": "unit.sv", "line": 8, "hierarchy": "top.dut", "label": "if",
            "id": identifier, "hits": hits}


def write_coverage(root, after):
    code = document(code_coverage.SCHEMA, "code")
    code["unselected_builds"] = []
    for i, build in enumerate(("matching", "point-change", "excluded", "release"), 1):
        points = [code_point("a", 1), code_point("b", int(after))]
        if after and build == "point-change":
            points[1]["id"] = "other"
        excluded = [{"point": "b"}] if after and build == "excluded" else []
        version = "Verilator 5.054" if after and build == "release" else "Verilator 5.052"
        code["measurements"].append({"build": build, "points": points, "exclusions": excluded, "fingerprint": "a"})
        code["goals"].append({"build": build, "scope": "top", "kind": "line", "required": 100, "version": version,
                              "raw_counted": 1 + int(after), "raw_total": 2, "counted": 1 + int(after and not excluded),
                              "total": 2 - len(excluded), "status": "reached" if after else "not reached",
                              "measurement": i, "items": ["ITEM"]})
    (root / code_coverage.FILE).write_text(json.dumps(code))

    functional = document(functional_coverage.SCHEMA, "functional")
    functional["measurements"] = [{"fingerprint": "same", "item": "ITEM", "points": [
        {"hits": int(after), "hierarchy": "top.bin", "source": "unit.sv", "line": 10}]}]
    functional["goals"] = [{"item": "ITEM", "simulator": "verilator", "version": "Verilator 5.052",
                            "over": "item", "selector": "group", "goal": "top", "required": 100,
                            "counted": int(after), "total": 1, "status": "reached" if after else "not reached",
                            "measurement": 1}]
    (root / functional_coverage.FILE).write_text(json.dumps(functional))

    log = document(log_coverage.SCHEMA, "log")
    log["pattern"] = r"COVER (\S+)"
    log["goals"] = [{"item": "ITEM", "origin": "build", "over": "item", "goal": "ready", "required": 1,
                     "simulator": "icarus", "version": "Icarus fixture", "observed": int(after), "counted": int(after),
                     "status": "reached" if after else "not reached", "evidence": []}]
    (root / log_coverage.FILE).write_text(json.dumps(log))


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.earlier = saved(self.root / "earlier", [attempt(1, "fail"), attempt(1, "pass", diagnostic=True),
                                                     attempt(2, "pass", None), attempt(3, "fail")], partial=True)
        self.later = saved(self.root / "later", [attempt(1, "pass"), attempt(2, "fail"), attempt(3, "pass", "different"),
                                                 attempt(4, "pass")])

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = cli.main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()

    def test_an_interrupted_snapshot_still_checks_each_observed_seed(self):
        previous = self.later / "regression.json"
        meta = json.loads(previous.read_bytes())
        meta.update(finished=False, interrupted=True)
        meta["selection"]["random_seeds"] = False
        previous.write_text(json.dumps(meta))
        data = self.later / "results.jsonl"
        data.write_text(json.dumps(attempt(3, "fail")) + "\n")
        self.assertEqual(self.invoke("triage", self.later, "--json")[0], 0)
        for wrong in (attempt(5, "fail"), attempt(5, "fail", diagnostic=True)):
            with self.subTest(wave=wrong["wave"]):
                data.write_text("".join(json.dumps(r) + "\n" for r in [attempt(3, "fail"), wrong]))
                status, output, error = self.invoke("diff", self.earlier, self.later, "--json")
                self.assertEqual((status, output[:40]), (2, ""))
                self.assertIn("unexpected seed", error)

    def test_same_seed_needs_proof_and_a_diagnostic_cannot_replace_the_primary(self):
        initial = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        status, output, error = self.invoke("diff", self.earlier, self.later, "--json")
        self.assertEqual(status, 0, error)
        result = json.loads(output)
        self.assertTrue(result["earlier"]["partial"])
        self.assertEqual(result["schema"], "kirimasim-regress.diff/1")
        self.assertEqual(result["earlier"]["plan_digest"], result["later"]["plan_digest"])
        for side, directory in (("earlier", self.earlier), ("later", self.later)):
            self.assertEqual(result[side]["results_sha256"], sha256((directory / "results.jsonl").read_bytes()).hexdigest())
        self.assertEqual([row["experiment"] for row in result["verdict_changes"]],
                         ["same", "unverified", "different", "unverified"])
        self.assertEqual([row["seed"] for row in result["verdict_changes"] if row["same_seed_discrepancy"]], [1])
        detail = result["diagnostics"][0]
        self.assertEqual((detail["primary"], detail["diagnostic"], detail["disagrees"]), ("fail", "pass", True))
        status, output, error = self.invoke("diff", self.earlier, self.later)
        self.assertEqual(status, 0, error)
        self.assertIn("same-seed discrepancy", output)
        self.assertIn("4 primary verdict changes", output)
        self.assertEqual(initial, {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()})

    def test_coverage_changes_keep_metric_denominator_exclusion_and_version_evidence(self):
        write_coverage(self.earlier, after=False)
        write_coverage(self.later, after=True)
        status, output, error = self.invoke("diff", self.earlier, self.later, "--json")
        self.assertEqual(status, 0, error)
        rows = json.loads(output)["coverage"]
        code = {row["build"]: row for row in rows if row["kind"] == "code"}
        self.assertEqual(code["matching"]["comparison"], "same")
        self.assertEqual(code["point-change"]["reasons"], ["point set"])
        self.assertEqual(set(code["excluded"]["reasons"]), {"exclusions", "denominator"})
        self.assertEqual(code["release"]["reasons"], ["version"])
        other = {row["kind"]: row for row in rows if row["kind"] != "code"}
        self.assertEqual(other["log"]["comparison"], "unverified")
        self.assertEqual(other["functional"]["comparison"], "same")

    def test_load_failures_have_distinct_exit_statuses(self):
        status, _, _ = self.invoke("diff", self.earlier, self.root / "missing")
        self.assertEqual(status, 1)
        (self.later / "results.jsonl").write_text("{\n")
        status, _, error = self.invoke("diff", self.earlier, self.later)
        self.assertEqual(status, 2)
        self.assertIn("results.jsonl", error)


if __name__ == "__main__":
    unittest.main()
