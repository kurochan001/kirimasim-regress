# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The command kirimasim-regress.

M1a gives plan validate and plan export --json (docs/notes/m1a-proposal.md), and
M1b gives run (docs/notes/m1b-proposal.md). The other commands of "Command line"
in docs/PLAN.md come with later milestones. Exit codes: 0, done or every selected
run passed; 1, a selected run did not pass; 2, the command line or the plan is
invalid; 130, the regression was interrupted.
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
from kirimasim_regress.run.regression import Options, Regression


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
    run = commands.add_parser("run", help="run a plan as a regression")
    common(run)
    run.add_argument("--out", type=Path, help="the directory of the regression; it must not exist yet")
    run.add_argument("-j", "--jobs", type=int, help="the places of the job pool (default: [run] jobs, or the CPUs)")
    run.add_argument("--item", action="append", default=[], help="select the tests of an item; may be repeated")
    run.add_argument("--test", action="append", default=[], help="select a test; may be repeated")
    run.add_argument("--tag", action="append", default=[], help="select the tests with a tag; may be repeated")
    run.add_argument("--priority", type=int, help="select the items of priority 1 to N")
    run.add_argument("--random-seeds", action="store_true", help="derive new seeds for each count of seeds")
    run.add_argument("--master-seed", type=int, help="the master seed of --random-seeds (default: drawn)")
    run.add_argument("--wave-rerun", action="store_true",
                     help="rerun each failed attempt once with waveforms, as its next attempt")
    run.add_argument("--allow-known", action="store_true", help="known failures alone leave the exit code 0")
    run.add_argument("--allow-skipped", action="store_true", help="skipped tests leave the exit code 0")
    run.add_argument("--list", action="store_true", help="print the settings and the commands, and run nothing")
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


def cpu_count():
    if hasattr(os, "process_cpu_count"):
        return os.process_cpu_count() or 1
    if hasattr(os, "sched_getaffinity"):
        return len(os.sched_getaffinity(0))
    return os.cpu_count() or 1


def run(args):
    found = read_and_check(args)
    if found is None:
        return 2
    plan, problems, settings = found
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems.errors:
        print(f"{plan.path.name}: not run, as the plan has {plural(len(problems.errors), 'error')}", file=sys.stderr)
        return 2
    if args.jobs is not None:
        if args.jobs < 1:
            print("error: -j must be 1 or more", file=sys.stderr)
            return 2
        settings.apply({"run.jobs": args.jobs}, "argument")
    jobs = settings.get("run.jobs") or cpu_count()
    options = Options(out=args.out, jobs=jobs, root=args.root, items=args.item, tests=args.test, tags=args.tag,
                      priority=args.priority, random_seeds=args.random_seeds, master_seed=args.master_seed,
                      wave_rerun=args.wave_rerun, allow_known=args.allow_known, allow_skipped=args.allow_skipped)
    regression = Regression(plan, settings, options)
    runs = regression.runs()
    wide = sorted({run.test for run in runs if run.cpus > jobs})
    if wide:
        print(f"error: {', '.join(wide)} need more places (cpus) than -j {jobs} gives", file=sys.stderr)
        return 2
    if not runs:
        print("error: no test is selected", file=sys.stderr)
        return 2
    if args.list:
        print("settings in effect:")
        for line in settings.lines() or ["(none: no configuration file was found)"]:
            print(f"  {line}")
        print(f"jobs: {jobs}")
        for line in Regression(plan, settings, options).list_jobs():
            print(line)
        return 0
    if args.out is None:
        print("error: run needs --out <directory>", file=sys.stderr)
        return 2
    if Path(args.out).exists():
        print(f"error: {args.out} exists; a regression never writes over an earlier one", file=sys.stderr)
        return 2
    options.out = Path(args.out).resolve()
    return Regression(plan, settings, options).execute()


def main(argv=None):
    """Run the command and return its exit code."""
    p = parser()
    args = p.parse_args(argv)
    if args.command == "plan" and args.plan_command == "validate":
        return validate(args)
    if args.command == "plan" and args.plan_command == "export":
        return export(args)
    if args.command == "run":
        return run(args)
    p.print_help(sys.stderr)
    return 2
