# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Rank saved primary attempts and suggest a coverage-preserving subset."""

from collections import Counter, defaultdict
import shlex

from kirimasim_regress.history import attempt_identity, attempt_label, read_snapshot
from kirimasim_regress.plan.log_goals import goal_specs
from kirimasim_regress.plan.model import consumers, effective, tests
from kirimasim_regress.plan.rtl_goals import KINDS
from kirimasim_regress.report import result_label, seed_text, summarize
from kirimasim_regress.run.kirimasim_coverage import LARGEST
from kirimasim_regress.run.log_coverage import scopes

SCHEMA = "kirimasim-regress.seeds/1"
POINT_FIELDS = ("kind", "hierarchy", "source", "line", "column", "label", "group")
SCOPE_FIELDS = ("item", "origin", "configuration", "simulator", "version", "test", "seed", "over", "build")


def pair_order(pair):
    item, test, seed = pair
    return item, test, -1 if seed is None else seed


def credited_rows(data, scope, primary, shared):
    indexes = scope["evidence"]
    if (not isinstance(indexes, list) or any(type(index) is not int or not 1 <= index <= len(data["observations"])
                                             for index in indexes) or len(set(indexes)) != len(indexes)):
        raise ValueError("invalid indexes into the saved evidence")
    for index in indexes:
        row = data["observations"][index - 1]
        if row["diagnostic"] or row["result"] != "pass":
            continue
        pair = attempt_identity(row)
        if (row["attempt"] != 1 or pair not in primary or primary[pair]["class"] != "pass"
            or ("item" in scope and scope["item"] not in shared.get(row["test"], (row["item"],)))
            or any(row[key] != scope[key] for key in ("test", "seed", "origin", "configuration", "simulator", "version")
                   if scope.get(key) is not None)
            or ("build" in scope and row["configuration"] != scope["build"])):
            raise ValueError("a credited observation does not match its primary attempt or coverage scope")
        yield pair, row


def read_point_counts(data, row, kind):
    """The hits of a measurement or a case by the identity of their points, which is a number in a point set of schema 2."""
    if "point_set" in row:
        number, counts = row["point_set"], row["counts"]
        if number is None or any(type(hits) is not int or hits < 0 for hits in counts):
            raise ValueError("invalid point set or counts")
        return {(number, index): hits for index, hits in enumerate(counts)}
    counters = {}
    for point in row["points"]:
        key = point["id"] if kind == "code" else tuple(point[field] for field in POINT_FIELDS)
        hits = point["hits"]
        if key in counters or type(hits) is not int or hits < 0:
            raise ValueError("invalid or repeated native point")
        counters[key] = hits
    return counters


def named_goals_match(data, requirements, kind, shared):
    names = ("configuration", "simulator", "version", "test", "seed")
    fields = ("origin", *names) if kind == "log" else names
    by_item = defaultdict(list)
    for index, row in enumerate(data["observations"], 1):
        for item in shared.get(row["test"], (row["item"],)):
            by_item[item].append((index, row))
    expected = Counter()
    for item, goals in requirements.items():
        for spec, target in goals.items():
            *name, over = spec
            for scope, _, _ in scopes(by_item[item], over):
                expected[(item, over, scope if kind == "log" else scope[1:], tuple(name), target)] += 1
    saved = Counter()
    for row in data["goals"]:
        name = (row["goal"],) if kind == "log" else (row["selector"], row["goal"])
        saved[(row["item"], row["over"], tuple(row[key] for key in fields), name, row["required"])] += 1
    return bool(expected) and expected == saved


def required_goals(snapshot, notes):
    declared = {"log": {}, "functional": {}}
    for item in snapshot.model["item"]:
        if goals := item.get("coverage", {}).get("goals"):
            logs, functional = goal_specs(goals)
            for kind, requirements in (("log", logs), ("functional", functional)):
                if requirements:
                    declared[kind][item["id"]] = requirements
    for kind, requirements in declared.items():
        if not requirements:
            continue
        data = snapshot.coverage[kind]
        try:
            matches = data and named_goals_match(data, requirements, kind, consumers(snapshot.model))
        except (KeyError, TypeError, ValueError):
            matches = False
        if not matches or any(goal["status"] != "reached" for goal in data["goals"]):
            notes.append(f"some required {kind} coverage goals are missing or unmet")
    code = snapshot.model.get("coverage", {}).get("code", [])
    if code:
        data = snapshot.coverage["code"]
        expected = Counter((row["build"], row["scope"], tuple(row.get("sources", ())), kind, row[kind])
                           for row in code for kind in KINDS if kind in row)
        saved = Counter((row["build"], row["scope"], tuple(row.get("sources", ())), row["kind"], row.get("required"))
                        for row in data["goals"] if row["status"] == "reached") if data else Counter()
        if expected != saved:
            notes.append("some required code coverage goals are missing or unmet")


