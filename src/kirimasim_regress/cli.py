# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The command kirimasim-regress.

M0 gives only --version. The commands of the plan (plan validate, run and the
others in "Command line" of docs/PLAN.md) come with M1.
"""

import argparse
import platform
import sys
from importlib import metadata

from kirimasim_regress import __version__


def versions():
    """The versions that a report names: the tool, Python and openpyxl (principle 4)."""
    try:
        openpyxl = metadata.version("openpyxl")
    except metadata.PackageNotFoundError:
        openpyxl = "not installed"
    return f"kirimasim-regress {__version__} (Python {platform.python_version()}, openpyxl {openpyxl})"


def parser():
    p = argparse.ArgumentParser(
        prog="kirimasim-regress",
        description="Run a SystemVerilog verification plan as a regression. "
                    "The commands of the plan come with M1; see docs/PLAN.md.")
    p.add_argument("--version", action="version", version=versions(),
                   help="print the versions of the tool, Python and openpyxl, and exit")
    return p


def main(argv=None):
    """Run the command and return its exit code: 2 while there is no command to run."""
    p = parser()
    p.parse_args(argv)
    p.print_help(sys.stderr)
    return 2
