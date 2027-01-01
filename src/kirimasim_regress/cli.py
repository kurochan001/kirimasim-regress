# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The command kirimasim-regress.

See "Command line" in docs/PLAN.md for command-specific exit codes.
"""

import argparse
import json
import os
import platform
import shutil
import sys
import tempfile
from importlib import metadata
from pathlib import Path

from kirimasim_regress import __version__
from kirimasim_regress import bisecting
from kirimasim_regress import config
from kirimasim_regress import failure_signatures
from kirimasim_regress import history
from kirimasim_regress import seed_advice
from kirimasim_regress import uvm_parts
from kirimasim_regress import viewer
from kirimasim_regress import waveforms
from kirimasim_regress.plan import export as copies
from kirimasim_regress.plan.check import Problems
from kirimasim_regress.plan.layout import EXPLORATION_FIELDS
from kirimasim_regress.plan.model import check_model, digest, seed_list, tests, to_json
from kirimasim_regress.plan.read import read_plan
from kirimasim_regress.run.log_coverage import validate_goals
from kirimasim_regress.report import create_report, provenance
from kirimasim_regress.replay import read_replay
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
        description="Check a SystemVerilog verification plan, run it, and report its results.")
    p.add_argument("--version", action="version", version=versions(),
                   help="print the versions of the tool, Python and openpyxl, and exit")
    commands = p.add_subparsers(dest="command", metavar="command")
    plan = commands.add_parser("plan", help="check a plan, or write it as JSON")
    plan_commands = plan.add_subparsers(dest="plan_command", metavar="command")

    def common(command, optional_plan=False, explicit_root=True):
        command.add_argument("plan", type=Path, nargs="?" if optional_plan else None,
                             help="the plan: .xlsx, .csv, .toml or .json")
        if explicit_root:
            command.add_argument("--root", type=Path, help="the plan's root (default: the directory of the plan)")
        command.add_argument("--config", help="a configuration file that replaces the personal one")
        command.add_argument("--map", type=Path, help="a mapping file, for a workbook in a team's own layout")
        command.add_argument("--encoding", help="the encoding of a CSV plan (default: UTF-8)")

    validate = plan_commands.add_parser("validate", help="check a plan and report every problem")
    common(validate)
    validate.add_argument("--settings", action="store_true",
                          help="also print the settings in effect, each with the place it came from")
    export = plan_commands.add_parser("export", help="write the TOML copy of a workbook, or the plan as JSON or a workbook")
    common(export)
    export.add_argument("--json", action="store_true", help="write the plan as JSON")
    export.add_argument("--xlsx", type=Path, help="write the plan as a workbook in the generic layout to this file")
    export.add_argument("--headings", choices=("en", "ja"), default="en", help="the headings of --xlsx")
    export.add_argument("--out", type=Path,
                        help="the file to write (default: for JSON, standard output; for the TOML copy, beside the "
                             "workbook)")
    check = plan_commands.add_parser("check", help="fail when the TOML copy is not what the workbook gives now")
    common(check)
    check.add_argument("copy", type=Path, nargs="?", help="the TOML copy (default: beside the workbook)")
    dump = plan_commands.add_parser("dump", help="print the plan as text, for git's text conversion")
    common(dump)
    run = commands.add_parser("run", help="run a plan as a regression")
    common(run, optional_plan=True)
    run.add_argument("--rerun", type=Path, help="select original failed test and seed pairs from an earlier regression")
    run.add_argument("--out", type=Path, help="the directory of the regression; it must not exist yet")
    run.add_argument("--backend", choices=("local", "slurm"), help="where to run jobs (default: [run] backend, or local)")
    run.add_argument("-j", "--jobs", type=int, help="the places of the job pool (default: [run] jobs, or the CPUs)")
    run.add_argument("--shard", metavar="K/N", help="take part K of N after selection and seed expansion, starting at 1")
    run.add_argument("--item", action="append", default=[], help="select tests defined or used by this item; may be repeated")
    run.add_argument("--test", action="append", default=[], help="select a test; may be repeated")
    run.add_argument("--tag", action="append", default=[], help="select the tests with a tag; may be repeated")
    run.add_argument("--priority", type=int, help="select the items of priority 1 to N")
    run.add_argument("--random-seeds", action="store_true", help="derive new seeds for each count of seeds")
    run.add_argument("--master-seed", type=int, help="the master seed of --random-seeds (default: drawn)")
    run.add_argument("--wave-rerun", action="store_true",
                     help="rerun each failed attempt once with waveforms, as its next attempt")
    run.add_argument("--allow-known", action="store_true", help="known failures alone leave the exit code 0")
    run.add_argument("--allow-skipped", action="store_true", help="skipped tests leave the exit code 0")
    run.add_argument("--unr-review", type=Path, metavar="DIR", help="check reviewed UNR exclusions against DIR/current and DIR/reviewed")
    run.add_argument("--coverage", action="store_true", help="collect and check required log, functional and RTL coverage goals")
    run.add_argument("--until-goals", action="store_true", help="run complete random seed rounds within the plan's coverage budget")
    run.add_argument("--list", action="store_true", help="print the settings and the commands, and run nothing")
    run.add_argument("--ci-commit", help="the original CI Git commit SHA; requires --ci-run")
    run.add_argument("--ci-run", help="the original CI run identifier; requires --ci-commit")
    merge = commands.add_parser("merge", help="combine one regression's CI shards and evaluate their collected evidence")
    merge.add_argument("parts", type=Path, nargs="+", help="saved directories of different shards")
    merge.add_argument("--out", type=Path, required=True, help="a new directory for the combined results")

    report = commands.add_parser("report", help="write an Excel report from saved regression results")
    report.add_argument("directory", type=Path)
    report.add_argument("--out", type=Path, help="a new .xlsx file (default: report.xlsx in the run directory)")
    report.add_argument("--plan", type=Path, help="the matching original plan")
    report.add_argument("--map", type=Path, help="the input plan's external mapping")
    report.add_argument("--generic", action="store_true", help="write a new workbook from the verified plan")
    report.add_argument("--template", type=Path, help="an .xlsx report template; requires --report-map")
    report.add_argument("--report-map", type=Path, help="the report template's cell mapping")
    diff = commands.add_parser("diff", help="compare the evidence in two saved regressions")
    diff.add_argument("earlier", type=Path)
    diff.add_argument("later", type=Path)
    diff.add_argument("--json", action="store_true", help="write the structured comparison")
    seeds = commands.add_parser("seeds", help="list failed seeds and rank passing runs by saved coverage")
    seeds.add_argument("directory", type=Path)
    seeds.add_argument("--json", action="store_true", help="write the structured seed advice")
    triage = commands.add_parser("triage", help="group the first errors of saved failures")
    triage.add_argument("directory", type=Path)
    triage.add_argument("--parts", action="store_true", help="read a UVM template parent and group each part separately")
    triage.add_argument("--earlier", type=Path, action="append", default=[], help="also look for the first occurrence here")
    triage.add_argument("--json", action="store_true", help="write structured failure groups")
    wave_diff = commands.add_parser("wave-diff", help="find the first observed difference in two VCD or FST waveforms")
    wave_diff.add_argument("earlier", type=Path)
    wave_diff.add_argument("later", type=Path)
    wave_diff.add_argument("--signal", action="append", default=[], help="compare this hierarchical signal; may be repeated")
    wave_diff.add_argument("--json", action="store_true", help="write the structured waveform comparison")
    wave_diff.add_argument("--view", nargs=2, type=int, metavar=("EARLIER_PORT", "LATER_PORT"),
                           help="open the compared waveforms in two local Surfer viewers")
    wave_diff.add_argument("--fst2vcd", default="fst2vcd", metavar="COMMAND", help="decoder to use for FST inputs")
    view = commands.add_parser("view", help="open the waveform of a saved attempt in local Surfer")
    view.add_argument("directory", type=Path)
    view.add_argument("selection", help="<test>/<seed>[/attempt-<n>]")
    view.add_argument("--waveform", help="a waveform path relative to the attempt")
    view.add_argument("--signal", action="append", help="display this hierarchical signal; may be repeated")
    view.add_argument("--time-fs", type=int, help="set the cursor and marker at this time in femtoseconds")
    view.add_argument("--port", type=int, default=viewer.PORT, help="port of the local WCP server (default: 54321)")
    bisect = commands.add_parser("bisect", help="find the first failing commit for a saved test and seed")
    common(bisect, explicit_root=False)
    bisect.add_argument("--repo", type=Path, required=True, help="local checkout whose first-parent history is searched")
    bisect.add_argument("--good", required=True, help="a known passing revision")
    bisect.add_argument("--bad", required=True, help="a known failing revision")
    bisect.add_argument("--failed", type=Path, required=True, help="saved regression with the original failure")
    bisect.add_argument("--test", required=True, help="the test whose failure is being bisected")
    bisect.add_argument("--seed", help="choose one failing seed, or unseeded")
    bisect.add_argument("--out", type=Path, required=True, help="a new directory for the bisection and trial results")
    return p


def plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def read_and_check(args, settings_plan=None):
    """The plan, its problems and the settings, or None after printing why the configuration failed."""
    try:
        settings = config.load(settings_plan or args.plan, args.config)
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


def read_only(args):
    """The plan and its problems, without the checks that need a configuration (M1d's commands)."""
    problems = Problems()
    plan = read_plan(args.plan, problems, args.map, args.encoding)
    if not problems.errors or plan.model["item"]:
        check_model(plan, problems, None, None)
    if problems.errors:
        for problem in problems.errors:
            print(problem, file=sys.stderr)
        print(f"{plan.path.name}: the plan has {plural(len(problems.errors), 'error')}", file=sys.stderr)
        return None
    return plan


def write_atomic(path, text):
    path = Path(path)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.resolve().parent, delete=False,
                                     prefix=f".{path.name}.", suffix=".tmp") as handle:
        handle.write(text)
    os.replace(handle.name, path)


