# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Collect a runner's measurements and apply its test's decimal limits."""

from fractions import Fraction
import json

from kirimasim_regress.plan.measurement_rules import decimal, identity, unique
from kirimasim_regress.run.log_coverage import file_inside

SCHEMA = "kirimasim-regress.measurements/1"


def measured(row):
    if not isinstance(row, dict) or row.keys() != {"name", "unit", "value"}:
        raise ValueError("a measured value gives a name, unit and value")
    decimal(row["value"])
    return identity(row) | {"value": row["value"]}


def outside(value, rule):
    number = decimal(value)
    if "target" in rule:
        # Decimal subtraction can round under the current context. These
        # fractions preserve equality at a declared tolerance boundary.
        distance = abs(Fraction(number) - Fraction(decimal(rule["target"])))
        return distance > Fraction(decimal(rule["tolerance"]))
    return (("min" in rule and number < decimal(rule["min"]))
            or ("max" in rule and number > decimal(rule["max"])))


def observation(name, value, rule):
    actual = value or {"name": name, "unit": None, "value": None}
    status, detail = "observed", ""
    if rule is not None:
        if value is None:
            status, detail = "error", f"{name}: no value was recorded"
        elif value["unit"] != rule["unit"]:
            status, detail = "error", f"{name}: unit {value['unit']!r}, expected {rule['unit']!r}"
        elif outside(value["value"], rule):
            status = "fail"
            detail = f"{name}: {value['value']} {value['unit']} is outside its limits"
        else:
            status = "pass"
    return {**actual, "rule": rule, "status": status, "detail": detail}


def collect(attempt_directory, regression_directory, source):
    """Return saved measurement rows and any manifest-level error."""
    evidence = {"manifest": source["manifest"], "observations": [], "error": ""}
    try:
        attempt = attempt_directory.resolve()
        out = (attempt / "out").resolve()
        if not attempt.is_relative_to(regression_directory.resolve()) or not out.is_relative_to(attempt):
            raise ValueError("attempt output is outside the regression")
        path = file_inside(out, source["manifest"])
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("schema") != SCHEMA:
            raise ValueError(f"expected a {SCHEMA} manifest")
        values = unique(data.get("values"), measured)
    except (OSError, RuntimeError, ValueError) as error:
        evidence["error"] = str(error)
        return evidence

    rules = {rule["name"]: rule for rule in source["rules"]}
    evidence["observations"] = [observation(name, values.get(name), rules.get(name))
                                for name in sorted(values.keys() | rules.keys())]
    return evidence


def verdict(evidence):
    """Return a measurement failure or error when an otherwise passing run disagrees."""
    if evidence["error"]:
        return "error", "measurement evidence", evidence["error"]
    for kind in ("error", "fail"):
        found = next((entry for entry in evidence["observations"] if entry["status"] == kind), None)
        if found is not None:
            return kind, "measurement evidence" if kind == "error" else "measurement limits", found["detail"]
    return None
