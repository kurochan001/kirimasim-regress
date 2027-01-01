# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Collect named goals from saved logs and preserve the evidence for each scope."""

from collections import Counter, defaultdict
import json
import re

from kirimasim_regress.plan.log_goals import DEFAULT_PATTERN, goal_specs, relative_path
from kirimasim_regress.plan.model import consumers, digest

SCHEMA = "kirimasim-regress.coverage/1"
MANIFEST_SCHEMA = "kirimasim-regress.coverage-cases/1"
FILE = "coverage/coverage.json"
VERDICTS = {"pass", "fail", "error", "timeout", "not run"}
STATES = {"reached", "not reached", "not measured"}


def validate_goals(plan, problems):
    for index, item in enumerate(plan.model["item"]):
        if "goals" in item.get("coverage", {}):
            try:
                goal_specs(item["coverage"]["goals"])
            except ValueError as error:
                problems.error(plan.place("item", index), f"coverage.goals: {error}")


def count_hits(log, pattern):
    """Count matches to full log lines. Retain case and count repeated occurrences."""
    counts = Counter()
    with log.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            match = pattern.fullmatch(line.rstrip("\r\n"))
            if match:
                goal = match[1]
                if not goal or not re.fullmatch(r"\S+", goal):
                    raise ValueError("the log goal pattern matched a line without a valid goal token")
                counts[goal] += 1
    return dict(sorted(counts.items()))


def file_inside(root, relative):
    try:
        path = (root / relative_path(relative)).resolve()
    except (RuntimeError, OSError):
        raise ValueError(f"{relative}: file path cannot be resolved") from None
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"{relative}: missing file or path outside its output directory")
    return path


def read_cases(manifest):
    return parse_cases(json.loads(manifest.read_text(encoding="utf-8")))


def parse_cases(data):
    if (not isinstance(data, dict) or data.get("schema") != MANIFEST_SCHEMA
        or not isinstance(data.get("cases"), list)):
        raise ValueError(f"expected a {MANIFEST_SCHEMA} manifest with a cases array")
    cases, seen_cases, seen_logs = [], set(), set()
    for number, entry in enumerate(data["cases"], 1):
        if (not isinstance(entry, dict)
            or any(not isinstance(entry.get(key), str) or not entry[key].strip()
                   for key in ("configuration", "case", "kind", "result", "log"))
            or entry["kind"] not in ("functional", "diagnostic") or entry["result"] not in VERDICTS):
            raise ValueError(f"case {number}: invalid configuration, case, kind, result or log")
        fields = tuple(entry[key] for key in ("configuration", "case", "kind", "result", "log"))
        configuration, case, _, _, log = fields
        key, log_key = (configuration, case), (configuration, relative_path(log))
        if key in seen_cases or log_key in seen_logs:
            raise ValueError(f"{configuration}/{case}: duplicate case or log")
        seen_cases.add(key)
        seen_logs.add(log_key)
        cases.append(fields)
    return cases


def observation(run, configuration, origin, simulator, version):
    return {"item": run.item, "test": run.test, "seed": run.seed, "attempt": run.attempt,
            "result": run.klass, "diagnostic": run.wave, "configuration": configuration, "origin": origin,
            "simulator": simulator, "version": version, "logs": [], "errors": [],
            "observed": {}, "counted": {}, "measured": False}


def save_log(row, path, directory, pattern, case=None, kind="functional", result=None):
    entry = {"path": path.relative_to(directory).as_posix(), "case": case,
             "kind": kind, "result": result or row["result"]}
    row["logs"].append(entry)
    try:
        hits = count_hits(path, pattern)
    except (OSError, ValueError) as error:
        entry["observed"] = {}
        row["errors"].append(f"{entry['path']}: {error.strerror if isinstance(error, OSError) else error}")
        return
    entry["observed"] = hits
    credit = not row["diagnostic"] and row["result"] == entry["result"] == "pass" and kind == "functional"
    row["measured"] |= credit
    for goal, count in hits.items():
        row["observed"][goal] = row["observed"].get(goal, 0) + count
        if credit:
            row["counted"][goal] = row["counted"].get(goal, 0) + count


