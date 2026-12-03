# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Input forms for log and functional coverage goals and sources."""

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


def functional_source(value):
    if isinstance(value, str):
        value = {"manifest": v.text(value)}
    if isinstance(value, dict) and value.keys() == {"manifest"}:
        return {"manifest": relative_path(value["manifest"]).as_posix()}
    raise ValueError("give one relative functional coverage manifest path")


def goal_specs(values):
    """Interpret coverage goals while preserving their original plan representation."""
    entries = [{"goal": name.strip()} for name in values.split(";")] if isinstance(values, str) else values
    if not isinstance(entries, list) or not entries:
        raise ValueError("expected a nonempty list of coverage goals")
    log, functional = {}, {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("each coverage goal is a record")
        selectors = entry.keys() & {"goal", "group", "cover"}
        if len(selectors) != 1:
            raise ValueError("each coverage goal gives one of goal, group or cover")
        selector = next(iter(selectors))
        threshold = "percent" if selector == "group" else "hits"
        if entry.keys() - {selector, threshold, "over"}:
            raise ValueError(f"a {selector} coverage goal takes {threshold} and over")
        name, minimum, over = entry[selector], entry.get(threshold, 100 if selector == "group" else 1), entry.get("over", "item")
        if not isinstance(name, str) or not re.fullmatch(r"\S+", name):
            raise ValueError("a coverage goal name must be one nonempty token")
        if over not in ("item", "test", "run"):
            raise ValueError(f"{name}: give one of item, test or run")
        if threshold == "percent":
            if type(minimum) not in (int, float) or not 0 < minimum <= 100:
                raise ValueError(f"{name}: give a percent greater than zero and at most 100")
        elif type(minimum) is not int or minimum < 1:
            raise ValueError(f"{name}: give a positive integer hit count")
        found, key = (log, (name, over)) if selector == "goal" else (functional, (selector, name, over))
        if key in found:
            raise ValueError(f"{name}: duplicate {selector} coverage goal for scope {over}")
        found[key] = minimum
    return log, functional


def goal_cell(value):
    text = v.text(value)
    if text.startswith("["):
        try:
            value = json.loads(text)
        except json.JSONDecodeError as error:
            raise ValueError(f"invalid coverage goals array: {error}") from None
        goal_specs(value)
        return value
    return text
