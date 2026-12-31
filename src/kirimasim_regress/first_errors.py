# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The first error of a run as data (docs/notes/uvm-triage-proposal.md).

The text that a runner script reports first often says little, such as "the exit code is 1". The result file of
kirimasim holds the first error of the simulation with its scope, its position and its time.
"""

import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from kirimasim_regress.run.log_coverage import file_inside

SCHEMA = "kirimasim.result/1"
OWN = "result.json"  # written by a run of the kirimasim adapter, in the directory of the attempt
RESULT_FILES = (OWN, "out/result.json")  # the second one by a runner script
UVM_POSITION = re.compile(r"\bUVM_(?:ERROR|FATAL) (\S+)\(([0-9]+)\) @ ")
LINE_POSITION = re.compile(r"\s*([^\s:]*[A-Za-z][^\s:]*):([0-9]+)(?::[0-9]+)?: ")


def by_evidence(reason):
    """Whether the runner passed, and its measurements or formal checks gave the verdict: no error of the simulator."""
    return reason.startswith(("measurement ", "formal "))


def result_file(attempt, names=RESULT_FILES):
    """(relative name, content) of the attempt's kirimasim result file, or (None, None)."""
    for name in names:
        try:
            result = json.loads(file_inside(attempt, name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(result, dict) and result.get("schema") == SCHEMA:
            return name, result
    return None, None


def from_root(file, directory, root):
    """A file that kirimasim named from the directory it ran in, named from the plan's root."""
    path = (Path(directory) / file).resolve()
    return os.path.relpath(path, root) if path.is_relative_to(root) else str(path)


def simulator_error(attempt, root=None):
    """The simulator's first error, or None when the simulator itself did not fail."""
    name, result = result_file(Path(attempt).resolve())
    return from_result(result, name, attempt, root)


def from_result(result, name, attempt=None, root=None):
    if result is None or result.get("exit_code") == 0:
        return None
    first = result.get("first_error")
    if not isinstance(first, dict) or not isinstance(first.get("message"), str) or not first["message"].strip():
        return None
    found = {key: first[key] for key in ("kind", "message", "scope", "file") if isinstance(first.get(key), str)}
    if type(first.get("line")) is int:
        found["line"] = first["line"]
    if isinstance(first.get("time"), dict):
        found["time"] = first["time"]
    if name == OWN and root is not None and "file" in found:
        found["file"] = from_root(found["file"], attempt, root)
    return found


def junit_case(path, first_error):
    """The name of the JUnit case that judge() put before the message of first_error, or None."""
    try:
        cases = list(ET.parse(path).getroot().iter("testcase"))
    except (OSError, ET.ParseError):
        return None
    for case in cases:
        name = case.get("name", "")
        if name and any(case.find(kind) is not None for kind in ("failure", "error", "skipped")) \
                and first_error.startswith(f"{name}: "):
            return name
    return None


def valid(row):
    """Whether the optional fields of a result row have the types that this module writes."""
    error, case = row.get("simulator_error"), row.get("first_error_case")
    return (case is None or isinstance(case, str)) and (error is None or (
        isinstance(error, dict) and isinstance(error.get("message"), str)
        and all(isinstance(error.get(key, ""), str) for key in ("kind", "scope", "file"))
        and type(error.get("line", 0)) is int and isinstance(error.get("time", {}), dict)))


def evidence(row, directory, junit=None):
    """(simulator_error, first_error_case) of a saved row; an older row is completed from the files of its attempt."""
    if "simulator_error" in row or "first_error_case" in row or not row.get("directory") or by_evidence(row["reason"]):
        return row.get("simulator_error"), row.get("first_error_case")
    root = Path(directory).resolve()
    attempt = (root / row["directory"]).resolve()
    if not attempt.is_relative_to(root) or not attempt.is_dir():
        return None, None
    return simulator_error(attempt), junit_case(attempt / "out" / junit, row["first_error"]) if junit else None


def message_without_case(row, case):
    message = row["first_error"]
    return message[len(case) + 2:] if case and message.startswith(f"{case}: ") else message


def position(error, message):
    """file:line of the first error, or None."""
    own = LINE_POSITION.match(message)
    if error and "file" in error and not own:
        return f"{error['file']}:{error['line']}" if "line" in error else error["file"]
    found = own or (None if error else UVM_POSITION.search(message))
    return f"{found[1]}:{found[2]}" if found else None


def text(error):
    """One line for a person: scope, message, position and time."""
    where = f"{error['file']}:{error['line']}" if "file" in error and "line" in error else error.get("file")
    time = error.get("time", {}).get("text")
    details = ", ".join(str(part) for part in (where, time) if part)
    return (f"{error['scope']}: " if error.get("scope") else "") + error["message"] + (f" ({details})" if details else "")


def addition(first_error, error):
    """The simulator's error as text when it says something that first_error does not, or None."""
    return text(error) if error and error["message"] not in first_error else None
