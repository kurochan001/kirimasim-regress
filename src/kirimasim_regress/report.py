# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Read saved regression evidence and generate an Excel report."""

from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import json
import os
import re
import shlex
import tomllib

from kirimasim_regress import failure_signatures, first_errors, place_names
from kirimasim_regress.wave_artifacts import report_command
from kirimasim_regress.plan.check import Problems
from kirimasim_regress.plan.measurement_rules import LIMIT_FIELDS
from kirimasim_regress.plan.model import check_model, consumers, digest, effective, references, seed_list, tests
from kirimasim_regress.plan.read import read_plan
from kirimasim_regress.report_workbook import (Copy, HEADINGS, ROW_LIMIT, SUMMARY, FAILURE, REFERENCES,
                                               TEST_FIELDS, write_workbook)
from kirimasim_regress.run import code_coverage, functional_coverage, log_coverage
from kirimasim_regress.run.exploration import Exploration, derive_seed
from kirimasim_regress.run.regression import ORDER, Options, incomplete_items, initial_jobs, is_selected, partition_record

REPORT_MAP = "kirimasim-regress.report-map/1"
STATUSES = ("pass", "fail", "error", "timeout", "not run", "skipped", "known failure", "not selected")
RANK = {value: rank for rank, value in enumerate(
    ("fail", "known failure", "error", "timeout", "not run", "skipped", "pass", "not selected")
)}
TABLE_FIELDS = {
    "items": ("item", "title", "priority", "result"),
    "tests": ("item", "test", *TEST_FIELDS),
    "failures": ("kind", "item", "test", "seed", "attempt", "result", "first_error",
                 "reason", "rerun_command", "log_path"),
    "references": ("reference", "item", "title", "result"),
}
SUMMARY_FIELDS = ("plan_digest", "commit", "ci_run", "start", "end", "partial", "interrupted")


