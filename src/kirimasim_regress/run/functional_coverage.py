# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Evaluate functional goals against the native databases of passing cases."""

from collections import defaultdict
from dataclasses import asdict
import json
import re

from kirimasim_regress.plan.log_goals import goal_specs, relative_path
from kirimasim_regress.plan.model import consumers, digest
from kirimasim_regress.run import kirimasim_coverage
from kirimasim_regress.run.log_coverage import STATES, saved_document, VERDICTS, file_inside, scopes
from kirimasim_regress.run.rtl_counters import code_points
from kirimasim_regress.run.verilator_coverage import VerilatorMerge, functional_points

SCHEMA = "kirimasim-regress.functional-coverage/1"
POINT_SET_SCHEMA = "kirimasim-regress.functional-coverage/2"  # some points stand once in point_sets, with counts apart
MANIFEST_SCHEMA = "kirimasim-regress.functional-cases/1"
CODE_MANIFEST_SCHEMA = "kirimasim-regress.code-cases/1"
FILE = "coverage/functional.json"


def read_manifest(data, schema):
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


def observation(run, configuration=None, version=None, simulator="verilator", origin="manifest"):
    return {"item": run.item, "test": run.test, "seed": run.seed, "attempt": run.attempt, "diagnostic": run.wave,
            "result": run.klass, "origin": origin, "simulator": simulator, "configuration": configuration,
            "version": version, "cases": [], "errors": [], "incomplete": False}


def kirimasim_builds(model):
    return {build["name"].casefold(): build["name"] for build in model["build"] if build.get("simulator") == "kirimasim"}


def observe_build(run, directory, build, files, kind):
    """The observation of a build that the plan gives to kirimasim itself. Its result file lies in the attempt. Nothing
    of a run that did not pass is counted, so what is wrong with its files is not reported beside its verdict."""
    def row(*fields):
        return observation(*fields, origin="build")

    found, sources = row(run, build, files.version, "kirimasim"), {}
    if run.start is None or run.directory is None:
        return [(found, sources)]
    case = {"configuration": build, "case": run.test, "kind": "functional", "result": run.klass, "run": "result.json"}
    try:
        attempt = run.directory.resolve()
        if not attempt.is_relative_to(directory):
            raise ValueError("the attempt is outside the regression")
        found, sources = kirimasim_coverage.observe(run, directory, attempt, {"cases": [case]}, row, files, kind)[build]
        found["version"] = found["version"] or files.version
    except (OSError, ValueError, RuntimeError) as error:
        found["errors"].append(str(error))
        found["incomplete"] = not run.wave and run.klass == "pass"
    if run.klass != "pass":
        found["errors"].clear()
    return [(found, sources)]