class SavedCoverage:
    def __init__(self, snapshot):
        self.primary = snapshot.primary
        self.shared = consumers(snapshot.model)
        self.units = {}
        self.contributions = defaultdict(Counter)
        self.notes = []

    def add(self, kind, number, label, scope, total, target, counts):
        if sum(counts.values()) != total:
            raise ValueError("the credited attempt counters do not match the saved total")
        if not target:
            return
        unit = len(self.units)
        context = {key: scope[key] for key in SCOPE_FIELDS if scope.get(key) is not None}
        self.units[unit] = {"kind": kind, "scope_index": number, "scope": context, "label": label,
                            "target": target, "total": total}
        for pair, hits in counts.items():
            if hits:
                self.contributions[pair][unit] = hits

    def log_goals(self, data):
        for number, goal in enumerate(data["goals"], 1):
            if goal["status"] == "not measured":
                continue
            try:
                counts = Counter()
                for pair, row in credited_rows(data, goal, self.primary, self.shared):
                    hits = row["counted"].get(goal["goal"], 0)
                    if type(hits) is not int or hits < 0:
                        raise ValueError("invalid named-goal hit count")
                    counts[pair] += hits
                self.add("log", number, goal["goal"], goal, goal["counted"],
                         min(goal["required"], goal["counted"]), counts)
            except (KeyError, TypeError, ValueError) as error:
                self.notes.append(f"log goal {number}: {error}")

    def native_measurements(self, data):
        kind = data["kind"]
        covers = defaultdict(dict)
        if kind == "functional":
            for goal in data["goals"]:
                if goal["selector"] == "cover" and goal["counted"] is not None:
                    name = goal["goal"]
                    limits = covers[goal["measurement"]]
                    limits[name] = max(limits.get(name, 1), min(goal["required"], goal["counted"]))
        for number, measurement in enumerate(data["measurements"], 1):
            try:
                if measurement.get("error") or not (measurement["counts"] if "point_set" in measurement else measurement["points"]):
                    raise ValueError(measurement.get("error") or "no measurement")
                self.native_points(data, number, measurement, covers[number])
            except (KeyError, TypeError, ValueError) as error:
                self.notes.append(f"{kind} measurement {number}: {error}")

    def native_points(self, data, number, scope, cover_limits):
        kind = data["kind"]
        saved = read_point_counts(data, scope, kind)
        eligible = defaultdict(Counter)
        paths = set()
        for pair, row in credited_rows(data, scope, self.primary, self.shared):
            if row["incomplete"]:
                raise ValueError("a primary attempt has incomplete native evidence")
            for case in row["cases"]:
                if not case["eligible"]:
                    continue
                if (case["kind"] != "functional" or case["result"] != "pass"
                    or case["fingerprint"] != scope["fingerprint"] or not isinstance(case["path"], str)
                    or case["path"] in paths):
                    raise ValueError("invalid or reused native case evidence")
                paths.add(case["path"])
                counts = read_point_counts(data, case, kind)
                if counts.keys() != saved.keys():
                    raise ValueError("the evidence and saved measurement have different point sets")
                for point, hits in counts.items():
                    eligible[point][pair] += hits
        # A code count of kirimasim stops at the largest number that a file can hold.
        limit = LARGEST if kind == "code" and "point_set" in scope else None
        for point, hits in saved.items():
            total = sum(eligible[point].values())
            if hits != (total if limit is None else min(total, limit)):
                raise ValueError("the credited native counters do not match the saved merge")
            saved[point] = total
        excluded = {entry["point"] for entry in scope.get("exclusions", [])}
        if "point_set" in scope:
            number = scope["point_set"]
            excluded = {(number, index) for index, entry in enumerate(data["point_sets"][number]) if entry.get("id") in excluded}
        if not excluded <= saved.keys():
            raise ValueError("an excluded point is absent from the saved measurement")
        for point, total in saved.items():
            if total and point not in excluded:
                if "point_set" in scope:
                    entry = data["point_sets"][point[0]][point[1]]
                    if not entry.get("counted", True):
                        continue
                    name = f"{entry['hierarchy']} {entry['kind']} {entry['label']}" if kind == "code" else entry["hierarchy"]
                    label = f"{name} ({entry['source']}:{entry['line']}:{entry['column']})"
                    target = (cover_limits.get(entry["hierarchy"], 1) if entry["kind"] == "user"
                              else min(entry.get("at_least", 1), total))
                elif kind == "code":
                    label, target = point, 1
                else:
                    point_kind, hierarchy, source, line, column, _, _ = point
                    label = f"{hierarchy} ({source}:{line}:{column})"
                    target = cover_limits.get(hierarchy, 1) if point_kind == "user" else 1
                self.add(kind, number, label, scope, total, target, eligible[point])

    def targets(self):
        return Counter({index: row["target"] for index, row in self.units.items()})

    def rank(self):
        ranking = []
        for pair, row in sorted(self.primary.items(), key=lambda entry: pair_order(entry[0])):
            if row["class"] != "pass":
                continue
            contribution = self.contributions[pair]
            unique = []
            for unit in sorted(contribution):
                evidence = self.units[unit]
                lost = evidence["target"] - (evidence["total"] - contribution[unit])
                if lost > 0:
                    unique.append({**evidence, "lost": lost})
            ranking.append({**attempt_label(pair), "unique_units": sum(entry["lost"] for entry in unique),
                            "covered_units": sum(min(hits, self.units[unit]["target"]) for unit, hits in contribution.items()),
                            "unique": unique})
        return sorted(ranking, key=lambda row: -row["unique_units"])

    def candidate(self, fixed):
        target = self.targets()
        counts = Counter()
        for pair in fixed:
            counts.update(self.contributions[pair])
        remaining = sorted(set(self.contributions) - set(fixed), key=pair_order)
        extra = []
        while missing := target - counts:
            pair = max(remaining, key=lambda pair: sum((self.contributions[pair] & missing).values()), default=None)
            if pair is None or not self.contributions[pair] & missing:
                raise ValueError("the passing attempts cannot reproduce the saved coverage")
            remaining.remove(pair)
            extra.append(pair)
            counts.update(self.contributions[pair])
        for pair in reversed(extra[:]):
            reduced = counts - self.contributions[pair]
            if target <= reduced:
                counts = reduced
                extra.remove(pair)
        return [{**attempt_label(pair), "fixed": pair in fixed} for pair in [*fixed, *extra]]


