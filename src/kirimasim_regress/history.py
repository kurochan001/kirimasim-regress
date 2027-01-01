# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Compare saved regression evidence without changing its attempts or reports."""

from collections import defaultdict
from dataclasses import dataclass
import json
import re

from kirimasim_regress import failure_signatures

from kirimasim_regress.plan.model import tests
from kirimasim_regress.report import assigned_seeds, load_plan, read_results, result_label, saved_schedules, seed_text, valid_seed_mode
from kirimasim_regress.run import code_coverage, functional_coverage, log_coverage
from kirimasim_regress.run.regression import partition_record, sha256

SCHEMA = "kirimasim-regress.diff/1"


@dataclass
class Snapshot:
    summary: dict
    model: dict
    simulators: dict
    design_fingerprints: dict
    primary: dict
    diagnostics: list
    coverage: dict
    metadata: dict
    builds: list
    results_sha256: str


def check_attempt_seeds(model, metadata, observed):
    """A diagnostic and an interrupted attempt must also be possible under the saved selection."""
    selection = metadata["selection"]
    if "replay" in metadata or "exploration" in metadata:
        _, _, replay, explored = saved_schedules(model, metadata)
    else:
        # Earlier snapshots can have only a count of omitted tests in the selection.
        replay, explored = None, {}
        if not valid_seed_mode(selection, metadata.get("master_seed")):
            raise ValueError("invalid saved seed selection")
    for _, _, item, test in tests(model):
        key = item["id"], test["name"]
        if key in observed:
            expected = replay.get(key, ()) if replay is not None else explored.get(test["name"])
            assigned_seeds(test, model["defaults"], selection, metadata.get("master_seed"), observed.pop(key), expected)
    if observed:
        raise ValueError("saved results contain a test absent from the plan")


def read_snapshot(directory, *, saved=None):
    """A parent reader supplies files pinned to a child directory descriptor."""
    metadata = (saved.document("regression.json") if saved else
                json.loads((directory / "regression.json").read_text(encoding="utf-8")))
    if (not isinstance(metadata, dict) or metadata.get("schema") != "kirimasim-regress.regression/1"
        or any(type(metadata.get(key)) is not bool for key in ("finished", "interrupted"))
        or not isinstance(metadata.get("simulators", {}), dict) or not isinstance(metadata.get("selection"), dict)
        or type(metadata["selection"].get("not_selected")) is not int or metadata["selection"]["not_selected"] < 0):
        raise ValueError(f"{directory.name}: invalid saved regression metadata")
    content = saved.content("plan.json") if saved else None
    original, _ = load_plan(directory, metadata["plan"], None, None, True, None, content=content)
    digest = metadata["plan"]["digest"]
    provenance = metadata.get("provenance") or {}
    if not isinstance(provenance, dict):
        raise ValueError(f"{directory.name}: invalid saved CI provenance")
    summary = {"directory": str(directory), "plan_digest": digest, "finished": metadata["finished"],
               "interrupted": metadata["interrupted"],
               "partial": bool(metadata["selection"]["not_selected"]) or "replay" in metadata or "shard" in metadata,
               "commit": provenance.get("commit"), "ci_run": provenance.get("ci_run")}
    if "merge" in metadata and not metadata["finished"]:
        summary["partial"] = True
    primary, diagnostics, builds = {}, [], []
    if saved:
        results_sha256, rows = saved.results(original.model)
    else:
        results_sha256 = sha256(directory / "results.jsonl")
        rows = read_results(directory / "results.jsonl", metadata["finished"])
    observed = defaultdict(set)
    for row in rows:
        if row["kind"] != "test":
            builds.append(row)
            continue
        observed[row["item"], row["test"]].add(row["seed"])
        if row["wave"]:
            diagnostics.append(row)
        elif row["attempt"] == 1:
            primary[attempt_identity(row)] = row
    if "shard" in metadata:
        _, mine = partition_record(original.model, metadata)
        assigned = {(item, test, seed) for item, test, seed, *_ in mine}
        if not primary.keys() <= assigned or (metadata["finished"] and assigned != primary.keys()):
            raise ValueError("saved primary attempts do not match the shard")
    else:
        check_attempt_seeds(original.model, metadata, observed)
    coverage = {name: reader.read_saved(directory, digest, required=metadata.get(flag) is True and metadata["finished"],
                                        read=saved.document if saved else None)
                for name, flag, reader in (("log", "log_coverage", log_coverage),
                                           ("functional", "functional_coverage", functional_coverage),
                                           ("code", "code_coverage", code_coverage))}
    fingerprints = metadata.get("design_fingerprints", {})
    if (not isinstance(fingerprints, dict) or any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
                                                 for value in fingerprints.values())):
        raise ValueError(f"{directory.name}: invalid saved design fingerprints")
    return Snapshot(summary, original.model, metadata.get("simulators", {}), fingerprints, primary, diagnostics,
                    coverage, metadata, builds, results_sha256)


