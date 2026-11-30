# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of the command kirimasim-regress, run from the source tree.

    python3 -m unittest discover -s tests
"""

import os
import re
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"


def command(*args):
    """Run python -m kirimasim_regress with the package of this checkout first on the path."""
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [str(SOURCE), os.environ.get("PYTHONPATH")])))
    return subprocess.run([sys.executable, "-m", "kirimasim_regress", *args],
                          capture_output=True, text=True, env=env, cwd=ROOT)


class CommandTests(unittest.TestCase):
    def test_version_names_the_tool_python_and_openpyxl(self):
        result = command("--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout.strip(),
                         r"^kirimasim-regress \S+ \(Python \d+\.\d+\.\d+\S*, openpyxl (\S+|not installed)\)$")

    def test_version_is_the_package_version(self):
        text = (SOURCE / "kirimasim_regress/__init__.py").read_text(encoding="utf-8")
        version = re.search(r'^__version__ = "([^"]+)"$', text, re.M).group(1)
        self.assertEqual(version, "0.1.0.dev0")
        self.assertIn(f"kirimasim-regress {version} ", command("--version").stdout)

    def test_no_command_prints_help_and_exits_with_2(self):
        result = command()
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: kirimasim-regress", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_unknown_option_exits_with_2(self):
        result = command("--no-such-option")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unrecognized arguments", result.stderr)

    def test_pyproject_names_the_command_the_licence_and_the_dependency(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(project["project"]["scripts"], {"kirimasim-regress": "kirimasim_regress.cli:main"})
        self.assertEqual(project["project"]["license"], "Apache-2.0 WITH LLVM-exception")
        self.assertEqual(project["project"]["requires-python"], ">=3.11")
        self.assertEqual(project["project"]["dependencies"], ["openpyxl>=3.1.5,<3.2"])
        self.assertEqual(project["tool"]["setuptools"]["dynamic"]["version"],
                         {"attr": "kirimasim_regress.__version__"})


if __name__ == "__main__":
    unittest.main()
