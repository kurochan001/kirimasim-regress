# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Evaluate functional goals against the native databases of passing cases."""

from collections import defaultdict
from dataclasses import asdict
import json
import re

from kirimasim_regress.plan.log_goals import goal_specs, relative_path
from kirimasim_regress.plan.model import digest
from kirimasim_regress.run.log_coverage import STATES, VERDICTS, file_inside, scopes
from kirimasim_regress.run.rtl_counters import code_points
from kirimasim_regress.run.verilator_coverage import VerilatorMerge, functional_points

SCHEMA = "kirimasim-regress.functional-coverage/1"
MANIFEST_SCHEMA = "kirimasim-regress.functional-cases/1"
CODE_MANIFEST_SCHEMA = "kirimasim-regress.code-cases/1"
FILE = "coverage/functional.json"


def read_manifest(path, schema):
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("schema") != schema or data.get("simulator") != "verilator"
        or not isinstance(data.get("version"), str) or not data["version"].strip()
        or not isinstance(data.get("cases"), list) or not data["cases"]):
        raise ValueError(f"expected a {schema} manifest with a Verilator version and cases")
    keys = ("configuration", "case", "kind", "result", "database", "fingerprint")
    cases, identities, files = [], set(), set()
    for number, case in enumerate(data["cases"], 1):
        if (not isinstance(case, dict) or any(not isinstance(case.get(key), str) or not case[key].strip() for key in keys)
            or case["kind"] not in ("functional", "diagnostic") or case["result"] not in VERDICTS
            or not re.fullmatch(r"[0-9a-f]{64}", case["fingerprint"])):
            raise ValueError(f"case {number}: invalid configuration, case, kind, result, database or fingerprint")
        configuration, label = case["configuration"], case["case"]
        identity, file_key = (configuration, label), (configuration, relative_path(case["database"]))
        if identity in identities or file_key in files:
            raise ValueError(f"{configuration}/{label}: duplicate case or database")
        identities.add(identity)
        files.add(file_key)
        cases.append({key: case[key] for key in keys})
    return data, cases


def point_rows(points):
    return [dict(asdict(point), hits=count) for point, count in sorted(points.items())]


def observation(run, configuration=None, version=None):
    return {"item": run.item, "test": run.test, "seed": run.seed, "attempt": run.attempt, "diagnostic": run.wave,
            "result": run.klass, "origin": "manifest", "simulator": "verilator", "configuration": configuration,
            "version": version, "cases": [], "errors": [], "incomplete": False}


def observe(run, directory, *, code=False):
    source = run.spec.get("code_coverage" if code else "functional_coverage")
    declared = source.get("builds", []) if code and source else []
    if code and not declared and "build" in run.spec:
        declared = [run.build["name"] if run.build else run.spec["build"]]
    waiting = [(observation(run, build), {}) for build in (declared or [None])]
    if run.start is None or run.directory is None:
        return waiting
    kind = "code" if code else "functional"
    try:
        if source is None:
            raise ValueError(f"the test has no {kind} coverage manifest")
        attempt = run.directory.resolve()
        out = (attempt / "out").resolve()
        if not attempt.is_relative_to(directory) or not out.is_relative_to(attempt):
            raise ValueError("attempt output is outside the regression")
        manifest, cases = read_manifest(file_inside(out, source["manifest"]), CODE_MANIFEST_SCHEMA if code else MANIFEST_SCHEMA)
        version = manifest["version"]
        source_root = manifest.get("source_root")
        if code and (not isinstance(source_root, str) or any(case["configuration"] not in declared for case in cases)):
            raise ValueError("the code manifest needs source_root and declared configurations")
    except (OSError, ValueError, RuntimeError) as error:
        for row, _ in waiting:
            row["errors"].append(str(error))
            row["incomplete"] = not run.wave and run.klass == "pass"
        return waiting

    configurations, seen = {}, defaultdict(set)
    for case in cases:
        configuration = case["configuration"]
        if configuration not in configurations:
            configurations[configuration] = (observation(run, configuration, version), {})
        row, sources = configurations[configuration]
        if code:
            row["source_root"] = source_root
        credited = not run.wave and run.klass == case["result"] == "pass" and case["kind"] == "functional"
        entry = {**case, "path": None, "points": [], "eligible": credited}
        row["cases"].append(entry)
        try:
            path = file_inside(out, case["database"])
            if path in seen[configuration]:
                raise ValueError("duplicate resolved database in configuration")
            seen[configuration].add(path)
            entry["path"] = path.relative_to(directory).as_posix()
            points = code_points(path, version, source_root) if code else functional_points(path, version)
        except (OSError, ValueError) as error:
            row["errors"].append(f"{case['case']}: {error}")
            row["incomplete"] |= credited
        else:
            entry["points"] = point_rows(points)
            if credited:
                sources[path] = (case["fingerprint"], points)
    for build in declared:
        if build not in configurations:
            row = observation(run, build, version)
            row["errors"].append("no case is present for this declared build")
            row["incomplete"] = not run.wave and run.klass == "pass"
            configurations[build] = (row, {})
    return list(configurations.values())


