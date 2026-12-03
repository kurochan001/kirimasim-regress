# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Input forms for the named goals and sources of M3a."""

import json
from pathlib import PurePosixPath
import re

from kirimasim_regress.plan import values as v

DEFAULT_PATTERN = r"COVER (\S+)"


def log_pattern(value):
    text = v.text(value)
    try:
        pattern = re.compile(text)
    except re.error as error:
        raise ValueError(f"invalid log goal pattern: {error}") from None
    if pattern.groups != 1:
        raise ValueError("the log goal pattern needs exactly one capture group")
    return text


def relative_path(value):
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise ValueError("expected a relative file path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or not path.parts or "\x00" in value:
        raise ValueError("expected a relative file path inside the declared output")
    return path


def log_source(value):
    if isinstance(value, str):
        text = v.text(value)
        value = {"stdout": True} if text.casefold() == "stdout" else {"manifest": text}
    if isinstance(value, dict):
        if value.keys() == {"stdout"} and value["stdout"] is True:
            return value
        if value.keys() == {"manifest"}:
            return {"manifest": relative_path(value["manifest"]).as_posix()}
    raise ValueError("give stdout = true or one relative manifest path")


def goal_specs(values):
    """Interpret a short cell list or the goal records of a plan."""
    entries = [{"goal": name.strip()} for name in values.split(";")] if isinstance(values, str) else values
    if not isinstance(entries, list) or not entries:
        raise ValueError("expected a nonempty list of log goals")
    found = {}
    for entry in entries:
        if not isinstance(entry, dict) or entry.keys() - {"goal", "hits", "over"}:
            raise ValueError("each log goal gives goal, optional hits and optional over")
        name, hits, over = entry.get("goal"), entry.get("hits", 1), entry.get("over", "item")
        if not isinstance(name, str) or not re.fullmatch(r"\S+", name):
            raise ValueError("a log goal name must be one nonempty token")
        if type(hits) is not int or hits < 1 or over not in ("item", "test", "run"):
            raise ValueError(f"{name}: give positive hits and one of item, test or run")
        key = (name, over)
        if key in found:
            raise ValueError(f"{name}: duplicate log goal for scope {over}")
        found[key] = hits
    return found


def goal_cell(value):
    text = v.text(value)
    if text.startswith("["):
        try:
            value = json.loads(text)
        except json.JSONDecodeError as error:
            raise ValueError(f"invalid log goals array: {error}") from None
        goal_specs(value)
        return value
    return text
