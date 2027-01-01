# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Checks for human review rows, using a stand-in for the optional checker."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from openpyxl import load_workbook

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS.parent / "src"), str(TESTS)]
from kirimasim_files import row  # noqa: E402
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.run import unr_review  # noqa: E402
from kirimasim_regress.run.code_coverage import FILE  # noqa: E402
from test_kirimasim_code import PLAN, RUNNER, read  # noqa: E402

REFERENCE = "reviewed/manifest.json#sha256=" + "a" * 64 + "&point_key=" + "b" * 64


class ReviewTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.config = self.root / "config.toml"
        self.config.touch()
        points = [row("line", "", int(i < 8), line=3 + i) for i in range(10)]
        self.ids = [p["id"] for p in read(points)[0]]
        self.entry = dict(build="small", kind="line", point=self.ids[8], approved_by="fixture",
                          reason="Test only", evidence=REFERENCE)
        lines = '[row("line", "", int(i < 8), line=3 + i) for i in range(10)]'
        self.runner = RUNNER[:RUNNER.index("    points = ")] + "    points = " + lines + "\n" + RUNNER[RUNNER.index("    section = "):]
        self.match = dict(status="MATCHED", build="small", kind="line", point=self.ids[8], manifest_sha256="a" * 64)

    def invoke(self, *args):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()) as error:
            status = cli.main(list(map(str, args)))
        self.assertEqual(error.getvalue(), "")
        return status

    def trial(self, name, *options, entry=True, runner=None):
        plan = PLAN[:PLAN.index("sources = ")] + 'line = 87\n' + PLAN[PLAN.index("[[item]]"):]
        if "--test" in options:
            plan += plan[plan.index("[[item]]"):].replace('"item"', '"another"').replace('"sample"', '"spare"')
        if entry:
            plan += "\n[[coverage.exclude]]\n" + "".join(f"{key} = {json.dumps(value)}\n" for key, value in self.entry.items())
        path, out = self.root / "plan.toml", self.root / name
        path.write_text(plan.replace("PROBLEM", "none"), encoding="utf-8")
        (self.root / "runner.py").write_text(runner or self.runner, encoding="utf-8")
        status = self.invoke("run", path, "--config", self.config, "--coverage", "--out", out, *options)
        data = json.loads((out / FILE).read_bytes())
        goal = data["goals"][0]
        self.assertEqual((goal["raw_counted"], goal["raw_total"]), (goal["counted"], 10))
        return status, goal["counted"], goal["total"], data["measurements"][0].get("reviews", [])

    def test_c05_and_saved_decisions(self):
        def checker(command, **options):
            self.assertEqual(command[:3], ["kirimasim-unr", "audit", str(self.root / "current")])
            self.assertEqual(json.loads(Path(command[6]).read_bytes()), self.entry)
            data = json.loads(Path(command[4]).read_bytes())
            self.assertEqual(data["measurements"][0]["exclusions"], [])
            self.assertEqual(data["measurements"][0]["counts"], [2] * 8 + [0, 0])
            self.assertEqual(command[7:], ["--build", "small"])
            return subprocess.CompletedProcess(command, 0, json.dumps(self.match).encode())

        with patch.object(unr_review, "run", side_effect=checker) as audit:
            self.assertEqual(self.trial("pending", "--unr-review", self.root, entry=False), (1, 8, 10, []))
            self.assertEqual(self.trial("disabled")[:3], (1, 8, 10))
            audit.assert_not_called()
            result = self.trial("review", "--unr-review", self.root)
            self.assertEqual(result[:3], (0, 8, 9))
            self.assertEqual(result[3][0]["decision"], "applied")
            audit.assert_called_once()
        self.assertFalse(list(self.root.glob("*.json")))
        for name, state in (("review", "applied"), ("disabled", "suspended")):
            directory = self.root / name
            self.assertIn(state, (directory / "summary.md").read_text(encoding="utf-8"))
            self.assertEqual(self.invoke("report", directory), 0)
            book = load_workbook(directory / "report.xlsx", read_only=True)
            try:
                rows = list(book["RTL coverage"].values)
                self.assertIn((8, 10, 8, 9 if state == "applied" else 10), [cells[4:8] for cells in rows])
                self.assertTrue(any(state in cells and REFERENCE in cells for cells in rows))
            finally:
                book.close()

    def test_changed_point_hit_or_bad_binding_stays_in_scope(self):
        with patch.object(unr_review, "check") as audit:
            hit = self.trial("hit", "--unr-review", self.root, runner=self.runner.replace("i < 8", "i < 9"))
            self.assertEqual(hit[:3], (0, 9, 10))
            self.assertEqual(hit[3][0]["detail"], "simulation hit")
            self.entry["point"] = "f" * 64
            self.assertEqual(self.trial("other", "--unr-review", self.root)[:3], (1, 8, 10))
            self.entry.update(point=self.ids[8], evidence=REFERENCE[:-1])
            self.assertEqual(self.trial("bad", "--unr-review", self.root)[:3], (1, 8, 10))
            audit.assert_not_called()

    def test_no_audit_on_a_partial_run_or_a_difference_in_kind(self):
        with patch.object(unr_review, "check") as audit:
            result = self.trial("part", "--unr-review", self.root, "--test", "sample")
            self.assertEqual(result[:3], (1, 8, 10))
            self.assertIn("partial", result[3][0]["detail"])
            self.entry["kind"] = "branch"
            self.assertEqual(self.trial("branch", "--unr-review", self.root)[:3], (1, 8, 10))
            audit.assert_not_called()

    def test_checker_failures_and_stale_receipts(self):
        for response in (dict(self.match, point=self.ids[9]), dict(self.match, manifest_sha256="0" * 64),
                         dict(self.match, build="other"), dict(self.match, kind="branch"), {"status": "RECHECK"}):
            with patch.object(unr_review, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(response).encode())):
                self.assertTrue(unr_review.check(self.root, self.config, self.entry, "a" * 64))
        for i, error in enumerate((FileNotFoundError(), subprocess.TimeoutExpired("audit", 60))):
            with patch.object(unr_review, "check", side_effect=error):
                self.assertEqual(self.trial(f"error{i}", "--unr-review", self.root)[:3], (1, 8, 10))
        with patch.object(unr_review, "run", return_value=subprocess.CompletedProcess([], 4, b"{}")):
            self.assertEqual(self.trial("expired", "--unr-review", self.root)[:3], (1, 8, 10))


if __name__ == "__main__":
    unittest.main()