def observe(run, directory, pattern, simulators):
    build = run.build or {}
    simulator = build.get("simulator")
    version = simulators.get(simulator)
    mode = run.spec.get("log_coverage", {})
    if "build" in run.spec:
        row = observation(run, build.get("name", run.spec["build"]), "build", simulator, version)
    else:
        row = observation(run, None, "manifest" if "manifest" in mode else "output log", None, None)
    if run.start is None or run.directory is None:
        return [row]
    try:
        attempt = run.directory.resolve()
    except (RuntimeError, OSError):
        row["errors"].append("attempt directory cannot be resolved")
        return [row]
    if not attempt.is_relative_to(directory):
        row["errors"].append("attempt directory is outside the regression")
        return [row]
    if row["origin"] != "manifest":
        try:
            if row["origin"] == "output log" and not mode.get("stdout"):
                raise ValueError("the runner script has no declared log coverage source")
            path = file_inside(attempt, "output.log")
        except (OSError, ValueError) as error:
            row["errors"].append(str(error))
        else:
            save_log(row, path, directory, pattern)
        return [row]

    relative = mode["manifest"]
    try:
        try:
            out = (attempt / "out").resolve()
        except (RuntimeError, OSError):
            raise ValueError("out cannot be resolved") from None
        if not out.is_relative_to(attempt):
            raise ValueError("out is outside the attempt")
        cases = read_cases(file_inside(out, relative))
        if not cases:
            raise ValueError("the manifest has no cases")
    except (OSError, ValueError) as error:
        row["errors"].append(f"{relative}: {error.strerror if isinstance(error, OSError) else error}")
        return [row]

    configurations, paths = {}, defaultdict(set)
    for configuration, case, kind, result, log in cases:
        if configuration not in configurations:
            configurations[configuration] = observation(run, configuration, "manifest", None, None)
        current = configurations[configuration]
        try:
            path = file_inside(out, log)
            if path in paths[configuration]:
                raise ValueError(f"{log}: duplicate log in configuration")
            paths[configuration].add(path)
        except (OSError, ValueError) as error:
            current["errors"].append(str(error))
        else:
            save_log(current, path, directory, pattern, case, kind, result)
    return list(configurations.values())


def scopes(rows, over):
    """Group primary observations by configuration and the requested scope."""
    primary, diagnostics = defaultdict(list), defaultdict(list)
    for index, row in rows:
        test = row["test"] if over != "item" else None
        seed = row["seed"] if over == "run" else None
        key = (row["origin"], row["configuration"], row["simulator"], row["version"], test, seed)
        (diagnostics if row["diagnostic"] else primary)[key].append((index, row))
    configured = {key[-2:] for key in primary if key[0] == "manifest" and key[1] is not None}
    for group, observations in primary.items():
        origin, configuration, simulator, version, test, seed = group
        # An unstarted manifest attempt has no configuration. Only form a separate
        # unmeasured scope when there is no configuration for this scope at all.
        if (origin == "manifest" and configuration is None
            and all(row["result"] == "not run" and not row["errors"] for _, row in observations)
            and group[-2:] in configured):
            continue
        yield (origin, configuration, simulator, version, test, seed), observations, diagnostics[group]


