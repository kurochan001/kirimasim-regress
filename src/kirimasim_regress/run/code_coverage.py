# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Collect, exclude and judge native code points by their declared coverage build."""

from collections import defaultdict

from kirimasim_regress.plan.model import digest
from kirimasim_regress.plan.rtl_goals import KINDS
from kirimasim_regress.run import kirimasim_coverage, unr_review
from kirimasim_regress.run.functional_coverage import kirimasim_builds, measure, observe, point_rows, saved_points, valid_point_sets
from kirimasim_regress.run.log_coverage import STATES, saved_document
from kirimasim_regress.run.rtl_counters import matching_exclusions, merge_code, score
from kirimasim_regress.run.verilator_coverage import VerilatorMerge

SCHEMA = "kirimasim-regress.code-coverage/1"
POINT_SET_SCHEMA = "kirimasim-regress.code-coverage/2"  # some points stand once in point_sets, with counts apart
LISTED = 20  # the places with unreached points that the summary names for a goal of kirimasim
FILE = "coverage/code.json"


def declared_builds(run):
    if "code_coverage" in run.spec:
        return run.spec["code_coverage"]["builds"]
    if "build" in run.spec:
        return [run.build["name"] if run.build else run.spec["build"]]
    return []


def build_measurement(build, evidence, sources, merger, requested_exclusions):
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
            exclusions = matching_exclusions({point.id: point.kind for point in points}, requested_exclusions)
        except ValueError as failure:
            error = str(failure)
    row = {"build": build, "version": version, "fingerprint": fingerprint, "points": point_rows(points),
           "exclusions": list(exclusions.values()), "evidence": [index for index, _ in evidence], "error": error,
           "items": sorted({row["item"] for _, row in primary})}
    return row, points, exclusions


def kirimasim_measurement(build, evidence, sources, sets, requested_exclusions):
    primary = [(index, row) for index, row in evidence if not row["diagnostic"]]
    tools = {row["simulator"] for index, row in primary if sources[index]}
    versions = sorted({row["version"] for index, row in primary if sources[index]})
    number, counts, fingerprint, exclusions = None, [], None, {}
    if len(tools) > 1:
        error = "different simulators for this build"
    elif len(versions) > 1:
        error = f"different versions for this build: {', '.join(versions)}"
    else:
        number, counts, fingerprint, error = kirimasim_coverage.measure(primary, sources, "code")
    if number is not None:
        available = {point["id"]: point["kind"] for point in sets.rows[number] if point["counted"]}
        try:
            exclusions = matching_exclusions(available, requested_exclusions)
        except ValueError as failure:
            error = str(failure)
    version = next(iter(versions), None) or next((row["version"] for _, row in primary if row["version"]), None)
    row = {"build": build, "simulator": "kirimasim", "version": version, "fingerprint": fingerprint, "point_set": number,
           "counts": counts, "exclusions": list(exclusions.values()), "evidence": [index for index, _ in evidence],
           "error": error, "items": sorted({row["item"] for _, row in primary})}
    return row, exclusions


def kirimasim_result(measurement, sets, goal, excluded):
    number = measurement["point_set"]
    if number is None or measurement["error"]:
        return {"status": "not measured", "raw_total": 0, "raw_counted": 0, "total": 0, "counted": 0, "excluded": [],
                "apart": {}, "unmeasured": {}, "note": None}
    return kirimasim_coverage.score(sets.rows[number], measurement["counts"], sets.measured[number], goal, excluded)


