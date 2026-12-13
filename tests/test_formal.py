# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The form of a formal manifest and the judging of formal rules (M8)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kirimasim_regress.plan.formal_rules import source  # noqa: E402
from kirimasim_regress.run import formal  # noqa: E402


def check(**fields):
    return {"name": "c", "kind": "assert", "mode": "prove", "status": "proven", **fields}


class FormalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.regression = Path(self.tmp.name)
        self.attempt = self.regression / "runs" / "t" / "unseeded" / "attempt-1"
        (self.attempt / "out").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def collect(self, manifest, rules=()):
        (self.attempt / "out" / "formal.json").write_text(json.dumps(manifest), encoding="utf-8")
        return formal.collect(self.attempt, self.regression,
                              source({"manifest": "formal.json", "rules": list(rules)}))

    def manifest(self, *checks, tools=({"name": "sby", "version": "1"},)):
        return {"schema": formal.SCHEMA, "tools": list(tools), "checks": list(checks)}

    def test_manifests_that_are_refused(self):
        cases = {
            "duplicate": (self.manifest(check(), check()), "duplicate formal check"),
            "kind": (self.manifest(check(kind="liveness")), "kind 'liveness' is not one of"),
            "mode": (self.manifest(check(mode="live")), "mode 'live' is not one of"),
            "status": (self.manifest(check(status="pass")), "status 'pass' is not one of"),
            "depth": (self.manifest(check(depth=1.5)), "expected a depth"),
            "seconds": (self.manifest(check(seconds=-1)), "seconds is a finite number"),
            "trace": (self.manifest(check(trace="/abs/trace.vcd")), "relative file path"),
            "replay": (self.manifest(check(replay="iverilog trace_tb.v")), "nonempty list of arguments"),
            "field": (self.manifest(check(property="x")), "a formal check gives"),
            "tool": (self.manifest(check(), tools=({"name": "sby"},)), "a formal tool gives a name and a version"),
            "extra": ({**self.manifest(check()), "notes": ""}, "with tools and checks"),
        }
        for label, (manifest, message) in cases.items():
            with self.subTest(label):
                evidence = self.collect(manifest, [{"check": "c", "expect": ["proven"]}])
                self.assertIn(message, evidence["error"])
                self.assertEqual(formal.verdict(evidence)[0], "error")

    def test_rules_on_reached_and_unreached_covers(self):
        trace = self.attempt / "out" / "cover" / "trace0.vcd"
        trace.parent.mkdir()
        trace.write_text("", encoding="utf-8")
        evidence = self.collect(self.manifest(
            check(name="reached", kind="cover", mode="cover", status="reached", depth=8, trace="cover/trace0.vcd"),
            check(name="unreached", kind="cover", mode="cover", status="unreached", depth=8),
            check(name="timeout", status="timeout")),
            [{"check": "reached", "expect": ["reached"]},
             {"check": "unreached", "expect": ["unreached"], "min_depth": 8},
             {"check": "timeout", "expect": ["proven"]}])
        verdicts = {entry["name"]: entry["verdict"] for entry in evidence["observations"]}
        self.assertEqual(verdicts, {"reached": "pass", "unreached": "pass", "timeout": "fail"})
        self.assertEqual(formal.verdict(evidence), ("fail", "formal rules", "timeout: timeout, expected proven"))

    def test_a_trace_outside_the_output_is_an_error(self):
        (self.regression / "secret.vcd").write_text("", encoding="utf-8")
        evidence = self.collect(self.manifest(check(status="violated", trace="../../../../secret.vcd")),
                                [{"check": "c", "expect": ["violated"]}])
        self.assertIn("relative file path", evidence["error"])


if __name__ == "__main__":
    unittest.main()