def collect(model, attempts, directory, simulators, partial, interrupted):
    """Produce the saved coverage record used by the regression and regenerated reports."""
    requirements = {item["id"]: log for item in model["item"] if "goals" in item.get("coverage", {})
                    if (log := goal_specs(item["coverage"]["goals"])[0])}
    rule = model.get("coverage", {}).get("log_goal", DEFAULT_PATTERN)
    pattern = re.compile(rule)
    data = {"schema": SCHEMA, "kind": "log", "plan_digest": digest(model), "pattern": rule,
            "partial": partial, "interrupted": interrupted, "goals": [], "observations": []}
    by_item = defaultdict(list)
    shared = consumers(model)
    for attempt in sorted(attempts, key=lambda run: (run.order, run.seed is not None, run.seed or 0, run.attempt)):
        if attempt.kind != "test":
            continue
        items = [name for name in shared.get(attempt.test, (attempt.item,)) if name in requirements]
        if items:
            for row in observe(attempt, directory, pattern, simulators):
                data["observations"].append(row)
                for item in items:
                    by_item[item].append((len(data["observations"]), row))
    for item, specs in requirements.items():
        for over in ("item", "test", "run"):
            required = [(name, hits) for (name, scope), hits in specs.items() if scope == over]
            if not required:
                continue
            for group, primary, diagnostics in scopes(by_item[item], over):
                origin, configuration, simulator, version, test, seed = group
                countable = any(row["measured"] for _, row in primary)
                incomplete = any(row["result"] == "pass" and row["errors"] for _, row in primary)
                evidence = primary + diagnostics
                for name, hits in required:
                    observed = sum(row["observed"].get(name, 0) for _, row in evidence)
                    counted = sum(row["counted"].get(name, 0) for _, row in primary)
                    status = "not measured"
                    if countable and not incomplete:
                        status = "reached" if counted >= hits else "not reached"
                    data["goals"].append({
                        "item": item, "configuration": configuration, "origin": origin,
                        "simulator": simulator, "version": version, "test": test, "seed": seed, "over": over,
                        "goal": name, "required": hits, "observed": observed, "counted": counted, "status": status,
                        "evidence": [index for index, _ in evidence],
                    })
    return data


def saved_document(directory, name, required, read):
    """Parent triage supplies its descriptor-relative reader for all three coverage files."""
    if read is not None:
        return read(name, required)
    path = directory / name
    if not path.exists() and not required:
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if data is None:
        raise ValueError(f"{name}: expected a saved coverage object")
    return data


def read_saved(directory, plan_digest, required=False, *, read=None):
    found = saved_document(directory, FILE, required, read)
    if found is None:
        return None
    if (not isinstance(found, dict) or found.get("schema") != SCHEMA or found.get("kind") != "log"
        or found.get("plan_digest") != plan_digest
        or any(type(found.get(key)) is not bool for key in ("partial", "interrupted"))
        or not isinstance(found.get("goals"), list) or not isinstance(found.get("observations"), list)):
        raise ValueError(f"{FILE}: invalid schema, evidence or plan digest")
    for number, row in enumerate(found["observations"], 1):
        if (not isinstance(row, dict) or not isinstance(row.get("errors"), list)
            or any(not isinstance(error, str) for error in row["errors"])
            or any(not isinstance(row.get(field), str) for field in ("item", "test"))
            or type(row.get("attempt")) is not int):
            raise ValueError(f"{FILE}: invalid observation {number}")
    for number, goal in enumerate(found["goals"], 1):
        if (not isinstance(goal, dict) or not isinstance(goal.get("status"), str) or goal["status"] not in STATES
            or goal.get("over") not in ("item", "test", "run")
            or any(not isinstance(goal.get(field), str) for field in ("item", "origin", "goal"))
            or any(type(goal.get(field)) is not int or goal[field] < 0 for field in ("required", "observed", "counted"))
            or goal["required"] == 0 or goal["counted"] > goal["observed"]
            or not isinstance(goal.get("evidence"), list)
            or any(type(index) is not int or not 1 <= index <= len(found["observations"])
                   for index in goal["evidence"])):
            raise ValueError(f"{FILE}: invalid goal {number}")
    return found


def goal_counts(found):
    return Counter(goal["status"] for goal in found["goals"])


def blocked_items(found):
    return {goal["item"] for goal in (found or {}).get("goals", ()) if goal["status"] != "reached"}


def errors(found):
    for index, row in enumerate(found["observations"], 1):
        for error in row["errors"]:
            yield index, row, error