def export(args):
    if args.json and args.xlsx:
        print("error: give --json or --xlsx, not both", file=sys.stderr)
        return 2
    if not args.json:
        plan = read_only(args)
        if plan is None:
            return 2
        if args.xlsx:
            try:
                temporary = Path(args.xlsx).with_name(f".{Path(args.xlsx).name}.tmp.xlsx")
                copies.to_xlsx(plan.model, temporary, args.headings)
            except ValueError as error:
                print(f"error: {error}; nothing was written", file=sys.stderr)
                return 2
            os.replace(temporary, args.xlsx)
            return 0
        if plan.path.suffix.lower() != ".xlsx":
            print("error: the TOML copy is written from a workbook; for another form give --json or --xlsx",
                  file=sys.stderr)
            return 2
        write_atomic(args.out or plan.path.with_suffix(".toml"), copies.to_toml(plan.model, plan.path.name))
        return 0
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


def check_copy(args):
    plan = read_only(args)
    if plan is None:
        return 2
    copy = Path(args.copy) if args.copy else plan.path.with_suffix(".toml")
    if not copy.is_file():
        print(f"{copy}: missing; run plan export {plan.path.name}")
        return 1
    if copy.read_text(encoding="utf-8") != copies.to_toml(plan.model, plan.path.name):
        print(f"{copy}: stale: it is not what {plan.path.name} gives now; run plan export {plan.path.name}")
        return 1
    print(f"{copy}: up to date")
    return 0


