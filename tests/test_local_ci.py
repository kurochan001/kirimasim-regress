# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of tools/local_ci.py: the steps fail on a missing licence line, a missing ruff and a skipped test.

    python3 -m unittest discover -s tests
"""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("local_ci", ROOT / "tools/local_ci.py")
local_ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(local_ci)


class LocalCiTests(unittest.TestCase):
    def test_licence_lines_after_an_optional_shebang(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            good = root / "good.py"
            good.write_text("\n".join(local_ci.LICENCE) + "\n", encoding="utf-8")
            script = root / "script.py"
            script.write_text("#!/usr/bin/env python3\n" + "\n".join(local_ci.LICENCE) + "\n", encoding="utf-8")
            bad = root / "bad.py"
            bad.write_text("# SPDX-License-Identifier: MIT\n", encoding="utf-8")
            empty = root / "empty.py"
            empty.write_text("", encoding="utf-8")
            problems = local_ci.licence_problems([good, script, bad, empty])
            self.assertEqual([problem.split(":")[0] for problem in problems], [str(bad), str(empty)])

    def test_the_repository_has_the_licence_lines(self):
        self.assertEqual(local_ci.licence_problems(local_ci.tracked_python_files()), [])

    def test_unittest_counts(self):
        self.assertEqual(local_ci.unittest_counts("....\nRan 4 tests in 0.1s\n\nOK\n"), (4, 0, True))
        self.assertEqual(local_ci.unittest_counts("Ran 5 tests in 0.1s\n\nOK (skipped=2)\n"), (5, 2, True))
        self.assertEqual(local_ci.unittest_counts("Ran 3 tests in 0.1s\n\nFAILED (failures=1)\n"), (3, 0, False))

    def test_a_missing_ruff_does_not_pass_unless_lint_is_skipped(self):
        with patch.object(local_ci.importlib.util, "find_spec", return_value=None):
            self.assertEqual(local_ci.step_lint(ROOT, skip_lint=False)[0], "not run")
            self.assertEqual(local_ci.step_lint(ROOT, skip_lint=True)[0], "pass")

    def test_a_skipped_test_fails_unless_skips_are_allowed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tests").mkdir()
            (root / "tests/test_skip.py").write_text(
                "import unittest\n\nclass T(unittest.TestCase):\n"
                "    def test_runs(self):\n        pass\n\n"
                "    @unittest.skip('a reason')\n    def test_skipped(self):\n        pass\n", encoding="utf-8")
            status, detail = local_ci.step_unittest(root, allow_skips=False)
            self.assertEqual((status, detail.splitlines()[0]), ("fail", "unittest: 2 tests, 1 skipped (a skipped "
                                                                "test fails the result; is openpyxl installed?)"))
            self.assertEqual(local_ci.step_unittest(root, allow_skips=True), ("pass", "unittest: 2 tests, 1 skipped"))

    def test_ruff_is_pinned(self):
        self.assertEqual(local_ci.pinned_ruff(), "0.17.6")


if __name__ == "__main__":
    unittest.main()