def evaluate(points, selector, name, required):
    values = [count for point, count in points.items()
              if (point.group == name if selector == "group" else point.kind == "user" and point.hierarchy == name)]
    if not values or (selector == "cover" and len(values) != 1):
        return "not measured", None, None
    if selector == "cover":
        hits = values[0]
        return ("reached" if hits >= required else "not reached"), hits, None
    covered, total = sum(value > 0 for value in values), len(values)
    return ("reached" if covered * 100 >= total * required else "not reached"), covered, total


def measure(groups, sources, merge):
    primary = {path: entry for index, _ in groups for path, entry in sources[index].items()}
    if any(row["incomplete"] for _, row in groups) or not primary:
        return {}, None, None
    if len(primary) != sum(len(sources[index]) for index, _ in groups):
        return {}, None, "a database was reused by different primary attempts"
    fingerprints = {value[0] for value in primary.values()}
    if len(fingerprints) != 1:
        return {}, None, "different design or instrumentation fingerprints in the scope"
    fingerprint = next(iter(fingerprints))
    try:
        points = merge({path: value[1] for path, value in primary.items()})
    except (OSError, ValueError) as error:
        return {}, fingerprint, str(error)
    return points, fingerprint, None


def requirements_for(model):
    return {item["id"]: functional for item in model["item"] if "goals" in item.get("coverage", {})
            if (functional := goal_specs(item["coverage"]["goals"])[1])}


def collect(model, requirements, attempts, directory, partial, interrupted, command):
    data = {"schema": SCHEMA, "kind": "functional", "plan_digest": digest(model), "partial": partial,
            "interrupted": interrupted, "goals": [], "measurements": [], "observations": []}
    by_item, sources = defaultdict(list), {}
    merger = VerilatorMerge(command)
    for run in sorted(attempts, key=lambda row: (row.order, row.seed is not None, row.seed or 0, row.attempt)):
        if run.kind == "test" and run.item in requirements:
            for row, cases in observe(run, directory):
                data["observations"].append(row)
                index = len(data["observations"])
                by_item[run.item].append((index, row))
                sources[index] = cases
    for item, specs in requirements.items():
        for over in ("item", "test", "run"):
            required = [(selector, name, minimum) for (selector, name, scope), minimum in specs.items() if scope == over]
            if not required:
                continue
            for group, primary, diagnostics in scopes(by_item[item], over):
                _, configuration, simulator, version, test, seed = group
                points, fingerprint, error = measure(primary, sources, lambda files: merger.merge(files, version))
                scope = {"item": item, "over": over, "configuration": configuration, "simulator": simulator,
                         "version": version, "test": test, "seed": seed}
                data["measurements"].append({**scope, "fingerprint": fingerprint, "points": point_rows(points),
                                             "evidence": [index for index, _ in primary + diagnostics], "error": error})
                number = len(data["measurements"])
                for selector, name, minimum in required:
                    status, count, total = evaluate(points, selector, name, minimum)
                    data["goals"].append({**scope, "selector": selector, "goal": name, "required": minimum,
                                          "counted": count, "total": total, "status": status, "measurement": number})
    return data


def read_saved(directory, plan_digest, required=False):
    path = directory / FILE
    if not path.exists() and not required:
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("schema") != SCHEMA or data.get("kind") != "functional"
        or data.get("plan_digest") != plan_digest or any(type(data.get(key)) is not bool for key in ("partial", "interrupted"))
        or any(not isinstance(data.get(key), list) for key in ("goals", "measurements", "observations"))):
        raise ValueError(f"{FILE}: invalid schema, evidence or plan digest")
    for row in data["goals"]:
        if (not isinstance(row, dict) or not isinstance(row.get("status"), str) or row["status"] not in STATES
            or row.get("selector") not in ("group", "cover") or row.get("over") not in ("item", "test", "run")
            or any(not isinstance(row.get(key), str) for key in ("item", "goal", "simulator"))
            or any(row.get(key) is not None and not isinstance(row[key], str)
                   for key in ("configuration", "test", "version"))
            or any(row.get(key) is not None and (type(row[key]) is not int or row[key] < 0)
                   for key in ("seed", "counted", "total"))
            or type(row.get("required")) not in (int, float) or not row["required"] > 0
            or type(row.get("measurement")) is not int or not 1 <= row["measurement"] <= len(data["measurements"])):
            raise ValueError(f"{FILE}: invalid functional goal")
    for row in data["measurements"]:
        if (not isinstance(row, dict) or not isinstance(row.get("item"), str) or not isinstance(row.get("points"), list)
            or any(row.get(key) is not None and not isinstance(row[key], str) for key in ("configuration", "error"))
            or any(not isinstance(point, dict) or type(point.get("hits")) is not int or point["hits"] < 0
                   or not isinstance(point.get("hierarchy"), str) or not isinstance(point.get("source"), str)
                   or type(point.get("line")) is not int for point in row["points"])):
            raise ValueError(f"{FILE}: invalid functional measurement")
    for row in data["observations"]:
        if (not isinstance(row, dict) or not isinstance(row.get("item"), str) or not isinstance(row.get("errors"), list)
            or any(not isinstance(error, str) for error in row["errors"])):
            raise ValueError(f"{FILE}: invalid functional observation")
    return data
