# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Read the formal declarations in a plan (docs/notes/m8-formal-proposal.md)."""

import json

from kirimasim_regress.plan import values as v
from kirimasim_regress.plan.log_goals import relative_path

STATUSES = ("proven", "bounded", "violated", "reached", "unreached", "unknown", "timeout", "error")
KINDS = ("assert", "cover", "equivalence")
MODES = ("prove", "bmc", "cover", "equivalence")
# A bounded result says something only up to its depth, so a rule accepts it only
# with a least depth. A violation or a reached cover is accepted only with its trace.
# UNKNOWN, a timeout and an error never satisfy a rule.
DEPTH_STATUSES = ("bounded", "unreached")
TRACE_STATUSES = ("violated", "reached")
NEVER = ("unknown", "timeout", "error")


def check_name(value):
    """A check's name: one or more names joined by "/", such as a task and its property."""
    if not isinstance(value, str) or not value or len(value) > 200:
        raise ValueError(f"{value!r}: a check name is one or more names joined by / (at most 200 characters)")
    for part in value.split("/"):
        v.name(part)
    return value


def depth(value):
    if type(value) is not int or value < 0:
        raise ValueError(f"{value!r}: expected a depth, a whole number of at least 0")
    return value


def rule(row):
    if not isinstance(row, dict) or "check" not in row or "expect" not in row or row.keys() - {"check", "expect", "min_depth"}:
        raise ValueError("a formal rule gives a check, the statuses it expects and an optional min_depth")
    expect = row["expect"]
    if not isinstance(expect, list) or not expect:
        raise ValueError("expect is a nonempty list of statuses")
    for status in expect:
        if status not in STATUSES:
            raise ValueError(f"{status!r}: a status is one of " + ", ".join(STATUSES))
        if status in NEVER:
            raise ValueError(f"{status}: unknown, timeout and error never satisfy a rule")
    if len(set(expect)) != len(expect):
        raise ValueError("expect names a status twice")
    bounded = set(expect) & set(DEPTH_STATUSES)
    if bounded and "min_depth" not in row:
        raise ValueError(f"{', '.join(sorted(bounded))}: give min_depth to accept a bounded result")
    if "min_depth" in row and not bounded:
        raise ValueError("min_depth applies only to bounded or unreached")
    result = {"check": check_name(row["check"]), "expect": list(expect)}
    if "min_depth" in row:
        result["min_depth"] = depth(row["min_depth"])
    return result


def source(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as error:
            raise ValueError(f"invalid formal JSON: {error.msg}") from None
    if not isinstance(value, dict) or "manifest" not in value or value.keys() - {"manifest", "rules"}:
        raise ValueError("give a relative formal manifest path and optional rules")
    rules = value.get("rules", [])
    if not isinstance(rules, list):
        raise ValueError("expected a list of formal rules")
    result = {}
    for row in rules:
        entry = rule(row)
        if entry["check"] in result:
            raise ValueError(f"{entry['check']}: duplicate formal rule")
        result[entry["check"]] = entry
    return {"manifest": relative_path(value["manifest"]).as_posix(), "rules": list(result.values())}