def named(place, snapshot):
    """A place with the plan and the results that were read there, so that a reader of the output can tell whether
    it belongs to a regression. Two regressions share both values only when their rows are the same, byte for byte."""
    return {**place, "plan_digest": snapshot.summary["plan_digest"], "results_sha256": snapshot.results_sha256}


def triage(directory, earlier):
    return triage_snapshots(directory, read_snapshot(directory), ((path, read_snapshot(path)) for path in earlier))


def check_reference(path, start, earlier):
    if start and earlier and failure_signatures.time_key(earlier) > failure_signatures.time_key(start):
        raise ValueError(f"{path.name}: the reference regression started later than the current one")


def triage_snapshots(directory, snapshot, earlier):
    current = failure_signatures.location(directory, snapshot.metadata)
    previous, sources = [], []
    for path, previous_snapshot in earlier:
        source = failure_signatures.location(path, previous_snapshot.metadata)
        check_reference(path, current["start"], source["start"])
        previous.append((source, [*previous_snapshot.builds, *previous_snapshot.primary.values()]))
        sources.append(named(source, previous_snapshot))
    groups = failure_signatures.group_failures(snapshot.model, [*snapshot.builds, *snapshot.primary.values()],
                                               current, previous)
    return {"schema": failure_signatures.SCHEMA, "regression": named(current, snapshot), "earlier": sources,
            "groups": groups}


def attempt_identity(row):
    return row["item"], row["test"], row["seed"]


def attempt_label(identity):
    return dict(zip(("item", "test", "seed"), identity))


def direct_experiments(snapshot):
    builds = {build["name"].casefold(): build for build in snapshot.model["build"]}
    return {(item["id"], test["name"]): (build["simulator"], snapshot.simulators.get(build["simulator"]),
                                         snapshot.design_fingerprints.get(build["name"]))
            for _, _, item, test in tests(snapshot.model) if (build := builds.get(test.get("build", "").casefold()))}


def experiment_proof(snapshot, row, direct):
    stored = (row.get("simulator"), row.get("simulator_version"), row.get("design_fingerprint"))
    simulator, version, fingerprint = direct.get((row["item"], row["test"]), stored)
    if isinstance(version, str) and version.startswith("not found:"):
        version = None
    inputs = row.get("inputs")
    hashes = None
    if isinstance(inputs, dict) and all(isinstance(value, dict) and isinstance(value.get("sha256"), str)
                                        and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) for value in inputs.values()):
        hashes = {name: data["sha256"] for name, data in inputs.items()}
    proof = {"plan digest": snapshot.summary["plan_digest"], "simulator": simulator, "simulator version": version,
             "design fingerprint": fingerprint or row.get("design_fingerprint")}
    return {**{name: value if isinstance(value, str) and value else None for name, value in proof.items()},
            "settings files": hashes}


def compare_proof(before, after):
    changed = [field for field, value in before.items() if None not in (value, after[field]) and value != after[field]]
    if changed:
        return "different", changed
    missing = [field for field, value in before.items() if value is None or after[field] is None]
    return ("unverified", missing) if missing else ("same", [])


def primary_changes(earlier, later):
    before_tools, after_tools = direct_experiments(earlier), direct_experiments(later)
    keys = set(earlier.primary) | set(later.primary)
    for identity in sorted(keys, key=lambda key: (key[:2], key[2] is not None, key[2] or 0)):
        before, after = earlier.primary.get(identity), later.primary.get(identity)
        old, new = (result_label(row) if row else None for row in (before, after))
        if old == new:
            continue
        if before is None or after is None:
            experiment, reasons = "unverified", ["missing attempt"]
        elif identity[-1] is None:
            experiment, reasons = "unverified", ["no seed"]
        else:
            experiment, reasons = compare_proof(experiment_proof(earlier, before, before_tools),
                                                experiment_proof(later, after, after_tools))
        yield {**attempt_label(identity), "earlier": old, "later": new, "experiment": experiment, "reasons": reasons,
               "same_seed_discrepancy": experiment == "same" and before["class"] != after["class"]}


def diagnostic_rows(snapshot, label):
    for row in sorted(snapshot.diagnostics, key=lambda row: (row["item"], row["test"], row["seed"] is not None,
                                                            row["seed"] or 0, row["attempt"])):
        identity = attempt_identity(row)
        primary = snapshot.primary.get(identity)
        yield {**attempt_label(identity), "side": label, "attempt": row["attempt"], "diagnostic": result_label(row),
               "primary": result_label(primary) if primary else None,
               "disagrees": bool(primary and primary["class"] != row["class"])}