def dump_plan(args):
    plan = read_only(args)
    if plan is None:
        return 2
    sys.stdout.write(copies.dump(plan.model))
    return 0


def cpu_count():
    if hasattr(os, "process_cpu_count"):
        return os.process_cpu_count() or 1
    if hasattr(os, "sched_getaffinity"):
        return len(os.sched_getaffinity(0))
    return os.cpu_count() or 1


def warn_wave_reruns(runs):
    """Warn once per selected test, in plan order even when priorities differ."""
    # The scheduler puts priority before the item and test positions in the plan.
    unchanged = {run.order[1:]: run.test for run in runs
                 if "script" in run.spec and "skip" not in run.spec and not run.spec.get("wave_arg")}
    for position in sorted(unchanged):
        print(f"warning: {unchanged[position]}: --wave-rerun will repeat the runner command if it fails. "
              "Set wave_arg on the test or in [defaults] to pass waveform arguments.", file=sys.stderr)


def run(args):
    replay, settings_plan = None, None
    try:
        source = provenance(args.ci_commit, args.ci_run)
        shard = None
        if args.shard is not None:
            left, _, right = args.shard.partition("/")
            if not all(part.isascii() and part.isdecimal() and len(part) <= 7 for part in (left, right)):
                raise ValueError("--shard needs K/N with 1 <= K <= N <= 1000000")
            if not 1 <= int(left) <= int(right) <= 1000000:
                raise ValueError("--shard needs K/N with 1 <= K <= N <= 1000000")
            shard = int(left), int(right)
            if args.until_goals or args.rerun is not None or args.unr_review is not None:
                raise ValueError("--shard cannot use --until-goals, --rerun or --unr-review")
            if args.random_seeds and args.master_seed is None:
                raise ValueError("--shard with --random-seeds needs --master-seed")
        if args.unr_review is not None and not args.coverage:
            raise ValueError("--unr-review needs --coverage")
        if args.until_goals and (not args.random_seeds or not args.coverage or args.rerun is not None):
            raise ValueError("--until-goals needs --random-seeds and --coverage and cannot use --rerun")
        if args.rerun is not None:
            if args.random_seeds or args.master_seed is not None:
                raise ValueError("--rerun uses the saved seeds; omit --random-seeds and --master-seed")
            if args.plan is None:
                if args.root is None or not args.root.is_dir():
                    raise ValueError("give the original plan or an existing --root directory with --rerun")
                if args.map is not None or args.encoding is not None:
                    raise ValueError("--map and --encoding require an explicit plan with --rerun")
                args.plan = args.rerun / "plan.json"
                settings_plan = args.root / "plan.json"
            replay = read_replay(args.rerun)
        if args.plan is None:
            raise ValueError("run needs a plan or --rerun")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    found = read_and_check(args, settings_plan)
    if found is None:
        return 2
    plan, problems, settings = found
    if args.coverage:
        validate_goals(plan, problems)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems.errors:
        print(f"{plan.path.name}: not run, as the plan has {plural(len(problems.errors), 'error')}", file=sys.stderr)
        return 2
    if replay is not None and replay.plan_digest != digest(plan.model):
        print("error: the plan digest differs from the earlier regression", file=sys.stderr)
        return 2
    if args.until_goals and not EXPLORATION_FIELDS.keys() <= plan.model.get("coverage", {}).keys():
        print("error: --until-goals needs coverage.explore_rounds, coverage.explore_seeds and coverage.explore_time",
              file=sys.stderr)
        return 2
    copy = plan.path.with_suffix(".toml")
    if plan.path.suffix.lower() == ".xlsx" and copy.is_file() and \
            copy.read_text(encoding="utf-8") != copies.to_toml(plan.model, plan.path.name):
        print(f"warning: {copy.name} is stale: it is not what {plan.path.name} gives now; see plan check",
              file=sys.stderr)
    if args.jobs is not None:
        if args.jobs < 1:
            print("error: -j must be 1 or more", file=sys.stderr)
            return 2
        settings.apply({"run.jobs": args.jobs}, "argument")
    if args.backend is not None:
        settings.apply({"run.backend": args.backend}, "argument")
    jobs = settings.get("run.jobs") or cpu_count()
    backend = settings.get("run.backend", "local")
    options = Options(out=args.out, jobs=jobs, root=args.root, items=args.item, tests=args.test, tags=args.tag,
                      priority=args.priority, random_seeds=args.random_seeds, master_seed=args.master_seed,
                      wave_rerun=args.wave_rerun, allow_known=args.allow_known, allow_skipped=args.allow_skipped,
                      provenance=source, coverage=args.coverage, replay=replay, until_goals=args.until_goals,
                      unr_review=args.unr_review, shard=shard,
                      backend=backend)
    regression = Regression(plan, settings, options)
    if args.until_goals:
        try:
            regression.check_exploration()
        except ValueError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
    runs = regression.runs()
    wide = sorted({run.test for run in runs if run.cpus > jobs})
    if wide:
        print(f"error: {', '.join(wide)} need more places (cpus) than -j {jobs} gives", file=sys.stderr)
        return 2
    if not runs and not (regression.shard and regression.shard["total"]):
        print("error: no replayable attempt is selected" if replay else "error: no test is selected", file=sys.stderr)
        return 2
    if replay is not None:
        try:
            replay.check_inputs(runs, regression.root, regression.fill)
        except (OSError, ValueError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
    if args.list:
        if args.wave_rerun:
            warn_wave_reruns(runs)
        print("settings in effect:")
        for line in settings.lines() or ["(none: no configuration file was found)"]:
            print(f"  {line}")
        print(f"jobs: {jobs}")
        if regression.shard:
            print(f"shard {args.shard}: {len(runs)} of {regression.shard['total']} primary jobs")
        if args.until_goals:
            print("showing the initial round; later seeds depend on coverage and the budget")
        for line in Regression(plan, settings, options).list_jobs():
            print(line)
        return 0
    if args.out is None:
        print("error: run needs --out <directory>", file=sys.stderr)
        return 2
    if Path(args.out).exists():
        print(f"error: {args.out} exists; a regression never writes over an earlier one", file=sys.stderr)
        return 2
    if backend == "slurm":
        if not sys.platform.startswith("linux"):
            print("error: the Slurm backend needs a Linux submission host", file=sys.stderr)
            return 2
        missing = [command for command in ("sbatch", "squeue", "sacct", "scancel") if shutil.which(command) is None]
        if missing:
            print(f"error: the Slurm backend needs {', '.join(missing)} in PATH", file=sys.stderr)
            return 2
    options.out = Path(args.out).resolve()
    if args.wave_rerun:
        warn_wave_reruns(runs)
    return Regression(plan, settings, options).execute()


def report(args):
    try:
        out = create_report(args.directory, args.out, args.plan, args.map, args.generic,
                            args.template, args.report_map)
    except (KeyError, TypeError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"{out}: report written")
    return 0


def diff(args):
    try:
        found = history.compare(args.earlier, args.later)
    except (KeyError, TypeError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(found, ensure_ascii=False, indent=2))
    else:
        print("\n".join(history.describe(found)))
    return 0


def seeds(args):
    try:
        found = seed_advice.assess(args.directory)
    except (KeyError, TypeError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(found, ensure_ascii=False, indent=2))
    else:
        print("\n".join(seed_advice.describe(found)))
    return 0


def triage(args):
    try:
        if args.parts:
            found, status = uvm_parts.triage(args.directory, args.earlier)
        else:
            found, status = history.triage(args.directory, args.earlier), 0
    except (KeyError, TypeError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(found, ensure_ascii=False, indent=2))
    else:
        describe = uvm_parts.describe if args.parts else failure_signatures.describe
        print("\n".join(describe(found)))
    return status


def wave_diff(args):
    try:
        if args.view and (args.view[0] == args.view[1] or any(not 1 <= port <= 65535 for port in args.view)):
            raise ValueError("--view needs two distinct local ports from 1 to 65535")
        found = waveforms.compare(args.earlier, args.later, args.signal, args.fst2vcd)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(found, ensure_ascii=False, indent=2))
    else:
        print("\n".join(waveforms.describe(found)))
    if args.view:
        return view_comparison(found, (args.earlier, args.later), args.view, args.signal)
    return 0