def provenance(commit, ci_run):
    if commit is None and ci_run is None:
        return None
    if not isinstance(commit, str) or not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", commit):
        raise ValueError("--ci-commit must be a full Git SHA, with --ci-run")
    if not isinstance(ci_run, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", ci_run):
        raise ValueError("--ci-run must be a safe identifier of at most 128 characters, with --ci-commit")
    return {"commit": commit.lower(), "ci_run": ci_run}


def explicit_plan(path, mapping=None, *, content=None):
    problems = Problems()
    plan = read_plan(path, problems, mapping, content=content)
    check_model(plan, problems)
    if problems.errors:
        raise ValueError("\n".join(str(p) for p in problems.errors))
    return plan


def load_plan(directory, recorded, source, mapping, generic, template, *, content=None):
    snapshot = directory / "plan.json"
    original = Path(recorded["file"]).suffix.lower() == ".xlsx"
    copying = original and not generic and template is None
    if copying and (source is None or source.suffix.lower() != ".xlsx"):
        raise ValueError("use --plan with the original workbook, or give --generic")
    if content is None and source is None and not snapshot.is_file():
        raise ValueError("this run has no plan.json; give the matching plan with --plan")
    if mapping and source is None:
        raise ValueError("--map requires --plan")
    if copying and recorded.get("mapping_sha256") and mapping is None:
        raise ValueError("give the run's external workbook mapping with --map")
    plan = explicit_plan(source or snapshot, mapping, content=content)
    if copying and plan.file_sha256 != recorded["sha256"]:
        raise ValueError("the workbook's SHA-256 differs from the regression")
    if copying and recorded.get("mapping_sha256") not in (None, plan.mapping_sha256):
        raise ValueError("the input mapping's SHA-256 differs from the regression")
    if digest(plan.model) != recorded["digest"]:
        raise ValueError("the plan digest differs from the regression")
    return plan, copying


def read_results(path, finished):
    if not path.exists() and not finished:
        return
    with path.open(encoding="utf-8") as stream:
        yield from result_rows(path.name, stream)


def result_rows(name, stream, *, parse=json.loads):
    seen = set()
    for number, line in enumerate(stream, 1):
        try:
            row = parse(line)
            if row["schema"] != "kirimasim-regress.results/1":
                raise ValueError("unknown results schema")
            kind, item, test, seed, attempt = (row[key] for key in ("kind", "item", "test", "seed", "attempt"))
            if (kind not in ("test", "build") or not isinstance(item, str) or not isinstance(test, str)
                or (seed is not None and type(seed) is not int) or type(attempt) is not int or attempt < 1
                or row["class"] not in ("pass", *ORDER)
                or any(type(row[key]) is not bool for key in ("known", "wave"))
                or any(not isinstance(row[key], str) for key in ("first_error", "reason"))
                or any(row.get(key) is not None and not isinstance(row[key], str)
                       for key in ("known_issue", "waveform"))
                or not first_errors.valid(row)
                or not isinstance(row["command"], list) or any(not isinstance(word, str) for word in row["command"])
                or (row["directory"] is not None and not isinstance(row["directory"], str))
                or (row["known"] and row["class"] != "fail")):
                raise ValueError("invalid result fields")
            key = (kind, item, test, seed, attempt)
            if key in seen:
                raise ValueError("duplicate attempt")
            seen.add(key)
        except (ValueError, TypeError, KeyError) as error:
            raise ValueError(f"{name}:{number}: {error}") from None
        yield row


def result_label(row):
    if row["known"]:
        return "known failure"
    if row["class"] == "not run" and row["reason"].startswith("skipped:"):
        return "skipped"
    return row["class"]


def verdict(states):
    return min(states, key=RANK.__getitem__, default="not run")


def seed_text(seed):
    return "unseeded" if seed is None else str(seed)


def relative_file(value):
    if not isinstance(value, str) or not value:
        return None
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value:
        return None
    return str(path)


def failure_detail(row):
    path = relative_file(row["directory"]) if row.get("start", True) is not None else None
    return {
        "kind": row["kind"], "item": row["item"], "test": row["test"],
        "seed": seed_text(row["seed"]) if row["kind"] == "test" else None,
        "attempt": row["attempt"], "result": result_label(row),
        "first_error": row["first_error"] or row["reason"], "reason": row["reason"],
        "rerun_command": shlex.join(row["command"]) if row["command"] else None,
        "log_path": f"{path}/output.log" if path else None,
        "known_issue": row.get("known_issue"), "waveform": waveform_cell(row),
        "simulator_error": first_errors.addition(row["first_error"], row.get("simulator_error")),
    }


def waveform_cell(row):
    return row.get("wave_view") or relative_file(row.get("waveform"))


def valid_seed_mode(selection, master):
    return (("random_seeds" not in selection or type(selection["random_seeds"]) is bool)
            and (not selection.get("random_seeds") or type(master) is int))


def assigned_seeds(test, defaults, selection, master, observed, expected=None):
    """Check recorded seeds against the plan or a saved special schedule. A reader may see only a subset."""
    if expected is None:
        expected = seed_list(test, defaults)
        if isinstance(effective(test, defaults).get("seeds"), int) and (selection.get("random_seeds") or (
                "random_seeds" not in selection and master is not None and observed and not observed <= set(expected))):
            expected = [derive_seed(master, test["name"], index) for index in range(len(expected))]
    if not observed <= set(expected):
        raise ValueError(f"{test['name']}: saved results contain an unexpected seed")
    return expected


def seed_outcomes(rows, test, defaults, selection, master, finished, expected=None):
    primary = {}
    for row in sorted(rows, key=lambda r: r["attempt"]):
        if not row["wave"]:
            primary.setdefault(row["seed"], row)
    expected = assigned_seeds(test, defaults, selection, master, primary.keys(), expected)
    if finished and primary.keys() != set(expected):
        raise ValueError(f"{test['name']}: saved results are missing primary attempts")
    if any(row["wave"] and (row["seed"] not in primary or row["attempt"] <= primary[row["seed"]]["attempt"])
           for row in rows):
        raise ValueError(f"{test['name']}: a diagnostic attempt has no earlier primary attempt")
    return [(seed, result_label(primary[seed]) if seed in primary else "not run") for seed in dict.fromkeys(expected)]


def replay_selections(record, plan_digest, inventory):
    if (not isinstance(record, dict) or not isinstance(record.get("source"), str) or record.get("plan_digest") != plan_digest
        or not isinstance(record.get("results_sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", record["results_sha256"])
        or not isinstance(record.get("attempts"), list) or not record["attempts"]):
        raise ValueError("invalid saved replay metadata")
    selected = defaultdict(list)
    for entry in record["attempts"]:
        if (not isinstance(entry, dict) or any(not isinstance(entry.get(key), str) for key in ("item", "test"))
            or "seed" not in entry or (entry["seed"] is not None and (type(entry["seed"]) is not int or not 0 <= entry["seed"] < 2**32))
            or type(entry.get("settings_verified")) is not bool):
            raise ValueError("invalid saved replay pair")
        key = (entry["item"], entry["test"])
        if key not in inventory or entry["seed"] in selected[key]:
            raise ValueError("the saved replay has an unknown or duplicate test and seed pair")
        selected[key].append(entry["seed"])
    return selected


def exploration_selections(record, model, options, master):
    coverage = model.get("coverage", {})
    if (not isinstance(record, dict) or type(master) is not int or not isinstance(record.get("rounds"), list)
        or not record["rounds"] or not {"explore_rounds", "explore_seeds", "explore_time"} <= coverage.keys()):
        raise ValueError("invalid saved seed exploration")
    schedule = Exploration(coverage, master)
    expected = {}
    shared = consumers(model)
    for _, _, item, test in tests(model):
        spec = effective(test, model["defaults"])
        if isinstance(spec.get("seeds"), int) and is_selected(item, test, spec, options, shared):
            expected[test["name"]] = spec["seeds"]
    active = set(expected)
    seeds = defaultdict(list)
    if not active or record.get("limits") != schedule.limits or len(record["rounds"]) > schedule.limits["rounds"]:
        raise ValueError("saved seed exploration does not match the plan limits")
    for number, entry in enumerate(record["rounds"]):
        if not isinstance(entry, dict) or not isinstance(entry.get("seeds"), dict) or not entry["seeds"]:
            raise ValueError("invalid saved seed exploration round")
        names = set(entry["seeds"])
        if (number != 1 and names != active) or not names <= active:
            raise ValueError("the saved round does not match the selected exploring tests")
        active = names
        for name, used in entry["seeds"].items():
            if (not isinstance(used, list) or len(used) != expected[name] or any(type(seed) is not int for seed in used)
                or used != schedule.seeds(name, expected[name])):
                raise ValueError(f"{name}: saved seeds do not match the master seed and plan")
            seeds[name].extend(used)
    count = sum(map(len, seeds.values()))
    if count > schedule.limits["seeds"] or count != record.get("seeds_scheduled"):
        raise ValueError("saved seed count does not match the exploration budget")
    return seeds


def saved_schedules(model, metadata):
    """Resolve the saved filters and the exact assignments for replay or exploration."""
    selection = metadata["selection"]
    if (any(not isinstance(selection[key], list) or any(not isinstance(name, str) for name in selection[key])
            for key in ("items", "tests", "tags"))
        or (selection["priority"] is not None and type(selection["priority"]) is not int)
        or type(selection["not_selected"]) is not int
        or not valid_seed_mode(selection, metadata.get("master_seed"))):
        raise ValueError("invalid saved selection")
    options = Options(items=selection["items"], tests=selection["tests"], tags=selection["tags"],
                      priority=selection["priority"])
    inventory = {(item["id"], test["name"]) for _, _, item, test in tests(model)}
    replay = replay_selections(metadata["replay"], metadata["plan"]["digest"], inventory) if "replay" in metadata else None
    explored = {}
    if "exploration" in metadata:
        if replay is not None or not selection.get("random_seeds"):
            raise ValueError("saved exploration needs random seed selection")
        explored = exploration_selections(metadata["exploration"], model, options, metadata.get("master_seed"))
    return options, inventory, replay, explored


def summarize(model, metadata, records, coverage=None, functional=None, code=None):
    selection = metadata["selection"]
    options, inventory, replay, explored = saved_schedules(model, metadata)
    items = model["item"]
    assigned, incomplete = defaultdict(list), set()
    if "merge" in metadata and not metadata["finished"]:
        whole = initial_jobs(model, consumers(model), options, metadata.get("master_seed"), [])
        primary = {(r["item"], r["test"], r["seed"]) for r in records if r["kind"] == "test" and not r["wave"]}
        incomplete = incomplete_items(whole, (job for job in whole if job[:3] in primary), consumers(model))
    if "shard" in metadata:
        whole, mine = partition_record(model, metadata)
        incomplete = incomplete_items(whole, mine, consumers(model))
        for item, name, seed, *_ in mine:
            assigned[item, name].append(seed)
    builds = {build["name"] for build in model["build"]}
    by_test, failures = defaultdict(list), []
    for row in records:
        key = (row["item"], row["test"])
        if row["kind"] == "test":
            if key not in inventory:
                raise ValueError(f"{key}: result does not belong to the plan")
            by_test[key].append(row)
        elif row["test"] not in builds:
            raise ValueError(f"{row['test']}: build result does not belong to the plan")
        if row["wave"] or row["class"] != "pass":
            failures.append(failure_detail(row))

    unselected = 0
    totals = defaultdict(Counter)
    report = {"items": [], "tests": [], "failures": failures, "references": []}
    unmet = log_coverage.blocked_items(coverage) | log_coverage.blocked_items(functional) | code_coverage.blocked_items(code)

    def count(scope, priority, states):
        totals[("All", scope)].update(states)
        totals[(priority if priority is not None else "Unspecified", scope)].update(states)

    shared = consumers(model)
    results = {}
    for item in items:
        for test in item.get("test", []):
            inputs = effective(test, model["defaults"])
            key = item["id"], test["name"]
            rows = by_test[key]
            selected = is_selected(item, test, inputs, options, shared)
            if replay is not None:
                if key in replay and not selected:
                    raise ValueError(f"{test['name']}: saved replay pair is outside the selection")
                selected = key in replay
            if not selected and rows:
                raise ValueError(f"{test['name']}: results found for an unselected test")
            expected = replay[key] if replay is not None and selected else explored.get(test["name"])
            if "shard" in metadata:
                expected = assigned[key]
            outcomes = seed_outcomes(rows, test, model["defaults"], selection,
                                     metadata.get("master_seed"), metadata["finished"], expected) if selected else []
            unselected += not selected
            seed_states = [state for _, state in outcomes]
            status = verdict(seed_states) if selected else "not selected"
            results[key] = status
            count("Runs", item.get("priority"), [state for _, state in outcomes])
            count("Tests", item.get("priority"), [status])

            ordered = sorted(rows, key=lambda r: (r["wave"], r["seed"] is not None, r["seed"] or 0, r["attempt"]))
            failed = next((r for r in ordered if not r["wave"] and r["class"] != "pass"), None)
            detail = failure_detail(failed) if failed else {}
            waveform = next((value for row in ordered if (value := waveform_cell(row))), None)
            report["tests"].append({
                "item": item["id"], "test": test["name"], "result": status,
                "passed_seeds": ", ".join(seed_text(seed) for seed, state in outcomes if state == "pass"),
                "failed_seeds": ", ".join(seed_text(seed) for seed, state in outcomes
                                          if state in ("fail", "known failure", "error", "timeout")),
                "first_error": detail.get("first_error"), "rerun_command": detail.get("rerun_command"),
                "waveform": waveform,
            })

    borrowed = defaultdict(list)
    links = []
    for borrower, (owner, name) in references(model):
        state = results[owner, name]
        borrowed[borrower].append(state)
        links.append((borrower, owner, name, state))
    for item in items:
        states = [results[item["id"], test["name"]] for test in item.get("test", [])]
        states.extend(borrowed[item["id"]])
        if item["id"] in incomplete:
            states.append("not run")
        result = verdict(states)
        if result == "pass" and item["id"] in unmet and "shard" not in metadata:
            result = "fail"
        entry = {"item": item["id"], "title": item.get("title"), "priority": item.get("priority"), "result": result}
        count("Items", item.get("priority"), [entry["result"]])
        report["items"].append(entry)
        for ref in item.get("refs") or (None,):
            report["references"].append({"reference": ref, **entry})

    if selection["not_selected"] != unselected:
        raise ValueError("the saved selection does not match the plan")
    source = metadata.get("provenance") or {}
    summary = {"plan_digest": metadata["plan"]["digest"], "commit": source.get("commit"),
               "ci_run": source.get("ci_run"), "start": metadata["start"], "end": metadata["end"],
               "partial": bool(unselected) or replay is not None or "shard" in metadata or bool(incomplete),
               "interrupted": metadata["interrupted"]}
    if merged := metadata.get("merge"):
        summary["total_shards"] = merged["count"]
        summary["missing_shards"] = ", ".join(map(str, merged["missing"])) or "none"
        summary["unfinished_shards"] = ", ".join(map(str, merged["unfinished"])) or "none"
    if shard := metadata.get("shard"):
        summary["shard"] = f"{shard['index']}/{shard['count']}"
        summary["assigned_jobs"] = len(shard["jobs"])
        summary["selected_jobs"] = shard["total"]
    summary_rows = [("Field", "Value"), *((key, "unknown" if value is None else value)
                                         for key, value in summary.items())]
    summary_rows.extend((("finished", metadata["finished"]), ("cleanup_error", metadata.get("cleanup_error", False)),
                         ("tool", metadata.get("tool")), ("python", metadata.get("python")),
                         ("system", metadata.get("system"))))
    if replay is not None:
        earlier = metadata["replay"]
        summary_rows.extend((("replay_source", earlier["source"]), ("replay_results_sha256", earlier["results_sha256"]),
                             ("replay_attempts", len(earlier["attempts"]))))
    summary_rows.extend((f"simulator.{name}", version) for name, version in sorted(metadata.get("simulators", {}).items()))
    priorities = sorted({priority for priority, _ in totals if isinstance(priority, int)})
    groups = ["All", *priorities]
    if ("Unspecified", "Items") in totals:
        groups.append("Unspecified")
    summary_rows += [(), ("Priority", "Scope", *STATUSES)]
    for priority in groups:
        for scope in ("Runs", "Tests", "Items"):
            summary_rows.append((priority, scope, *(totals[priority, scope][status] for status in STATUSES)))

    report["failures"].sort(key=lambda row: (row["kind"], row["item"], row["test"], row["seed"] or "", row["attempt"]))
    sections = {SUMMARY: summary_rows,
                FAILURE: display_rows(report["failures"], (*TABLE_FIELDS["failures"], "known_issue", "waveform", "simulator_error"))}
    if any(row["reference"] is not None for row in report["references"]):
        report["references"].sort(key=lambda row: (row["reference"] is None, row["reference"] or "", row["item"]))
        sections[REFERENCES] = display_rows(report["references"], TABLE_FIELDS["references"])
    if links:
        sections["Shared tests"] = [("Item", "Defined by", "Test", "Result"), *links]
    return report, summary, sections


def display_rows(rows, fields):
    return [tuple(HEADINGS.get(f, f.replace("_", " ").capitalize()) for f in fields),
            *(tuple(row[f] for f in fields) for row in rows)]


def mapped_cells(copy, path, data, summary):
    try:
        with path.open("rb") as stream:
            mapping = tomllib.load(stream)
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"{path.name}: {error}") from None
    if mapping.get("schema") != REPORT_MAP or mapping.keys() - {"schema", "tables", "summary"}:
        raise ValueError("unknown report map schema or section")
    tables, singles = mapping.get("tables", {}), mapping.get("summary", {})
    if (not isinstance(tables, dict) or not isinstance(singles, dict)
        or tables.keys() - TABLE_FIELDS.keys() or singles.keys() - set(SUMMARY_FIELDS)):
        raise ValueError("unknown report table or summary field")
    for name, table in tables.items():
        if not isinstance(table, dict) or table.keys() != {"sheet", "start", "max_rows", "columns"}:
            raise ValueError(f"tables.{name}: give sheet, start, max_rows and columns")
        sheet = copy.sheet(table["sheet"])
        row, column = sheet.coordinate(table["start"])
        capacity, columns = table["max_rows"], table["columns"]
        if type(capacity) is not int or not 1 <= capacity <= ROW_LIMIT - row + 1:
            raise ValueError(f"{sheet.name}!{table['start']}: invalid max_rows")
        if len(data[name]) > capacity:
            raise ValueError(f"{sheet.name}!{table['start']}: {len(data[name])} rows exceed capacity {capacity}")
        if not isinstance(columns, dict) or not columns or columns.keys() - set(TABLE_FIELDS[name]):
            raise ValueError(f"{sheet.name}!{table['start']}: unknown or empty table columns")
        for key, letter in columns.items():
            number = sheet.column(letter)
            if number < column:
                raise ValueError(f"{sheet.name}!{letter}{row}: column is before the first data cell")
            sheet.reserve(number, row, row + capacity - 1)
            for offset, entry in enumerate(data[name]):
                sheet.write(row + offset, number, entry.get(key))
    for key, target in singles.items():
        if not isinstance(target, dict) or target.keys() != {"sheet", "cell"}:
            raise ValueError(f"summary.{key}: give sheet and cell")
        sheet = copy.sheet(target["sheet"])
        row, column = sheet.coordinate(target["cell"])
        sheet.reserve(column, row, row)
        sheet.write(row, column, summary[key])


def log_goal_rows(coverage):
    counts = log_coverage.goal_counts(coverage)
    rows = [("Required goals", "Reached", "Not reached", "Not measured", "Partial", "Interrupted"),
            (sum(counts.values()), counts["reached"], counts["not reached"], counts["not measured"],
             coverage["partial"], coverage["interrupted"]), (),
            ("Item", "Configuration", "Scope", "Test", "Seed", "Goal", "Required hits",
             "Observed hits", "Counted hits", "Status", "Simulator", "Version", "Evidence records")]
    for goal in coverage["goals"]:
        seed = seed_text(goal["seed"]) if goal["over"] == "run" else None
        rows.append((goal["item"], goal["configuration"] or goal["origin"], goal["over"], goal["test"], seed,
                     goal["goal"], goal["required"], goal["observed"], goal["counted"], goal["status"],
                     goal["simulator"], goal["version"], ", ".join(map(str, goal["evidence"]))))
    problems = [(number, row["item"], row["test"], row["attempt"], error)
                for number, row, error in log_coverage.errors(coverage)]
    if problems:
        rows += [(), ("Evidence record", "Item", "Test", "Attempt", "Collection error"), *problems]
    return rows


def functional_goal_rows(coverage):
    counts = log_coverage.goal_counts(coverage)
    rows = [("Required goals", "Reached", "Not reached", "Not measured", "Partial", "Interrupted"),
            (sum(counts.values()), counts["reached"], counts["not reached"], counts["not measured"],
             coverage["partial"], coverage["interrupted"]), (),
            ("Item", "Configuration", "Scope", "Test", "Seed", "Kind", "Goal", "Required",
             "Counted", "Total bins", "Status", "Simulator", "Version", "Measurement")]
    for goal in coverage["goals"]:
        seed = seed_text(goal.get("seed")) if goal["over"] == "run" else None
        rows.append((goal["item"], goal.get("configuration"), goal["over"], goal.get("test"), seed, goal["selector"],
                     goal["goal"], goal["required"], goal.get("counted"), goal.get("total"), goal["status"],
                     goal["simulator"], goal.get("version"), goal["measurement"]))
    misses, errors = [], []
    for number, measurement in enumerate(coverage["measurements"], 1):
        if measurement.get("error"):
            errors.append(("Measurement", number, measurement["item"], measurement["error"]))
        errors.extend(("Note", number, measurement["item"], note) for note in measurement.get("notes", []))
    for number, measurement, point in functional_coverage.missed_points(coverage):
        misses.append((number, measurement["item"], measurement.get("configuration"), point["hierarchy"],
                       point.get("source"), point.get("line"), point["hits"], point.get("at_least", 1),
                       point.get("bin_name")))
    if misses:
        headings = ("Measurement", "Item", "Configuration", "Unreached point", "Source", "Line", "Hits", "Required hits")
        if any(row[-1] for row in misses):
            headings += ("Bin name",)
        rows += [(), headings, *(row[:len(headings)] for row in misses)]
    errors.extend(("Observation", number, row["item"], error) for number, row, error in log_coverage.errors(coverage))
    if errors:
        rows += [(), ("Record type", "Evidence record", "Item", "Collection error"), *errors]
    return rows


def code_goal_rows(coverage):
    counts = log_coverage.goal_counts(coverage)
    rows = [("Required goals", "Reached", "Not reached", "Not measured", "Partial", "Interrupted"),
            (sum(counts.values()), counts["reached"], counts["not reached"], counts["not measured"],
             coverage["partial"], coverage["interrupted"]), (),
            ("Build", "Scope", "Kind", "Required %", "Raw reached", "Raw total", "Applicable reached",
             "Applicable total", "Status", "Version", "Measurement")]
    by_sources = any("sources" in goal for goal in coverage["goals"])
    remarks = any(goal.get("simulator") == "kirimasim" for goal in coverage["goals"])
    rows[-1] += ("Sources",) * by_sources + tuple(code_coverage.goal_remarks({})) * remarks
    for goal in coverage["goals"]:
        rows.append((*(goal.get(key) for key in ("build", "scope", "kind", "required", "raw_counted", "raw_total",
                                                 "counted", "total", "status", "version", "measurement")),
                     *("; ".join(goal.get("sources", [])) or None,) * by_sources,
                     *tuple(code_coverage.goal_remarks(goal).values()) * remarks))
    if coverage["unselected_builds"]:
        rows += [(), ("Unselected builds", ", ".join(coverage["unselected_builds"]))]
    rows += [(), ("Measurement", "Build", "Kind", "Hierarchy", "Source", "Line", "Label", "Point", "Hits",
                  "State", "Reason", "Evidence", "Approved by")]
    errors = []
    for number, measurement in enumerate(coverage["measurements"], 1):
        excluded = {entry["point"]: entry for entry in measurement["exclusions"]}
        if measurement.get("error"):
            errors.append(("Measurement", number, measurement["build"], measurement["error"]))
        for point in code_coverage.listed_points(coverage, number):
            entry = excluded.get(point["id"], {})
            state = "excluded" if entry else ("reached" if point["hits"] else "not reached")
            identity = tuple(point[key] for key in ("kind", "hierarchy", "source", "line", "label", "id", "hits"))
            rows.append((number, measurement["build"], *identity, state,
                         entry.get("reason"), entry.get("evidence"), entry.get("approved_by")))
    reviews = [(number, *(review[key] for key in ("build", "kind", "point", "decision", "detail", "reason", "evidence", "approved_by")))
               for number, row in enumerate(coverage["measurements"], 1) for review in row.get("reviews", [])]
    if reviews:
        rows += [(), ("Measurement", "Build", "Kind", "Point", "UNR review", "Detail", "Reason", "Evidence", "Approved by"), *reviews]
    errors.extend(("Observation", number, row["test"], error) for number, row, error in log_coverage.errors(coverage))
    if errors:
        rows += [(), ("Record type", "Evidence record", "Build or test", "Collection error"), *errors]
    return rows


def measurement_rows(records):
    rows = [("Item", "Test", "Seed", "Attempt", "Result", "Measurement", "Value", "Unit",
             "Expected unit", "Minimum", "Maximum", "Target", "Tolerance", "Status", "Detail", "Evidence")]
    for attempt in records:
        if "measurements" not in attempt:
            continue
        evidence = attempt["measurements"]
        try:
            prefix = (attempt["item"], attempt["test"], seed_text(attempt["seed"]),
                      attempt["attempt"], result_label(attempt))
            directory = relative_file(attempt["directory"])
            manifest = relative_file(evidence["manifest"])
            path = f"{directory}/out/{manifest}" if directory and manifest else None
            observations = evidence["observations"]
            if not isinstance(observations, list) or not isinstance(evidence["error"], str) or not manifest:
                raise ValueError("invalid evidence fields")
            if not observations:
                detail = evidence["error"]
                rows.append((*prefix, *(None,) * 8, "error" if detail else "no values", detail, path))
            for entry in observations:
                rule = entry["rule"] or {}
                options = (rule.get("unit"), *(rule.get(field) for field in LIMIT_FIELDS))
                rows.append((*prefix, entry["name"], entry["value"], entry["unit"], *options,
                             entry["status"], entry["detail"], path))
        except (TypeError, KeyError, AttributeError, ValueError) as error:
            raise ValueError(f"{attempt['test']}: invalid saved measurements: {error}") from None
    return rows if len(rows) > 1 else None


def formal_rows(records):
    """One row for each formal check of each attempt, from the saved result rows (M8)."""
    rows = [("Item", "Test", "Seed", "Attempt", "Result", "Check", "Kind", "Mode", "Status", "Depth", "Engine",
             "Seconds", "Trace", "Replay", "Expected", "Min depth", "Verdict", "Detail", "Tools", "Evidence")]
    for attempt in records:
        if "formal" not in attempt:
            continue
        evidence = attempt["formal"]
        try:
            prefix = (attempt["item"], attempt["test"], seed_text(attempt["seed"]),
                      attempt["attempt"], result_label(attempt))
            directory = relative_file(attempt["directory"])
            manifest = relative_file(evidence["manifest"])
            path = f"{directory}/out/{manifest}" if directory and manifest else None
            observations, tools = evidence["observations"], evidence["tools"]
            if (not isinstance(observations, list) or not isinstance(tools, list)
                    or not isinstance(evidence["error"], str) or not manifest):
                raise ValueError("invalid evidence fields")
            versions = "; ".join(f"{tool['name']} {tool['version']}".strip() for tool in tools) or None
            if not observations:
                detail = evidence["error"]
                rows.append((*prefix, *(None,) * 11, "error" if detail else "no checks", detail, versions, path))
            for entry in observations:
                rule = entry["rule"] or {}
                trace = relative_file(entry["trace"])
                replay = shlex.join(entry["replay"]) if entry["replay"] else None
                expected = ", ".join(rule["expect"]) if rule else None
                rows.append((*prefix, entry["name"], entry["kind"], entry["mode"], entry["status"], entry["depth"],
                             entry["engine"], entry["seconds"], f"{directory}/out/{trace}" if directory and trace else None,
                             replay, expected, rule.get("min_depth"), entry["verdict"], entry["detail"], versions, path))
        except (TypeError, KeyError, AttributeError, ValueError) as error:
            raise ValueError(f"{attempt['test']}: invalid saved formal checks: {error}") from None
    return rows if len(rows) > 1 else None


def create_report(directory, out=None, source=None, mapping=None, generic=False, template=None, report_map=None):
    """Generate a new workbook and return its path."""
    if bool(template) != bool(report_map) or (generic and template):
        raise ValueError("choose --generic or both --template and --report-map")
    directory = Path(directory)
    out = Path(out) if out is not None else directory / "report.xlsx"
    if out.suffix.lower() != ".xlsx" or out.exists() or out.is_symlink():
        raise ValueError(f"{out}: give a new .xlsx file for the report")
    metadata = json.loads((directory / "regression.json").read_text(encoding="utf-8"))
    if (metadata["schema"] != "kirimasim-regress.regression/1"
        or any(type(metadata[key]) is not bool for key in ("finished", "interrupted"))
        or not isinstance(metadata["start"], str)
        or (metadata["end"] is not None and not isinstance(metadata["end"], str))
        or not isinstance(metadata.get("simulators", {}), dict)):
        raise ValueError("unknown regression schema or invalid status")
    if "provenance" in metadata:
        provenance(metadata["provenance"]["commit"], metadata["provenance"]["ci_run"])
    plan, copying = load_plan(directory, metadata["plan"], source, mapping, generic, template)
    coverage = log_coverage.read_saved(directory, metadata["plan"]["digest"],
                                       required=metadata.get("log_coverage") is True and metadata["finished"])
    functional = functional_coverage.read_saved(directory, metadata["plan"]["digest"],
                                                  required=metadata.get("functional_coverage") is True and metadata["finished"])
    code = code_coverage.read_saved(directory, metadata["plan"]["digest"],
                                     required=metadata.get("code_coverage") is True and metadata["finished"])
    records = list(read_results(directory / "results.jsonl", metadata["finished"]))
    for row in records:
        if command := report_command(directory, row):
            row["wave_view"] = command
    data, summary, sheets = summarize(plan.model, metadata, records, coverage, functional, code)
    found = failure_signatures.group_failures(plan.model, records, failure_signatures.location(directory, metadata))
    if coverage is not None:
        sheets["Log coverage goals"] = log_goal_rows(coverage)
    if functional is not None:
        sheets["Functional coverage"] = functional_goal_rows(functional)
    if code is not None:
        sheets["RTL coverage"] = code_goal_rows(code)
    if measured := measurement_rows(records):
        sheets["Measurements"] = measured
    if checked := formal_rows(records):
        sheets["Formal"] = checked
    names = place_names.of_regression(metadata, directory)
    if names is not None:
        for rows in data.values():
            for row in rows:
                row.update({key: names.put(value) for key, value in row.items()})

    def with_groups(sheets, entries=()):
        """The new sheets with the failure groups, and the meaning of the names that stand for paths."""
        sheets = failure_signatures.add_sheet(sheets, found, entries)
        if names is not None:
            sheets = names.sheets(sheets)
            end = sheets[SUMMARY].index(())
            sheets[SUMMARY][end:end] = names.explained()
        return sheets

    with TemporaryDirectory(prefix=f".{out.name}.", dir=out.parent) as temporary:
        workbook = Path(temporary) / "report.xlsx"
        if copying or template is not None:
            if copying:
                with Copy(source, plan.file_sha256) as copy:
                    name, header = plan.worksheet
                    sheet = copy.sheet(name)
                    last = sheet.last_column
                    for offset, field in enumerate(TEST_FIELDS, 1):
                        sheet.write(header, last + offset, HEADINGS[field])
                    for (i, j, _, _), values in zip(tests(plan.model), data["tests"]):
                        row, _ = sheet.coordinate(plan.place("item", i, "test", j).where.rsplit("!", 1)[1])
                        for offset, field in enumerate(TEST_FIELDS, 1):
                            sheet.write(row, last + offset, values[field])
                    copy.save(workbook, with_groups(sheets, copy.entries))
            else:
                with Copy(template) as copy:
                    mapped_cells(copy, report_map, data, summary)
                    copy.save(workbook, with_groups(sheets, copy.entries))
        else:
            rows = display_rows(data["tests"], ("item", "test", *TEST_FIELDS))
            write_workbook(workbook, with_groups({SUMMARY: sheets.pop(SUMMARY), "Tests": rows, **sheets}))
        try:
            os.link(workbook, out)
        except FileExistsError:
            raise ValueError(f"{out}: the report already exists") from None
    return out
