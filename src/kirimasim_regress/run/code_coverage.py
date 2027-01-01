# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Collect, exclude and judge native code points by their declared coverage build."""

from collections import defaultdict
import json
from pathlib import Path

from kirimasim_regress.plan.model import digest
from kirimasim_regress.plan.rtl_goals import KINDS
from kirimasim_regress.run.functional_coverage import measure, observe, point_rows
from kirimasim_regress.run.log_coverage import STATES
from kirimasim_regress.run.rtl_counters import merge_code, reviewed_exclusions, score
from kirimasim_regress.run.verilator_coverage import VerilatorMerge

SCHEMA = "kirimasim-regress.code-coverage/1"
FILE = "coverage/code.json"


def declared_builds(run):
    if "code_coverage" in run.spec:
        return run.spec["code_coverage"]["builds"]
    if "build" in run.spec:
        return [run.build["name"] if run.build else run.spec["build"]]
    return []


def build_measurement(build, evidence, sources, merger, requested_exclusions, root):
    primary = [(index, row) for index, row in evidence if not row["diagnostic"]]
    eligible = [row for index, row in primary if sources[index]]
    versions = {row["version"] for row in eligible}
    any_version = next((row["version"] for _, row in primary if row["version"] is not None), None)
    version = next(iter(versions)) if len(versions) == 1 else any_version
    points, fingerprint, error = {}, None, None
    if len(versions) > 1:
        error = "different Verilator versions for this build"
    elif eligible:
        root = eligible[0]["source_root"]
        points, fingerprint, error = measure(primary, sources, lambda files: merge_code(merger, files, version, root))
    exclusions = {}
    if points:
        try:
            exclusions = reviewed_exclusions(points, requested_exclusions, root)
        except ValueError as failure:
            error = str(failure)
    row = {"build": build, "version": version, "fingerprint": fingerprint, "points": point_rows(points),
           "exclusions": list(exclusions.values()), "evidence": [index for index, _ in evidence], "error": error,
           "items": sorted({row["item"] for _, row in primary})}
    return row, points, exclusions


def collect(model, attempts, directory, partial, interrupted, command, root=None):
    plan = model.get("coverage", {})
    requirements, exclusions = defaultdict(list), defaultdict(list)
    for goal in plan.get("code", []):
        requirements[goal["build"]].append(goal)
    for exclusion in plan.get("exclude", []):
        exclusions[exclusion["build"]].append(exclusion)
    evidence_root = Path(root or directory)
    evidence_files = [e["evidence"] for values in exclusions.values() for e in values
                      if not e["evidence"].startswith(("http://", "https://"))]
    if evidence_files and not any((evidence_root / path).is_file() for path in evidence_files):
        # A plan may be read through a relative path while its output is in a
        # temporary directory; the output's parent is the conventional plan root.
        evidence_root = Path(directory).resolve().parent
    data = {"schema": SCHEMA, "kind": "code", "plan_digest": digest(model), "partial": partial,
            "interrupted": interrupted, "unselected_builds": [], "goals": [], "measurements": [], "observations": []}
    by_build, sources = defaultdict(list), {}
    merger = VerilatorMerge(command)
    for run in sorted(attempts, key=lambda row: (row.order, row.seed is not None, row.seed or 0, row.attempt)):
        if run.kind == "test" and any(build in requirements for build in declared_builds(run)):
            for row, cases in observe(run, directory, code=True):
                build = row["configuration"]
                if build in requirements:
                    data["observations"].append(row)
                    index = len(data["observations"])
                    by_build[build].append((index, row))
                    sources[index] = cases
    for build, goals in requirements.items():
        if build not in by_build and partial:
            data["unselected_builds"].append(build)
            continue
        measurement, points, excluded = build_measurement(
            build, by_build[build], sources, merger, exclusions[build], evidence_root)
        data["measurements"].append(measurement)
        for goal in goals:
            for kind in KINDS:
                if kind not in goal:
                    continue
                result = score(points, goal["scope"], kind, goal[kind], excluded)
                if measurement["error"]:
                    result.update(status="not measured", total=0, counted=0, missed=[], excluded=[])
                data["goals"].append({"build": build, "scope": goal["scope"], "kind": kind, "required": goal[kind],
                                      "version": measurement["version"], "measurement": len(data["measurements"]),
                                      "items": measurement["items"], **result})
    return data


def blocked_items(data):
    return {item for goal in (data or {}).get("goals", []) if goal["status"] != "reached" for item in goal["items"]}


def has_blocking_goal(data):
    return any(goal["status"] != "reached" for goal in (data or {}).get("goals", []))


def read_saved(directory, plan_digest, required=False):
    path = directory / FILE
    if not path.exists() and not required:
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("schema") != SCHEMA or data.get("kind") != "code"
        or data.get("plan_digest") != plan_digest or any(type(data.get(key)) is not bool for key in ("partial", "interrupted"))
        or any(not isinstance(data.get(key), list) for key in ("goals", "measurements", "observations", "unselected_builds"))):
        raise ValueError(f"{FILE}: invalid schema, evidence or plan digest")
    for row in data["goals"]:
        if (not isinstance(row, dict) or not isinstance(row.get("status"), str) or row["status"] not in STATES
            or any(not isinstance(row.get(key), str) for key in ("build", "scope", "kind"))
            or type(row.get("measurement")) is not int or not 1 <= row["measurement"] <= len(data["measurements"])
            or not isinstance(row.get("items"), list) or any(not isinstance(item, str) for item in row["items"])
            or any(type(row.get(key)) is not int or row[key] < 0 for key in ("raw_counted", "raw_total", "counted", "total"))):
            raise ValueError(f"{FILE}: invalid code coverage goal")
    for row in data["measurements"]:
        if (not isinstance(row, dict) or not isinstance(row.get("build"), str)
            or any(not isinstance(row.get(key), list) or any(not isinstance(entry, dict) for entry in row[key])
                   for key in ("points", "exclusions"))):
            raise ValueError(f"{FILE}: invalid code coverage measurement")
        for point in row["points"]:
            if (any(not isinstance(point.get(key), str) for key in ("kind", "hierarchy", "source", "label", "id"))
                or any(type(point.get(key)) is not int or point[key] < 0 for key in ("hits", "line"))):
                raise ValueError(f"{FILE}: invalid RTL point")
        if any(not isinstance(entry.get("point"), str) for entry in row["exclusions"]):
            raise ValueError(f"{FILE}: invalid RTL exclusion")
    if any(not isinstance(name, str) for name in data["unselected_builds"]):
        raise ValueError(f"{FILE}: invalid unselected build")
    for row in data["observations"]:
        if (not isinstance(row, dict) or not isinstance(row.get("test"), str) or not isinstance(row.get("errors"), list)
            or any(not isinstance(error, str) for error in row["errors"])):
            raise ValueError(f"{FILE}: invalid code coverage observation")
    return data