def view_comparison(found, paths, ports, selected):
    first = found["first_difference"]
    time_fs = first["time_fs"] if first else None
    signals = [row["signal"] for row in first["signals"]] if first else list(dict.fromkeys(selected))
    status = 0
    for side, path, port in zip(("Earlier", "Later"), paths, ports):
        endpoint = f"Surfer WCP on 127.0.0.1:{port}"
        wave = viewer.SavedWave(path.resolve(), signals, None, time_fs, found["timescales_fs"][side.lower()])
        try:
            note = viewer.open_wave(wave, port, marker_name="First observed difference")
        except (OSError, viewer.WcpError) as error:
            print(f"error: {side} waveform in {endpoint}: {error}", file=sys.stderr)
            status = 1
            continue
        position = f" at {time_fs} fs" if time_fs is not None and note is None else ""
        print(f"{side} waveform opened in {endpoint}{position}", file=sys.stderr)
        if note is not None:
            print(f"{side} waveform at {time_fs} fs: {note}", file=sys.stderr)
    return status


def view(args):
    try:
        if not 1 <= args.port <= 65535 or (args.time_fs is not None and args.time_fs < 0):
            raise ValueError("the viewer port must be 1 to 65535 and the requested time must be nonnegative")
        wave = viewer.prepare(args.directory, args.selection, args.waveform, args.signal, args.time_fs)
        note = viewer.open_wave(wave, args.port)
    except (KeyError, TypeError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except (OSError, viewer.WcpError) as error:
        print(f"error: Surfer WCP on 127.0.0.1:{args.port}: {error}", file=sys.stderr)
        return 1
    print(f"Opened {wave.path} in Surfer")
    if wave.source:
        print(f"First error at {viewer.time_text(wave.time_fs)}, from {wave.source}")
    if note:
        print(note, file=sys.stderr)
    elif wave.time_fs is not None:
        print(f"Cursor and marker at {wave.time_fs} fs")
    return 0


def bisect(args):
    args.root = args.repo.resolve()
    output = args.out.resolve()
    if output.exists():
        print(f"error: {args.out} exists; give a new bisection directory", file=sys.stderr)
        return 2
    loaded = read_and_check(args)
    if loaded is None:
        return 2
    plan, problems, settings = loaded
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems.errors:
        return 2
    try:
        revisions = bisecting.history(args.root, args.good, args.bad)
        archive, pair, spec = bisecting.failing_pair(plan, args.failed, args.test, args.seed)
        cpus = spec.get("cpus", 1)
        jobs = settings.get("run.jobs") or cpus
        if jobs < cpus:
            raise ValueError(f"{pair[1]} needs {cpus} places, more than run.jobs gives")
        search = bisecting.Search(plan, settings, args.root, output, revisions, archive, pair, jobs)
    except (KeyError, TypeError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    try:
        code = search.run()
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        if (output / bisecting.FILE).is_file():
            return search.stop("interrupted")
        return 130
    print(f"Bisection {search.state['status']}; results in {output / bisecting.FILE}")
    if first := search.state["first_failing"]:
        print(f"First failing commit: {first}")
    return code


def main(argv=None):
    """Run the command and return its exit code."""
    p = parser()
    args = p.parse_args(argv)
    if args.command == "plan" and args.plan_command == "validate":
        return validate(args)
    if args.command == "plan" and args.plan_command == "export":
        return export(args)
    if args.command == "plan" and args.plan_command == "check":
        return check_copy(args)
    if args.command == "plan" and args.plan_command == "dump":
        return dump_plan(args)
    if args.command == "run":
        return run(args)
    if args.command == "merge":
        from kirimasim_regress.merge import combine
        try:
            return combine(args.parts, args.out.absolute())
        except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError) as error:
            print(f"error: cannot merge shards: {error}", file=sys.stderr)
            return 2
    if args.command == "report":
        return report(args)
    if args.command == "diff":
        return diff(args)
    if args.command == "seeds":
        return seeds(args)
    if args.command == "triage":
        return triage(args)
    if args.command == "wave-diff":
        return wave_diff(args)
    if args.command == "view":
        return view(args)
    if args.command == "bisect":
        return bisect(args)
    p.print_help(sys.stderr)
    return 2
