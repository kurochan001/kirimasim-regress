#!/usr/bin/env python3
# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Write a kirimasim-regress plan for kirimasim-tests, one job for each test.

It reads a checkout of https://github.com/kurochan001/kirimasim-tests and
selects the tests as that repository's tools/run_kirimasim.py does, by calling
its own functions: every tests/**/test_*.sv whose :type: is not formal. Each
test becomes one test of the plan, which runs that runner on that one file:

    python3 tools/run_kirimasim.py --kirimasim {kirimasim} tests/<dir>/<test>.sv

The runner exits with 0 when the test matches and with 1 when it fails or uses
what kirimasim does not support yet. It also exits with 0 for a known
difference, a test whose expected output was recorded for another simulator
only, and prints a line that starts with KNOWN; the plan forbids that line, so
that such a test is not counted as a pass (docs/notes/m1e-suites-proposal.md).

The items are the directories of the tests under tests/, such as ch10 or
gen/ch11. A test's name is its path under tests/ without .sv and with dots for
slashes, such as ch10.test_assign or gen.ch11.test_add, because one file name
can be in two directories. The nightly results of the suite name the same test
ch10/test_assign. The name {kirimasim} is the kirimasim binary, which the configuration of
kirimasim-regress gives under [paths]. The plan is written as JSON, the form
for plans that tools generate.

    python3 examples/kirimasim-tests/make_plan.py \
        --suite ../kirimasim-tests --out kirimasim-tests.json
"""

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPOSITORY = "https://github.com/kurochan001/kirimasim-tests"
RUNNER = "tools/run_kirimasim.py"
SELECTION = "simulation_tests(suite_results.find_tests()) of tools/run_kirimasim.py"
# More than the runner's own limit of 120 s for each test, so that a slow test meets that limit first.
JOB_TIMEOUT = 300
KNOWN = "^KNOWN "
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")  # a test name of the plan (docs/PLAN.md)


def runner(suite):
    """The suite's tools/run_kirimasim.py as a module; it imports suite_results from its own directory."""
    tools = str(Path(suite).resolve() / "tools")
    sys.path.insert(0, tools)
    try:
        spec = importlib.util.spec_from_file_location("run_kirimasim", Path(tools) / "run_kirimasim.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(tools)
    return module


def selected_tests(suite):
    """The tests that the runner runs when it is given none, as paths relative to the suite."""
    module = runner(suite)
    root = Path(suite).resolve()
    return [Path(test).resolve().relative_to(root)
            for test in module.simulation_tests(module.suite_results.find_tests())]


def source_commit(root):
    # A Git hook can pass the calling repository's work tree and ref locations.
    env = os.environ.copy()
    for key in ("GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_NAMESPACE"):
        env.pop(key, None)
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "--git-dir=.git", "rev-parse", "--verify", "HEAD"],
            capture_output=True, text=True, check=True, env=env)
    except (OSError, subprocess.CalledProcessError):
        return ""
    return result.stdout.strip()


def make_plan(tests, *, commit, job_timeout=JOB_TIMEOUT):
    """The plan as a dictionary of the plan schema, from test paths relative to the suite."""
    if type(job_timeout) is not int or job_timeout <= 0:
        raise ValueError("--job-timeout must be a positive whole number of seconds")
    items = {}
    names = set()
    for test in sorted(tests, key=lambda t: t.as_posix()):
        if test.parts[0] != "tests" or len(test.parts) < 3:
            raise ValueError(f"{test.as_posix()} is not in a directory under tests/")
        name = ".".join([*test.parts[1:-1], test.stem])
        if not NAME.fullmatch(name):
            raise ValueError(f"{name!r} is not a test name of the plan")
        if name.casefold() in names:  # the plan does not tell names apart by case
            raise ValueError(f"duplicate test name: {name}")
        names.add(name.casefold())
        item = Path(*test.parts[1:-1]).as_posix()
        items.setdefault(item, []).append(
            {"name": name, "script": RUNNER, "args": ["--kirimasim", "{kirimasim}", test.as_posix()]})
    if not items:
        raise ValueError("the suite has no tests to run")
    return {
        "plan": {
            "name": "kirimasim-tests on kirimasim",
            # How the plan was generated (docs/notes/m1a-proposal.md, "The model of a plan").
            "source": {"repository": REPOSITORY, "commit": commit, "runner": RUNNER, "selection": SELECTION},
        },
        "defaults": {"timeout": f"{job_timeout}s", "pass": {"exit_codes": [0], "forbid": [KNOWN]}},
        "item": [{"id": item, "test": tests} for item, tests in sorted(items.items())],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--suite", type=Path, required=True, help="a checkout of kirimasim-tests")
    p.add_argument("--out", type=Path, required=True, help="the plan to write, a .json file")
    p.add_argument("--job-timeout", type=int, default=JOB_TIMEOUT, metavar="SECONDS",
                   help=f"the limit of each job (default: {JOB_TIMEOUT})")
    a = p.parse_args(argv)
    if a.out.suffix != ".json":
        p.error("--out must end in .json")
    if not (a.suite / RUNNER).is_file():
        p.error(f"{a.suite} has no {RUNNER}")
    try:
        plan = make_plan(selected_tests(a.suite), commit=source_commit(a.suite), job_timeout=a.job_timeout)
    except ValueError as e:
        p.error(str(e))
    a.out.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(plan['item'])} directories, {sum(len(i['test']) for i in plan['item'])} tests -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
