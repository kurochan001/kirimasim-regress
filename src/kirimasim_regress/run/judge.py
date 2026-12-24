# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Judging a run by the written rules that need no simulator (docs/PLAN.md, "Judging").

A run passes when its exit code is one of the plan's, every required pattern is
found, no forbidden pattern is found and, for a runner script, its JUnit file
passes. The classes of kirimasim's exit codes come with M1c.
"""

import re
import xml.etree.ElementTree as ET
from pathlib import Path


def read_log(path):
    return Path(path).read_bytes().decode("utf-8", errors="replace").splitlines()


def junit_verdict(path, skipped_allowed):
    """(class, reason, first error) for a runner script's JUnit file."""
    if not path.is_file():
        return "error", "junit missing", f"the JUnit file {path.name} was not written"
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        return "error", "junit unreadable", f"the JUnit file cannot be read: {error}"
    cases = list(root.iter("testcase"))
    if not cases:
        return "fail", "junit empty", "the JUnit file holds no test case"
    for case in cases:
        for kind in ("failure", "error"):
            found = case.find(kind)
            if found is not None:
                message = found.get("message")
                if not message:
                    text = (found.text or "").strip()
                    message = text.splitlines()[0] if text else kind
                return "fail", f"junit {kind}", f"{case.get('name', '')}: {message}".strip(": ")
    if not skipped_allowed:
        for case in cases:
            if case.find("skipped") is not None:
                return "fail", "junit skipped", f"{case.get('name', '')}: the case was skipped"
    return "pass", "", ""


def judge(exit_code, log_path, rules, junit_path=None, skipped_allowed=False, *, first_error_pattern=None,
          error_codes=(), build_codes=()):
    """(class, reason, first error) of a run that ended by itself.

    error_codes and build_codes are the exit codes with which a runner script says that it could not run the test,
    or that the sources do not build (docs/notes/uvm-triage-proposal.md).
    """
    lines = read_log(log_path) if Path(log_path).is_file() else []
    codes = rules.get("exit_codes", [0])
    if exit_code not in codes:
        klass = "error" if exit_code in error_codes else "fail"
        reason = "build" if exit_code in build_codes else f"exit code {exit_code}"
        if first_error_pattern is not None:
            expression = re.compile(first_error_pattern)
            match = next((line for line in lines if line.strip() and expression.search(line)), None)
            if match is not None:
                return klass, reason, match
        last = next((line for line in reversed(lines) if line.strip()), "")
        if junit_path is not None:
            junit = junit_verdict(junit_path, skipped_allowed)
            if junit[0] == "fail" or (junit[0] == "error" and not last):
                return klass, reason, junit[2]
        return klass, reason, last
    for pattern in rules.get("forbid", []):
        expression = re.compile(pattern)
        for line in lines:
            if expression.search(line):
                return "fail", "forbidden pattern", line
    for pattern in rules.get("require", []):
        if not any(re.search(pattern, line) for line in lines):
            return "fail", "required pattern missing", pattern
    if junit_path is not None:
        return junit_verdict(junit_path, skipped_allowed)
    return "pass", "", ""