def collect(model, attempts, directory, partial, interrupted, command, files=None, *, review_root=None):
    plan = model.get("coverage", {})
    requirements, exclusions = defaultdict(list), defaultdict(list)
    for goal in plan.get("code", []):
        requirements[goal["build"]].append(goal)
    requests = defaultdict(list)
    for exclusion in plan.get("exclude", []):
        group = requests if unr_review.requested(exclusion) else exclusions
        group[exclusion["build"]].append(exclusion)
    data = {"schema": SCHEMA, "kind": "code", "plan_digest": digest(model), "partial": partial,
            "interrupted": interrupted, "unselected_builds": [], "goals": [], "measurements": [], "observations": []}
    by_build, sources = defaultdict(list), {}
    merger, files = VerilatorMerge(command), files or kirimasim_coverage.Files(functional=False)
    sets, builds = files.sets["code"], kirimasim_builds(model)
    for run in sorted(attempts, key=lambda row: (row.order, row.seed is not None, row.seed or 0, row.attempt)):
        if run.kind == "test" and any(build in requirements for build in declared_builds(run)):
            for row, cases in observe(run, directory, code=True, files=files, builds=builds):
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
        native = any(row["simulator"] == "kirimasim" for _, row in by_build[build])
        if native:
            measurement, excluded = kirimasim_measurement(build, by_build[build], sources, sets, exclusions[build])
        else:
            measurement, points, excluded = build_measurement(build, by_build[build], sources, merger, exclusions[build])
        data["measurements"].append(measurement)
        for goal in goals:
            for kind in KINDS:
                if kind not in goal:
                    continue
                named = {"build": build, "scope": goal["scope"], "kind": kind, "required": goal[kind]}
                if "sources" in goal:
                    named["sources"] = goal["sources"]
                if native:
                    named["simulator"] = "kirimasim"
                    result = kirimasim_result(measurement, sets, named, excluded)
                else:
                    result = score(points, goal["scope"], kind, goal[kind], excluded, goal.get("sources", ()))
                    if measurement["error"]:
                        result.update(status="not measured", total=0, counted=0, missed=[], excluded=[])
                data["goals"].append({**named, "version": measurement["version"], "measurement": len(data["measurements"]),
                                      "items": measurement["items"], **result})
    measured = {row["build"]: sets.measured[row["point_set"]] for row in data["measurements"]
                if row.get("point_set") is not None and row["build"] in requests}
    if any(row["simulator"] == "kirimasim" for row in data["observations"]):
        data["schema"] = POINT_SET_SCHEMA
        kirimasim_coverage.number_sets(data, sets.rows)
    if requests:
        unr_review.review(data, requests, review_root)
        for goal in data["goals"]:
            row = data["measurements"][goal["measurement"] - 1]
            if any(review["decision"] == "applied" for review in row.get("reviews", [])):
                excluded = {entry["point"] for entry in row["exclusions"]}
                goal.update(kirimasim_coverage.score(data["point_sets"][row["point_set"]], row["counts"],
                                                     measured[row["build"]], goal, excluded))
    return data


def goal_name(goal):
    scope = f"{goal['scope']} ({', '.join(goal['sources'])})" if "sources" in goal else goal["scope"]
    return f"{goal['build']} / {scope} / {goal['kind']}"


def goal_remarks(goal):
    """What stands beside the numbers of a goal of kirimasim, by the heading of its column."""
    return {"Shown apart": "; ".join(f"{name} {hit}/{total}" for name, (hit, total) in goal.get("apart", {}).items()) or None,
            "Not measured by kirimasim": "; ".join(f"{reason} {rows}" for reason, rows in goal.get("unmeasured", {}).items()) or None,
            "Note": goal.get("note")}


def listed_points(data, number):
    """The points of a measurement that a report lists. kirimasim writes many thousands, so of those only the ones that a
    goal misses or that are excluded."""
    measurement = data["measurements"][number - 1]
    points = saved_points(data, measurement)
    if "point_set" not in measurement:
        return points
    excluded = {entry["point"] for entry in measurement["exclusions"]}
    chosen = {index for goal in data["goals"] if goal["measurement"] == number and goal["raw_total"]
              for index in kirimasim_coverage.goal_points(points, goal)}
    return [point for index, point in enumerate(points)
            if index in chosen and point["counted"] and (not point["hits"] or point["id"] in excluded)]


