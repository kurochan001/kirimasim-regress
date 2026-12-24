# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Plan fields for native RTL coverage goals, sources and reviewed exclusions."""

import json
import re

from kirimasim_regress.plan import values as v
from kirimasim_regress.plan.log_goals import relative_path

KINDS = ("line", "branch", "expr", "toggle", "fsm_state", "fsm_arc")
CODE_FIELDS = ("build", "scope", "sources", *KINDS)
EXCLUSION_FIELDS = ("build", "kind", "point", "reason", "evidence", "approved_by")


def code_source(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as error:
            raise ValueError(f"invalid code coverage source: {error}") from None
    if (not isinstance(value, dict) or value.keys() != {"manifest", "builds"}
        or not isinstance(value["builds"], list) or not value["builds"]):
        raise ValueError("give a relative manifest and a nonempty builds list")
    builds = [v.name(name) for name in value["builds"]]
    if len(set(builds)) != len(builds):
        raise ValueError("a code coverage build is declared twice")
    return {"manifest": relative_path(value["manifest"]).as_posix(), "builds": builds}


def source_pattern(value):
    """The expression of a pattern for source files: * and ? stay in one directory, and ** crosses directories."""
    parts = re.split(r"(\*\*/|\*\*|\*|\?)", relative_path(value).as_posix())
    wild = {"**/": "(?:[^/]+/)*", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(wild.get(part) or re.escape(part) for part in parts))


def code_goal(value):
    if value.keys() - set(CODE_FIELDS) or not {"build", "scope"} <= value.keys() or not value.keys() & set(KINDS):
        raise ValueError("give build, scope and at least one known code coverage kind")
    scope = v.text(value["scope"])
    if not re.fullmatch(r"[^\s.*?]+(?:\.[^\s.*?]+)*", scope):
        raise ValueError("give a hierarchy without wildcards")
    goal = {"build": v.name(value["build"]), "scope": scope}
    if "sources" in value:
        goal["sources"] = v.text_list(value["sources"])
        if not goal["sources"]:
            raise ValueError("sources: give at least one pattern")
        for pattern in goal["sources"]:
            try:
                source_pattern(pattern)
            except ValueError as error:
                raise ValueError(f"sources: {pattern}: {error}") from None
    for kind in KINDS:
        if kind in value:
            raw = value[kind]
            if type(raw) not in (int, float, str):
                raise ValueError(f"{kind}: give a percentage")
            try:
                amount = float(raw)
            except (ValueError, OverflowError):
                raise ValueError(f"{kind}: give a percentage") from None
            if not 0 < amount <= 100:
                raise ValueError(f"{kind}: give a percentage greater than zero and at most 100")
            goal[kind] = int(amount) if amount.is_integer() else amount
    return goal


def exclusion(value):
    if value.keys() != set(EXCLUSION_FIELDS):
        raise ValueError(f"give {', '.join(EXCLUSION_FIELDS)}")
    result = {key: v.text(value[key]) for key in EXCLUSION_FIELDS}
    result["build"] = v.name(result["build"])
    if result["kind"] not in KINDS or not re.fullmatch(r"[0-9a-f]{64}", result["point"]):
        raise ValueError("give a known code coverage kind and the full point identifier")
    return result
