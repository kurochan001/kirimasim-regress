#!/usr/bin/env python3
# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Run a formal runner of lsi-verification-handbook and write formal.json beside its summary.

The corpus's formal runners write summary.json in their own form. This wrapper
runs one of them unchanged, then writes the manifest of M8
(docs/notes/m8-formal-proposal.md) from that summary, so that a plan can judge
each task without a change to the corpus. A plan names it as the test's
interpreter:

    interpreter = "{formal_python} {formal_manifest} --python {formal_python}"

The command is then this wrapper, the runner script, the runner's arguments and
`--out OUT`. The wrapper runs the script with the given Python and puts that
Python's directory first in PATH, as the corpus's tools/run_regression.py does,
so that the pinned YoWASP commands are found. Its exit code is the runner's.

A task of the summary becomes one check when it gives a mode (prove, bmc or cover)
and an SBY status. The status of the check follows from both:

    prove PASS -> proven     bmc PASS -> bounded     cover PASS -> reached
    prove or bmc FAIL -> violated                    cover FAIL -> unreached
    UNKNOWN -> unknown       TIMEOUT -> timeout      anything else -> error

The depth and the engine come from the task's own task/config.sby, and the trace
is the first VCD file of the task's traces. Tasks in another form (an id, a status
and a detail only, or no mode) give no check: the runner's verdict alone stands
for them. A missing or unreadable summary gives no manifest, which the regression
reports as an evidence error when the runner passed.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

SCHEMA = "kirimasim-regress.formal/1"
STATUS = {("prove", "PASS"): "proven", ("bmc", "PASS"): "bounded", ("cover", "PASS"): "reached",
          ("prove", "FAIL"): "violated", ("bmc", "FAIL"): "violated", ("cover", "FAIL"): "unreached"}
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")


def sby_options(path):
    """The depth and the first engine of an SBY configuration, where it gives them."""
    found = {"depth": None, "engine": None}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return found
    section = None
    for line in lines:
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            continue
        if not line or line.startswith("#"):
            continue
        if section == "options":
            words = line.split()
            if len(words) == 2 and words[0] == "depth" and words[1].isdigit():
                found["depth"] = int(words[1])
        elif section == "engines" and found["engine"] is None:
            found["engine"] = " ".join(line.split())
    return found


def relative_trace(value):
    if not isinstance(value, str) or not value.endswith(".vcd"):
        return None
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value or ":" in value:
        return None
    return path.as_posix()


def tools(out):
    """The name and the first line of each <name>-version.log that the runner wrote."""
    found = []
    for path in sorted(out.glob("*-version.log")):
        name = path.name[:-len("-version.log")]
        try:
            lines = [line.strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines()]
        except OSError:
            continue
        version = next((line for line in lines if line), "")
        if name and version.isprintable():
            found.append({"name": name, "version": version[:1000]})
    return found


def check(task, out):
    """The check of one task of a summary, or None when the task is not in the shared form."""
    name, mode, status = task.get("id"), task.get("mode"), task.get("formal_status")
    if not isinstance(name, str) or not NAME.fullmatch(name) or mode not in ("prove", "bmc", "cover"):
        return None
    if not isinstance(status, str):
        return None
    result = STATUS.get((mode, status)) or {"UNKNOWN": "unknown", "TIMEOUT": "timeout"}.get(status, "error")
    entry = {"name": name, "kind": "cover" if mode == "cover" else "assert", "mode": mode, "status": result}
    options = sby_options(out / name / "task" / "config.sby")
    if options["depth"] is not None:
        entry["depth"] = options["depth"]
    if options["engine"]:
        entry["engine"] = options["engine"]
    seconds = task.get("seconds")
    if type(seconds) in (int, float) and seconds >= 0:
        entry["seconds"] = seconds
    if result in ("violated", "reached"):
        traces = [relative_trace(value) for value in task.get("traces") or []]
        trace = next((value for value in traces if value and (out / value).is_file()), None)
        if trace:
            entry["trace"] = trace
    return entry


def manifest(out):
    """The formal manifest of a runner's output directory, from its summary.json."""
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    results = summary.get("results") if isinstance(summary, dict) else None
    if not isinstance(results, list):
        raise ValueError("summary.json has no list of results")
    checks, seen = [], set()
    for task in results:
        entry = check(task, out) if isinstance(task, dict) else None
        if entry is None or entry["name"] in seen:
            continue
        seen.add(entry["name"])
        checks.append(entry)
    return {"schema": SCHEMA, "tools": tools(out), "checks": checks}


def output_directory(arguments):
    for index, word in enumerate(arguments[:-1]):
        if word == "--out":
            return Path(arguments[index + 1])
    return None


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    python = sys.executable
    if arguments[:1] == ["--python"]:
        if len(arguments) < 2:
            print("formal_manifest.py: --python needs a value", file=sys.stderr)
            return 2
        python, arguments = arguments[1], arguments[2:]
    if not arguments:
        print("usage: formal_manifest.py [--python PYTHON] SCRIPT [ARGS...] --out OUT", file=sys.stderr)
        return 2
    out = output_directory(arguments)
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([str(Path(python).absolute().parent), env.get("PATH", "")])
    code = subprocess.call([python, *arguments], env=env)
    if out is None:
        print("formal_manifest.py: the runner was given no --out, so no manifest is written", file=sys.stderr)
        return code
    try:
        data = manifest(out)
    except (OSError, ValueError, UnicodeDecodeError) as error:
        print(f"formal_manifest.py: no formal.json: {error}", file=sys.stderr)
        return code
    temporary = out / ".formal.json.tmp"
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(out / "formal.json")
    print(f"formal_manifest.py: {len(data['checks'])} checks -> {out / 'formal.json'}")
    return code


if __name__ == "__main__":
    sys.exit(main())
