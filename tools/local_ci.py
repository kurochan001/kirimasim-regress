#!/usr/bin/env python3
# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Run the checks of CI on the local machine, before a push.

main takes direct pushes, so these checks run first on the machine that
pushes; CI on GitHub runs this same script for each supported Python on Linux
and macOS. It runs, in order:

1. git diff --check on the whole committed tree and on what is not committed;
2. the two lines of the licence at the top of every tracked Python file;
3. ruff check on every tracked Python file, at the version that
   requirements-dev.txt pins; a missing ruff is "not run" and fails the result
   unless --skip-lint is given;
4. python -m unittest discover -s tests; a skipped test fails the result
   unless --allow-skips is given, so that the tests of workbooks cannot pass
   without openpyxl;
5. tools/check_docs.py.

It prints the versions it used and one line for each step, and exits with 1
if a step failed or did not run.

    python3 tools/local_ci.py [--skip-lint] [--allow-skips]
"""

import argparse
import importlib.util
import platform
import re
import subprocess
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICENCE = ["# Copyright (c) 2026 The kirimasim-regress Authors",
           "# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception"]


def run(command, root=ROOT):
    return subprocess.run(command, cwd=root, capture_output=True, text=True)


def version_of(package):
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return None


def tracked_python_files(root=ROOT):
    out = run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.py"], root).stdout
    return sorted({root / name for name in out.split("\0") if name and (root / name).is_file()})


def licence_problems(paths):
    """The files that do not start with the two lines of the licence, after a shebang if there is one."""
    problems = []
    for path in paths:
        lines = path.read_text(encoding="utf-8").splitlines()
        if lines and lines[0].startswith("#!"):
            lines = lines[1:]
        if lines[:2] != LICENCE:
            problems.append(f"{path}: the first lines are not the two lines of the licence")
    return problems


def pinned_ruff(root=ROOT):
    match = re.search(r"^ruff==(\S+)", (root / "requirements-dev.txt").read_text(encoding="utf-8"), re.M)
    return match.group(1) if match else None


def unittest_counts(output):
    """The number of tests, of skipped tests, and whether the run passed, from unittest's output."""
    ran = re.search(r"^Ran (\d+) tests?", output, re.M)
    skipped = re.search(r"skipped=(\d+)", output)
    passed = re.search(r"^OK\b", output, re.M) is not None
    return (int(ran.group(1)) if ran else 0), (int(skipped.group(1)) if skipped else 0), passed


def step_git(root):
    empty_tree = run(["git", "hash-object", "-t", "tree", "/dev/null"], root)
    if empty_tree.returncode != 0:
        return "not run", "not a git repository"
    output = []
    for command in (["git", "diff", "--check", empty_tree.stdout.strip(), "HEAD"], ["git", "diff", "--check", "HEAD"]):
        result = run(command, root)
        output.append(result.stdout + result.stderr)
        if result.returncode != 0:
            return "fail", "".join(output).strip()
    return "pass", "git diff --check"


def step_licence(root):
    paths = tracked_python_files(root)
    problems = licence_problems(paths)
    return ("fail", "\n".join(problems)) if problems else ("pass", f"licence lines: {len(paths)} files")


def step_lint(root, skip_lint):
    if importlib.util.find_spec("ruff") is None:
        return ("pass" if skip_lint else "not run"), "ruff is not installed (requirements-dev.txt)"
    version = run([sys.executable, "-m", "ruff", "--version"], root).stdout.split()[-1]
    if version != pinned_ruff(root):
        return "fail", f"ruff {version} is installed, and requirements-dev.txt pins {pinned_ruff(root)}"
    result = run([sys.executable, "-m", "ruff", "check", *map(str, tracked_python_files(root))], root)
    return ("pass", "ruff check") if result.returncode == 0 else ("fail", (result.stdout + result.stderr).strip())


def step_unittest(root, allow_skips):
    result = run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], root)
    tests, skipped, passed = unittest_counts(result.stderr)
    detail = f"unittest: {tests} tests, {skipped} skipped"
    if not passed or result.returncode != 0:
        return "fail", detail + "\n" + result.stderr.strip()
    if skipped and not allow_skips:
        return "fail", detail + " (a skipped test fails the result; is openpyxl installed?)"
    return "pass", detail


def step_docs(root):
    result = run([sys.executable, str(root / "tools/check_docs.py"), "--root", str(root)], root)
    if result.returncode == 0:
        return "pass", result.stdout.strip()
    return "fail", (result.stdout + result.stderr).strip()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--skip-lint", action="store_true", help="pass when ruff is not installed")
    p.add_argument("--allow-skips", action="store_true", help="pass when a test is skipped")
    a = p.parse_args(argv)
    ruff = version_of("ruff") or "not installed"
    git = run(["git", "--version"]).stdout.split()[-1] if run(["git", "--version"]).returncode == 0 else "not found"
    print("kirimasim-regress local CI")
    print(f"python {platform.python_version()}, openpyxl {version_of('openpyxl') or 'not installed'}, "
          f"ruff {ruff}, git {git}")
    steps = [lambda: step_git(ROOT), lambda: step_licence(ROOT), lambda: step_lint(ROOT, a.skip_lint),
             lambda: step_unittest(ROOT, a.allow_skips), lambda: step_docs(ROOT)]
    failed = False
    for step in steps:
        status, detail = step()
        first, _, rest = detail.partition("\n")
        print(f"{status:7} {first}")
        if rest:
            print("        " + rest.replace("\n", "\n        "))
        failed |= status != "pass"
    print(f"result: {'fail' if failed else 'pass'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