def coverage_index(coverage, kind):
    index, point_lists = defaultdict(dict), {}
    fields = {"log": ("required", "observed", "counted"), "functional": ("required", "counted", "total"),
              "code": ("required", "raw_counted", "raw_total", "counted", "total")}
    for goal in (coverage or {}).get("goals", []):
        if kind == "code":
            key = (goal["build"], goal["scope"], goal["kind"], *(["; ".join(goal["sources"])] if "sources" in goal else []))
        else:
            key = tuple(goal.get(field) for field in ("item", "configuration", "over", "test", "seed", "origin", "selector", "goal"))
        tool = (goal.get("simulator", "verilator"), goal.get("version"))
        if tool in index[key]:
            raise ValueError(f"duplicate {kind} coverage scope {key}")
        counts = {field: goal.get(field) for field in fields[kind]}
        public = {"status": goal["status"], "simulator": tool[0], "version": tool[1], **counts}
        proof = {"simulator": tool[0], "version": tool[1]}
        if kind == "log":
            proof.update({"log rule": coverage.get("pattern"), "design fingerprint": None})
        else:
            case = coverage["measurements"][goal["measurement"] - 1]
            if goal["measurement"] not in point_lists:
                points = functional_coverage.saved_points(coverage, case)
                point_lists[goal["measurement"]] = sorted(
                    json.dumps({key: value for key, value in point.items() if key != "hits"}, sort_keys=True) for point in points)
            proof.update({"design fingerprint": case.get("fingerprint"),
                          "point set": point_lists[goal["measurement"]] or None})
            if kind == "code":
                proof["exclusions"] = sorted(entry["point"] for entry in case["exclusions"])
            if kind == "code" or goal.get("selector") == "group":
                proof["denominator"] = goal.get("total") or None
        if goal["status"] == "not measured":
            proof["design fingerprint"] = None
        index[key][tool] = (public, proof)
    return index


def coverage_rows(earlier, later):
    for kind in ("log", "functional", "code"):
        before = coverage_index(earlier.coverage[kind], kind)
        after = coverage_index(later.coverage[kind], kind)
        for key in sorted(set(before) | set(after), key=json.dumps):
            old, new = before.get(key, {}), after.get(key, {})
            if len(old) <= 1 and len(new) <= 1:
                pairs = [(next(iter(old.values()), None), next(iter(new.values()), None))]
            else:
                pairs = [(old.get(tool), new.get(tool)) for tool in sorted(set(old) | set(new), key=json.dumps)]
            for left, right in pairs:
                comparison, reasons = compare_proof(left[1], right[1]) if left and right else ("unverified", ["missing evidence"])
                names = ("build", "scope", "metric", "sources") if kind == "code" else (
                    "item", "configuration", "scope", "test", "seed", "origin", "selector", "goal")
                yield {"kind": kind, **dict(zip(names, key)), "earlier": left[0] if left else None,
                       "later": right[0] if right else None, "comparison": comparison, "reasons": reasons}


def compare(earlier, later):
    before, after = read_snapshot(earlier), read_snapshot(later)
    return {"schema": SCHEMA, "earlier": named(before.summary, before), "later": named(after.summary, after),
            "verdict_changes": list(primary_changes(before, after)),
            "diagnostics": [*diagnostic_rows(before, "earlier"), *diagnostic_rows(after, "later")],
            "coverage": list(coverage_rows(before, after))}


def describe(comparison):
    for side in ("earlier", "later"):
        run = comparison[side]
        status = ", ".join(name for name in ("partial", "interrupted") if run[name])
        if not run["finished"] and not run["interrupted"]:
            status = ", ".join(filter(None, (status, "unfinished")))
        yield f"{side.title()} {run['directory']}" + (f" ({status})" if status else "")
    yield f"\n{len(comparison['verdict_changes'])} primary verdict changes"
    for row in comparison["verdict_changes"]:
        ends = f"{row['earlier'] or 'missing'} → {row['later'] or 'missing'}"
        detail = "same-seed discrepancy" if row["same_seed_discrepancy"] else row["experiment"]
        if row["reasons"]:
            detail += f" ({', '.join(row['reasons'])})"
        yield f"- {row['item']} / {row['test']} / {seed_text(row['seed'])} — {ends}, {detail}"
    for row in comparison["diagnostics"]:
        if row["disagrees"]:
            yield (f"- {row['side']} diagnostic attempt {row['attempt']} / {row['test']} / {seed_text(row['seed'])} — "
                   f"{row['diagnostic']}, primary {row['primary']}")
    for kind in ("log", "functional", "code"):
        records = [row for row in comparison["coverage"] if row["kind"] == kind]
        if not records:
            continue
        compatible = sum(row["comparison"] == "same" for row in records)
        yield f"\n{kind.title()} coverage — {compatible} comparable, {len(records) - compatible} other scopes"
        for row in records:
            if row["earlier"] == row["later"]:
                continue
            fields = ("build", "item", "configuration", "scope", "sources", "test", "seed", "metric", "goal")
            name = " / ".join(str(row[key]) for key in fields if row.get(key) is not None)
            values = []
            for side in ("earlier", "later"):
                goal = row[side]
                if goal is None:
                    values.append("missing")
                else:
                    total = f"/{goal['total']}" if goal.get("total") is not None else ""
                    values.append(f"{goal['status']} ({goal['counted']}{total}, required {goal['required']})")
            label = "comparable" if row["comparison"] == "same" else row["comparison"]
            if row["reasons"]:
                label += f" ({', '.join(row['reasons'])})"
            yield f"- {name} — {' → '.join(values)}, {label}"
