# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The command kirimasim-regress.

M1a gives plan validate and plan export --json (docs/notes/m1a-proposal.md).
The other commands of "Command line" in docs/PLAN.md come with later parts of M1.
Exit codes: 0, done; 2, the command line or the plan is invalid.
"""

import argparse
import os
import platform
import sys
import tempfile
from importlib import metadata
from pathlib import Path

from kirimasim_regress import __version__
from kirimasim_regress import config
from kirimasim_regress.plan.check import Problems
from kirimasim_regress.plan.model import check_model, seed_list, tests, to_json
from kirimasim_regress.plan.read import read_plan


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
                    "M1a reads and checks plans; running comes with M1b. See docs/PLAN.md.")
    p.add_argument("--version", action="version", version=versions(),
                   help="print the versions of the tool, Python and openpyxl, and exit")
    commands = p.add_subparsers(dest="command", metavar="command")
    plan = commands.add_parser("plan", help="check a plan, or write it as JSON")
    plan_commands = plan.add_subparsers(dest="plan_command", metavar="command")

    def common(command):
        command.add_argument("plan", type=Path, help="the plan: .xlsx, .csv, .toml or .json")
        command.add_argument("--root", type=Path, help="the plan's root (default: the directory of the plan)")
        command.add_argument("--config", help="a configuration file that replaces the personal one")
        command.add_argument("--map", type=Path, help="a mapping file, for a workbook in a team's own layout")
        command.add_argument("--encoding", help="the encoding of a CSV plan (default: UTF-8)")

    validate = plan_commands.add_parser("validate", help="check a plan and report every problem")
    common(validate)
    validate.add_argument("--settings", action="store_true",
                          help="also print the settings in effect, each with the place it came from")
    export = plan_commands.add_parser("export", help="write the plan as JSON")
    common(export)
    export.add_argument("--json", action="store_true", help="write JSON (the TOML copy comes with M1d)")
    export.add_argument("--out", type=Path, help="the file to write (default: standard output)")
    return p


def plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def read_and_check(args):
    """The plan, its problems and the settings, or None after printing why the configuration failed."""
    try:
        settings = config.load(args.plan, args.config)
    except config.ConfigError as error:
        print(f"error: {error}", file=sys.stderr)
        return None
    problems = Problems()
    mapping = args.map or settings.get("plan.mapping")
    plan = read_plan(args.plan, problems, mapping, args.encoding)
    root = args.root if args.root is not None else Path(args.plan).resolve().parent
    if not problems.errors or plan.model["item"]:
        check_model(plan, problems, settings.paths, root)
    return plan, problems, settings


def validate(args):
    found = read_and_check(args)
    if found is None:
        return 2
    plan, problems, settings = found
    if args.settings:
        print("settings in effect:")
        for line in settings.lines() or ["(none: no configuration file was found)"]:
            print(f"  {line}")
    for problem in problems:
        print(problem)
    model = plan.model
    runs = sum(len(seed_list(test, model["defaults"])) for _, _, _, test in tests(model))
    print(f"{plan.path.name}: {plural(len(model['item']), 'item')}, {plural(sum(1 for _ in tests(model)), 'test')}, "
          f"{plural(runs, 'run')}; {plural(len(problems.errors), 'error')}, "
          f"{plural(len(problems.warnings), 'warning')}")
    return 2 if problems.errors else 0


def export(args):
    if not args.json:
        print("error: plan export writes JSON with --json; the TOML copy comes with M1d", file=sys.stderr)
        return 2
    found = read_and_check(args)
    if found is None:
        return 2
    plan, problems, _ = found
    if problems.errors:
        for problem in problems:
            print(problem, file=sys.stderr)
        print(f"{plan.path.name}: not written, as the plan has {plural(len(problems.errors), 'error')}",
              file=sys.stderr)
        return 2
    text = to_json(plan.model)
    if args.out is None:
        sys.stdout.write(text)
        return 0
    out = Path(args.out)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=out.resolve().parent, delete=False,
                                     prefix=f".{out.name}.", suffix=".tmp") as handle:
        handle.write(text)
    os.replace(handle.name, out)
    return 0


def main(argv=None):
    """Run the command and return its exit code."""
    p = parser()
    args = p.parse_args(argv)
    if args.command == "plan" and args.plan_command == "validate":
        return validate(args)
    if args.command == "plan" and args.plan_command == "export":
        return export(args)
    p.print_help(sys.stderr)
    return 2