def assess(directory):
    snapshot = read_snapshot(directory)
    measured = SavedCoverage(snapshot)
    failures = []
    for pair, row in sorted(snapshot.primary.items(), key=lambda entry: pair_order(entry[0])):
        if row["class"] in ("fail", "error", "timeout"):
            failures.append({**attempt_label(pair), "class": result_label(row), "command": row["command"],
                             "reason": row["reason"], "first_error": row["first_error"]})

    log = snapshot.coverage["log"]
    if log:
        measured.log_goals(log)
    for kind in ("functional", "code"):
        if data := snapshot.coverage[kind]:
            measured.native_measurements(data)

    notes = measured.notes
    if not snapshot.summary["finished"] or snapshot.summary["interrupted"] or snapshot.summary["partial"]:
        notes.append("the regression is incomplete, interrupted or partial")
    if any(row["class"] != "pass" for row in snapshot.primary.values()):
        notes.append("some primary attempts did not pass")
    required_goals(snapshot, notes)
    if not measured.units:
        notes.append("no verified positive coverage evidence")

    candidate = None
    if not notes:
        try:
            report, _, _ = summarize(snapshot.model, snapshot.metadata, list(snapshot.primary.values()),
                                     snapshot.coverage["log"], snapshot.coverage["functional"], snapshot.coverage["code"])
            if any(item["result"] != "pass" for item in report["items"]):
                raise ValueError("some verification items did not pass")
            fixed_tests = {(item["id"], test["name"]) for _, _, item, test in tests(snapshot.model)
                           if not isinstance(effective(test, snapshot.model["defaults"]).get("seeds"), int)}
            fixed = sorted((pair for pair in snapshot.primary if pair[:2] in fixed_tests), key=pair_order)
            candidate = measured.candidate(fixed)
        except (KeyError, TypeError, ValueError) as error:
            notes.append(str(error))
    return {"schema": SCHEMA, "regression": snapshot.summary, "failed": failures, "ranked": measured.rank(),
            "candidate": candidate, "notes": notes}


def describe(advice):
    def name(row):
        return f"{row['item']} / {row['test']} / {seed_text(row['seed'])}"

    lines = [f"{len(advice['failed'])} failed primary attempts"]
    for row in advice["failed"]:
        lines.append(f"- {name(row)} — {row['class']}: {row['first_error'] or row['reason']}")
        if row["command"]:
            lines.append(f"  {shlex.join(row['command'])}")
    lines += ["", f"{len(advice['ranked'])} passing attempts ranked by contribution"]
    for row in advice["ranked"]:
        lines.append(f"- {name(row)} — {row['unique_units']} unique, {row['covered_units']} covered units")
    if advice["candidate"] is not None:
        lines += ["", f"Short-regression candidate: {len(advice['candidate'])} attempts"]
        for row in advice["candidate"]:
            lines.append(f"- {name(row)}" + (" (fixed)" if row["fixed"] else ""))
    else:
        lines += ["", "Short-regression candidate unavailable."]
    lines.extend(f"- {note}" for note in advice["notes"])
    return lines