def observe(run, directory, *, code=False, files=None, builds=None):
    """builds has the names of the plan's own builds for kirimasim."""
    if build := (builds or {}).get(run.spec.get("build", "").casefold()):
        return observe_build(run, directory, build, files, "code" if code else "functional")
    source = run.spec.get("code_coverage" if code else "functional_coverage")
    declared = source.get("builds", []) if code and source else []
    if code and not declared and "build" in run.spec:
        declared = [run.build["name"] if run.build else run.spec["build"]]
    # Without a manifest nobody has said yet which simulator ran.
    waiting = [(observation(run, build, simulator="unknown"), {}) for build in (declared or [None])]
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
        data = json.loads(file_inside(out, source["manifest"]).read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("schema") == kirimasim_coverage.MANIFEST_SCHEMA:
            configurations = kirimasim_coverage.observe(run, directory, out, data, observation, files, kind, declared)
            return with_missing_builds(run, configurations, declared)
        manifest, cases = read_manifest(data, CODE_MANIFEST_SCHEMA if code else MANIFEST_SCHEMA)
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
    return with_missing_builds(run, configurations, declared)


def with_missing_builds(run, configurations, declared):
    """The observations of a manifest, with one that says so for each declared build without a case."""
    found = next(row for row, _ in configurations.values())
    for build in declared:
        if build not in configurations:
            row = observation(run, build, found["version"], found["simulator"])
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


def saved_points(data, row):
    """The points of a measurement or a case with their hits. A row of schema 2 names a point set and has only counts."""
    if "point_set" not in row:
        return row["points"]
    if row["point_set"] is None:
        return []
    return [dict(point, hits=count) for point, count in zip(data["point_sets"][row["point_set"]], row["counts"])]


def measurement_names(primary, sources, files):
    """Use names that agree among the credited cases. Older files can omit them."""
    vectors = {files.bin_names[path] for index, _ in primary for path in sources[index] if path in files.bin_names}
    if not vectors:
        return ()
    if len(vectors) == 1:
        return vectors.pop()
    names = []
    for column in zip(*vectors, strict=True):
        present = set(column) - {None}
        names.append(present.pop() if len(present) == 1 else None)
    return tuple(names) if any(names) else ()


def missed_points(data):
    """The points that were not reached, with the number of their measurement. A file of kirimasim holds every covergroup
    of the testbench, so only the points of the measurement's own goals are named."""
    goals = defaultdict(list)
    for goal in data["goals"]:
        goals[goal["measurement"]].append((goal["selector"], goal["goal"]))
    for number, measurement in enumerate(data["measurements"], 1):
        names = data["bin_name_sets"][measurement["bin_names"]] if "bin_names" in measurement else ()
        for index, point in enumerate(saved_points(data, measurement)):
            if point["hits"] < point.get("at_least", 1) and ("point_set" not in measurement or any(
                    kirimasim_coverage.belongs(point, *goal) for goal in goals[number])):
                if names and names[index]:
                    point = dict(point, bin_name=names[index])
                yield number, measurement, point


def requirements_for(model):
    return {item["id"]: functional for item in model["item"] if "goals" in item.get("coverage", {})
            if (functional := goal_specs(item["coverage"]["goals"])[1])}


def collect(model, requirements, attempts, directory, partial, interrupted, command, files=None):
    data = {"schema": SCHEMA, "kind": "functional", "plan_digest": digest(model), "partial": partial,
            "interrupted": interrupted, "goals": [], "measurements": [], "observations": []}
    by_item, sources = defaultdict(list), {}
    name_sets = {}
    merger, files = VerilatorMerge(command), files or kirimasim_coverage.Files(code=False)
    point_sets, builds = files.sets["functional"].rows, kirimasim_builds(model)
    shared = consumers(model)
    for run in sorted(attempts, key=lambda row: (row.order, row.seed is not None, row.seed or 0, row.attempt)):
        if run.kind != "test":
            continue
        items = [name for name in shared.get(run.test, (run.item,)) if name in requirements]
        if items:
            for row, cases in observe(run, directory, files=files, builds=builds):
                data["observations"].append(row)
                index = len(data["observations"])
                for item in items:
                    by_item[item].append((index, row))
                sources[index] = cases
    for item, specs in requirements.items():
        for over in ("item", "test", "run"):
            required = [(selector, name, minimum) for (selector, name, scope), minimum in specs.items() if scope == over]
            if not required:
                continue
            for group, primary, diagnostics in scopes(by_item[item], over):
                origin, configuration, simulator, version, test, seed = group
                scope = {"item": item, "over": over, "configuration": configuration, "simulator": simulator,
                         "version": version, "test": test, "seed": seed}
                if origin == "build":  # a runner can use the name of a build of the plan for its own configuration
                    scope["origin"] = origin
                if simulator == "kirimasim":
                    chosen, counts, fingerprint, error = kirimasim_coverage.measure(primary, sources, "functional")
                    points = [] if chosen is None else point_sets[chosen]
                    groups = {name for selector, name, _ in required if selector == "group"}
                    measured = {"point_set": chosen, "counts": counts, "notes": kirimasim_coverage.notes(points, groups)}
                    if chosen is not None and (names := measurement_names(primary, sources, files)):
                        measured["bin_names"] = name_sets.setdefault(names, len(name_sets))
                else:
                    points, fingerprint, error = measure(primary, sources, lambda files: merger.merge(files, version))
                    measured = {"points": point_rows(points)}
                data["measurements"].append({**scope, "fingerprint": fingerprint, **measured,
                                             "evidence": [index for index, _ in primary + diagnostics], "error": error})
                number = len(data["measurements"])
                for selector, name, minimum in required:
                    status, count, total = (kirimasim_coverage.evaluate(points, counts, selector, name, minimum)
                                            if simulator == "kirimasim" else evaluate(points, selector, name, minimum))
                    data["goals"].append({**scope, "selector": selector, "goal": name, "required": minimum,
                                          "counted": count, "total": total, "status": status, "measurement": number})
    if any(row["simulator"] == "kirimasim" for row in data["observations"]):
        data["schema"] = POINT_SET_SCHEMA
        kirimasim_coverage.number_sets(data, point_sets)
        if name_sets:
            data["bin_name_sets"] = list(name_sets)
    return data


def valid_point_sets(data, own_fields):
    """Whether the point sets of schema 2 are complete and every row that names one has a count for each point. own_fields
    says whether a point has the fields that only its kind of coverage needs."""
    sets = data.get("point_sets")
    if (not isinstance(sets, list) or any(not isinstance(points, list) or not points for points in sets)
        or any(not isinstance(point, dict) or any(not isinstance(point.get(key), str) for key in ("kind", "hierarchy", "source", "label"))
               or any(type(point.get(key)) is not int for key in ("line", "column")) or not own_fields(point)
               for points in sets for point in points)):
        return False
    rows = [*data["measurements"], *(case for row in data["observations"] for case in row.get("cases", []))]
    return all(row["point_set"] is None or type(row["point_set"]) is int and 0 <= row["point_set"] < len(sets)
               and isinstance(row.get("counts"), list) and len(row["counts"]) == len(sets[row["point_set"]])
               and all(type(count) is int and count >= 0 for count in row["counts"]) for row in rows if "point_set" in row)


def validate_bin_names(data):
    """A measurement can refer only to a vector as long as its point set."""
    table = data.get("bin_name_sets", [])
    if not isinstance(table, list):
        raise ValueError(f"{FILE}: invalid bin name table")
    for names in table:
        if not isinstance(names, list) or not names or any(
                name is not None and (not isinstance(name, str) or not name.strip() or not name.isprintable()) for name in names):
            raise ValueError(f"{FILE}: invalid bin name set")
    for row in data["measurements"]:
        if "bin_names" not in row:
            continue
        number = row["bin_names"]
        if (type(number) is not int or not 0 <= number < len(table)
                or row.get("point_set") is None or len(table[number]) != len(row["counts"])):
            raise ValueError(f"{FILE}: invalid reference to bin names")


def read_saved(directory, plan_digest, required=False, *, read=None):
    data = saved_document(directory, FILE, required, read)
    if data is None:
        return None
    if (not isinstance(data, dict) or data.get("schema") not in (SCHEMA, POINT_SET_SCHEMA) or data.get("kind") != "functional"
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
        if (not isinstance(row, dict) or not isinstance(row.get("item"), str)
            or not isinstance(row.get("points", [] if "point_set" in row else None), list)
            or any(row.get(key) is not None and not isinstance(row[key], str) for key in ("configuration", "error"))
            or any(not isinstance(point, dict) or type(point.get("hits")) is not int or point["hits"] < 0
                   or not isinstance(point.get("hierarchy"), str) or not isinstance(point.get("source"), str)
                   or type(point.get("line")) is not int for point in row.get("points", []))
            or not isinstance(row.get("notes", []), list) or any(not isinstance(note, str) for note in row.get("notes", []))):
            raise ValueError(f"{FILE}: invalid functional measurement")
    for row in data["observations"]:
        if (not isinstance(row, dict) or not isinstance(row.get("item"), str) or not isinstance(row.get("errors"), list)
            or any(not isinstance(error, str) for error in row["errors"])):
            raise ValueError(f"{FILE}: invalid functional observation")
        if not isinstance(row.get("cases", []), list) or any(not isinstance(case, dict) for case in row.get("cases", [])):
            raise ValueError(f"{FILE}: invalid functional observation")
    if data["schema"] == POINT_SET_SCHEMA and not valid_point_sets(
            data, lambda point: type(point.get("at_least", 1)) is int and "group" in point):
        raise ValueError(f"{FILE}: invalid point set or counts")
    if data["schema"] == SCHEMA and any("point_set" in row for row in data["measurements"]):
        raise ValueError(f"{FILE}: a point set needs schema 2")
    validate_bin_names(data)
    return data
