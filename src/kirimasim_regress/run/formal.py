# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Collect a runner's formal checks and apply its test's rules (docs/notes/m8-formal-proposal.md).

The tool proves nothing itself. A runner that knows its formal tool writes the
manifest, and this module checks the manifest's form and judges each check that a
rule names.
"""

import json
import math

from kirimasim_regress.plan.formal_rules import (DEPTH_STATUSES, KINDS, MODES, NEVER, STATUSES, TRACE_STATUSES,
                                                 check_name, depth)
from kirimasim_regress.plan.log_goals import relative_path
from kirimasim_regress.run.log_coverage import file_inside

SCHEMA = "kirimasim-regress.formal/1"
CHECK_FIELDS = {"name", "kind", "mode", "status"}
OPTIONAL_FIELDS = {"depth", "engine", "seconds", "trace", "replay"}


def text(value, what):
    if not isinstance(value, str) or not value.isprintable() or len(value) > 1000:
        raise ValueError(f"{what}: expected printable text of at most 1000 characters")
    return value


def tool(row):
    if not isinstance(row, dict) or row.keys() != {"name", "version"}:
        raise ValueError("a formal tool gives a name and a version")
    name = text(row["name"], "tool name")
    if not name:
        raise ValueError("a formal tool needs a name")
    return {"name": name, "version": text(row["version"], f"{name} version")}


def check(row):
    if not isinstance(row, dict) or not CHECK_FIELDS <= row.keys() or row.keys() - CHECK_FIELDS - OPTIONAL_FIELDS:
        raise ValueError("a formal check gives a name, kind, mode and status, and optionally depth, engine, "
                         "seconds, trace and replay")
    name = check_name(row["name"])
    for field, allowed in (("kind", KINDS), ("mode", MODES), ("status", STATUSES)):
        if row[field] not in allowed:
            raise ValueError(f"{name}: {field} {row[field]!r} is not one of " + ", ".join(allowed))
    entry = {"name": name, "kind": row["kind"], "mode": row["mode"], "status": row["status"],
             "depth": None, "engine": None, "seconds": None, "trace": None, "replay": None}
    if row.get("depth") is not None:
        entry["depth"] = depth(row["depth"])
    if row.get("engine") is not None:
        entry["engine"] = text(row["engine"], f"{name} engine")
    if row.get("seconds") is not None:
        seconds = row["seconds"]
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
            raise ValueError(f"{name}: seconds is a finite number of at least 0")
        entry["seconds"] = seconds
    if row.get("trace") is not None:
        entry["trace"] = relative_path(row["trace"]).as_posix()
    if row.get("replay") is not None:
        replay = row["replay"]
        if not isinstance(replay, list) or not replay or not all(isinstance(word, str) and word for word in replay):
            raise ValueError(f"{name}: replay is a command as a nonempty list of arguments")
        entry["replay"] = [text(word, f"{name} replay") for word in replay]
    return entry


def judge(entry, rule, out):
    """The verdict of one rule on one check: pass, fail or error, with a detail."""
    name, status = entry["name"], entry["status"]
    if status in NEVER or status not in rule["expect"]:
        return "fail", f"{name}: {status}, expected " + " or ".join(rule["expect"])
    if status in DEPTH_STATUSES:
        if entry["depth"] is None:
            return "error", f"{name}: {status} without a depth"
        if entry["depth"] < rule["min_depth"]:
            return "fail", f"{name}: {status} to depth {entry['depth']}, below min_depth {rule['min_depth']}"
    if status in TRACE_STATUSES:
        if entry["trace"] is None:
            return "error", f"{name}: {status} without a trace"
        try:
            file_inside(out, entry["trace"])
        except ValueError as error:
            return "error", f"{name}: trace {error}"
    return "pass", ""


def observation(name, entry, rule, out):
    actual = entry or {"name": name, "kind": None, "mode": None, "status": None,
                       "depth": None, "engine": None, "seconds": None, "trace": None, "replay": None}
    verdict, detail = "observed", ""
    if rule is not None:
        if entry is None:
            verdict, detail = "error", f"{name}: the manifest has no such check"
        else:
            verdict, detail = judge(entry, rule, out)
    return {**actual, "rule": rule, "verdict": verdict, "detail": detail}


def collect(attempt_directory, regression_directory, source):
    """Return the saved formal evidence of an attempt, with any manifest-level error."""
    evidence = {"manifest": source["manifest"], "tools": [], "observations": [], "error": ""}
    try:
        attempt = attempt_directory.resolve()
        out = (attempt / "out").resolve()
        if not attempt.is_relative_to(regression_directory.resolve()) or not out.is_relative_to(attempt):
            raise ValueError("attempt output is outside the regression")
        path = file_inside(out, source["manifest"])
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("schema") != SCHEMA or data.keys() != {"schema", "tools", "checks"}:
            raise ValueError(f"expected a {SCHEMA} manifest with tools and checks")
        if not isinstance(data["tools"], list) or not isinstance(data["checks"], list):
            raise ValueError("tools and checks are lists")
        tools = [tool(row) for row in data["tools"]]
        checks = {}
        for row in data["checks"]:
            entry = check(row)
            if entry["name"] in checks:
                raise ValueError(f"{entry['name']}: duplicate formal check")
            checks[entry["name"]] = entry
    except (OSError, RuntimeError, ValueError) as error:
        evidence["error"] = str(error)
        return evidence

    evidence["tools"] = tools
    rules = {rule["check"]: rule for rule in source["rules"]}
    evidence["observations"] = [observation(name, checks.get(name), rules.get(name), out)
                                for name in sorted(checks.keys() | rules.keys())]
    return evidence


def verdict(evidence):
    """Return a formal failure or error when an otherwise passing run disagrees."""
    if evidence["error"]:
        return "error", "formal evidence", evidence["error"]
    for kind in ("error", "fail"):
        found = next((entry for entry in evidence["observations"] if entry["verdict"] == kind), None)
        if found is not None:
            return kind, "formal evidence" if kind == "error" else "formal rules", found["detail"]
    return None