def summary_lines(data):
    """The section of the summary on the goals. It names a part of the missed points of kirimasim, as a report has them all."""
    for row in data["measurements"]:
        for review in row.get("reviews", []):
            yield f"- UNR {row['build']} / {review['kind']} / `{review['point']}` — {review['decision']} ({review['detail']})"
    listed = {}
    for goal in data["goals"]:
        yield (f"- {goal_name(goal)} — {goal['status']}, {goal['counted']}/{goal['total']} applicable, "
               f"{goal['raw_counted']}/{goal['raw_total']} raw")
        for identifier in goal.get("missed", []):
            yield f"  - Unreached point `{identifier}`"
        for name, text in goal_remarks(goal).items():
            if text:
                yield f"  - {name}: {text}"
        if goal["status"] != "not reached" or "missed" in goal:
            continue
        number = goal["measurement"]
        if number not in listed:
            excluded = {entry["point"] for entry in data["measurements"][number - 1]["exclusions"]}
            listed[number] = [point for point in listed_points(data, number) if point["id"] not in excluded]
        missed = [listed[number][index] for index in kirimasim_coverage.goal_points(listed[number], goal)]
        places = defaultdict(list)  # a declaration has a point for each edge of each bit
        for point in missed:
            places[point["hierarchy"], f"{point['source']}:{point['line']}:{point['column']}"].append(point["label"])
        for (hierarchy, place), labels in list(places.items())[:LISTED]:
            more = f" and {len(labels) - 3} more" if len(labels) > 3 else ""
            yield f"  - Unreached at {place} in {hierarchy}: {', '.join(labels[:3])}{more}"
        if len(places) > LISTED:
            yield f"  - {len(places) - LISTED} more places in the sheet RTL coverage of the report"


def blocked_items(data):
    return {item for goal in (data or {}).get("goals", []) if goal["status"] != "reached" for item in goal["items"]}


def has_blocking_goal(data):
    return any(goal["status"] != "reached" for goal in (data or {}).get("goals", []))


def read_saved(directory, plan_digest, required=False, *, read=None):
    data = saved_document(directory, FILE, required, read)
    if data is None:
        return None
    if (not isinstance(data, dict) or data.get("schema") not in (SCHEMA, POINT_SET_SCHEMA) or data.get("kind") != "code"
        or data.get("plan_digest") != plan_digest or any(type(data.get(key)) is not bool for key in ("partial", "interrupted"))
        or any(not isinstance(data.get(key), list) for key in ("goals", "measurements", "observations", "unselected_builds"))):
        raise ValueError(f"{FILE}: invalid schema, evidence or plan digest")
    for row in data["goals"]:
        if (not isinstance(row, dict) or not isinstance(row.get("status"), str) or row["status"] not in STATES
            or any(not isinstance(row.get(key), str) for key in ("build", "scope", "kind"))
            or type(row.get("measurement")) is not int or not 1 <= row["measurement"] <= len(data["measurements"])
            or not isinstance(row.get("items"), list) or any(not isinstance(item, str) for item in row["items"])
            or any(type(row.get(key)) is not int or row[key] < 0 for key in ("raw_counted", "raw_total", "counted", "total"))
            or any(not isinstance(text, str) for text in row.get("sources", []))):
            raise ValueError(f"{FILE}: invalid code coverage goal")
    for row in data["measurements"]:
        if (not isinstance(row, dict) or not isinstance(row.get("build"), str)
            or any(not isinstance(row.get(key), list) or any(not isinstance(entry, dict) for entry in row[key])
                   for key in (["exclusions"] if "point_set" in row else ["points", "exclusions"]))):
            raise ValueError(f"{FILE}: invalid code coverage measurement")
        reviews = row.get("reviews", [])
        if not isinstance(reviews, list) or any(not unr_review.valid(review, row) for review in reviews):
            raise ValueError(f"{FILE}: invalid UNR review")
        for point in row.get("points", []):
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
        if not isinstance(row.get("cases", []), list) or any(not isinstance(case, dict) for case in row.get("cases", [])):
            raise ValueError(f"{FILE}: invalid code coverage observation")
    if data["schema"] == POINT_SET_SCHEMA and not valid_point_sets(
            data, lambda point: isinstance(point.get("id"), str) and type(point.get("counted")) is bool):
        raise ValueError(f"{FILE}: invalid point set or counts")
    if data["schema"] == SCHEMA and any("point_set" in row for row in data["measurements"]):
        raise ValueError(f"{FILE}: a point set needs schema 2")
    return data
