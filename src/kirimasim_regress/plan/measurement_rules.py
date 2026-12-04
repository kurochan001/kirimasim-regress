# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Read the measurement declarations in a plan and the values from its runners."""

from decimal import Decimal, InvalidOperation
import json
import re

from kirimasim_regress.plan import values as v
from kirimasim_regress.plan.log_goals import relative_path

DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
LIMIT_FIELDS = ("min", "max", "target", "tolerance")


def decimal(value):
    if not isinstance(value, str) or len(value) > 128 or not DECIMAL.fullmatch(value):
        raise ValueError(f"{value!r}: expected a finite decimal string of at most 128 characters")
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError(f"{value!r}: decimal exponent is out of range") from None
    if abs(number.adjusted()) > 10000:
        raise ValueError(f"{value!r}: decimal exponent is out of range")
    return number


def identity(row):
    name, unit = row.get("name"), row.get("unit")
    if not isinstance(name, str) or not isinstance(unit, str) or not unit or not unit.isprintable() or unit != unit.strip():
        raise ValueError("each measurement needs a name and a nonempty unit")
    return {"name": v.name(name), "unit": unit}


def rule(row):
    if not isinstance(row, dict) or row.keys() - {"name", "unit", *LIMIT_FIELDS}:
        raise ValueError("a measurement rule gives a name, unit and limits")
    fields = {key: row[key] for key in LIMIT_FIELDS if key in row}
    if not fields or (fields.keys() & {"target", "tolerance"} and fields.keys() != {"target", "tolerance"}):
        raise ValueError("give min or max, or give both target and tolerance")
    numbers = {key: decimal(value) for key, value in fields.items()}
    if "tolerance" in numbers and numbers["tolerance"] < 0:
        raise ValueError("the tolerance must be nonnegative")
    if {"min", "max"} <= numbers.keys() and numbers["min"] > numbers["max"]:
        raise ValueError("min must be at most max")
    return {**identity(row), **fields}


def unique(rows, read):
    if not isinstance(rows, list):
        raise ValueError("expected a list of measurements")
    result = {}
    for row in rows:
        entry = read(row)
        name = entry["name"]
        if name in result:
            raise ValueError(f"{name}: duplicate measurement")
        result[name] = entry
    return result


def source(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as error:
            raise ValueError(f"invalid measurements JSON: {error.msg}") from None
    if not isinstance(value, dict) or "manifest" not in value or value.keys() - {"manifest", "rules"}:
        raise ValueError("give a relative measurement manifest path and optional rules")
    return {"manifest": relative_path(value["manifest"]).as_posix(),
            "rules": list(unique(value.get("rules", []), rule).values())}
