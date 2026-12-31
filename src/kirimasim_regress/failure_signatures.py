# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Group saved primary failures by a deterministic symptom signature."""

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import re

from kirimasim_regress import first_errors
from kirimasim_regress.plan.log_goals import relative_path
from kirimasim_regress.plan.model import effective, tests

GROUP_SHEET = "Failure groups"
SCHEMA = "kirimasim-regress.triage/1"
FAILURES = {"fail", "error", "timeout"}
BUILT_IN = (
    (re.compile(r"""(?P<quote>["'])(?:[A-Za-z]:[\\/]|/)[^\r\n"']+(?P=quote)"""), "<path>"),
    (re.compile(r"""(?<![\w:/])(?:[A-Za-z]:[\\/]|/|(?:\.{1,2}/)|(?:[\w.-]+/)+)[^\s<>'"{}()|,;:\[\]]+"""), "<path>"),
    (re.compile(r"\b\d+(?:\.\d+)?\s*(?:fs|ps|ns|us|ms|s)\b", re.IGNORECASE), "<time>"),
    (re.compile(r"(?<=\[)[+-]?\d+(?=\])"), "<index>"),
    # SystemVerilog literals without X or Z, and words of data without a prefix: 4, 8, 16 or 32 hexadecimal digits
    # with a letter and a decimal digit, so that an English word stays.
    (re.compile(r"(?<![\w'])(?:\d+)?'[sS]?(?:[hH][\da-fA-F_]+|[dD][\d_]+|[oO][0-7_]+|[bB][01_]+)(?!\w)"), "<number>"),
    (re.compile(r"(?<![\w.])(?=[\da-fA-F]*\d)(?=[\da-fA-F]*[a-fA-F])"
                r"(?:[\da-fA-F]{4}|[\da-fA-F]{8}|[\da-fA-F]{16}|[\da-fA-F]{32})(?![\w.])"), "<number>"),
    (re.compile(r"(?<![\w.])[+-]?(?:0x[\da-f]+|\d+(?:\.\d+)?(?:e[+-]?\d+)?)(?![\w.])", re.IGNORECASE), "<number>"),
)
LATEST = datetime.max.replace(tzinfo=timezone.utc)


def time_key(value):
    if value:
        try:
            moment = datetime.fromisoformat(value)
            return moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            pass
    return LATEST


def location(directory, metadata):
    provenance = metadata.get("provenance") or {}
    return {"directory": str(directory), "start": metadata.get("start"), "commit": provenance.get("commit"),
            "ci_run": provenance.get("ci_run")}


def log_name(row):
    if row.get("directory") and row.get("start"):
        try:
            return (relative_path(row["directory"]) / "output.log").as_posix()
        except ValueError:
            pass
    return None


def symptom(row, spec, directory):
    """(text of the signature, position, simulator's error as text) of a failure.

    The signature is made from a line that the plan's first_error_pattern selected, or else from the simulator's
    own first error, or else from the recorded message without the name of its JUnit case.
    """
    message = row["first_error"] or row["reason"] or "no error detail"
    if row["kind"] != "test":
        return message, first_errors.position(None, message), None
    error, case = first_errors.evidence(row, directory, spec.get("junit"))
    message = first_errors.message_without_case(row, case) or message
    added = first_errors.addition(row["first_error"], error)
    pattern = spec.get("first_error_pattern")
    if error is None or (pattern and row["reason"].startswith("exit code") and re.search(pattern, row["first_error"])):
        return message, first_errors.position(None, message), added
    scope = f"{error['scope']}: " if error.get("scope") else ""
    return scope + error["message"], first_errors.position(error, message), added


def observations(records, regression, substitutions, specs):
    for row in records:
        if row["wave"] or row["attempt"] != 1 or row["class"] not in FAILURES:
            continue
        if row["kind"] == "test" and row.get("directory") is None and (
            row["reason"] == "build" or row["reason"].startswith("build ")
        ):
            continue
        message = row["first_error"] or row["reason"] or "no error detail"
        signature, position, added = symptom(row, specs.get((row["item"], row["test"]), {}), regression["directory"])
        for pattern, replacement in substitutions:
            signature = pattern.sub(replacement, signature)
        signature = " ".join(signature.split()) or "no error detail"
        result = "known failure" if row["known"] else row["class"]
        issue = row.get("known_issue") if row["known"] else None
        member = {key: row[key] for key in ("kind", "item", "test", "seed", "attempt")}
        member.update(time=row.get("start") or row.get("end") or regression["start"], message=message, log=log_name(row),
                      simulator_error=added, position=position)
        yield (row["kind"], result, issue, signature), member


def member_order(member):
    return time_key(member["time"]), member["item"], member["test"], -1 if member["seed"] is None else member["seed"]


def occurrence_order(occurrence):
    return time_key(occurrence["time"]), time_key(occurrence["start"]), occurrence["directory"], member_order(occurrence)


def group_failures(model, records, current, earlier=()):
    custom = model.get("triage", {}).get("signature_rules", [])
    substitutions = [(re.compile(rule["pattern"]), rule["replacement"]) for rule in custom] + list(BUILT_IN)
    specs = {(item["id"], test["name"]): effective(test, model["defaults"])
             for _, _, item, test in (tests(model) if "item" in model else ())}
    groups = {}
    for key, member in observations(records, current, substitutions, specs):
        if key not in groups:
            kind, klass, issue, signature = key
            identifier = hashlib.sha256(json.dumps(key, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
            groups[key] = {"id": identifier, "kind": kind, "class": klass, "known_issue": issue,
                           "signature": signature, "members": []}
        groups[key]["members"].append(member)

    for group in groups.values():
        members = group["members"]
        members.sort(key=member_order)
        group["count"] = len(members)
        found = Counter(member["position"] for member in members if member["position"])
        group["positions"] = [{"position": name, "count": count}
                              for name, count in sorted(found.items(), key=lambda entry: (-entry[1], entry[0]))]
        group["representative"] = members[0]
        group["first_seen"] = {**current, **members[0]}

    for source, rows in earlier:
        for key, member in observations(rows, source, substitutions, specs):
            if key in groups:
                occurrence = {**source, **member}
                if occurrence_order(occurrence) < occurrence_order(groups[key]["first_seen"]):
                    groups[key]["first_seen"] = occurrence
    return sorted(groups.values(), key=lambda group: (-group["count"], group["class"], group["signature"], group["id"]))


def sheet_rows(groups):
    rows = [("Signature ID", "Kind", "Class", "Known issue", "Symptom", "Count", "First observed", "Item", "Test",
             "Seed", "Attempt", "Log")]
    for group in groups:
        sample = group["representative"]
        rows.append((group["id"], group["kind"], group["class"], group["known_issue"], group["signature"],
                     group["count"], group["first_seen"]["time"], sample["item"], sample["test"],
                     "unseeded" if sample["seed"] is None else str(sample["seed"]), sample["attempt"], sample["log"]))
    return rows


def add_sheet(sections, groups, occupied=()):
    if not groups:
        return sections
    names = {name.casefold() for name in (*sections, *occupied)}
    sheet = GROUP_SHEET
    suffix = 2
    while sheet.casefold() in names:
        sheet = f"{GROUP_SHEET} {suffix}"
        suffix += 1
    return {**sections, sheet: sheet_rows(groups)}


def describe(triage, *, prefix=""):
    groups = triage["groups"]
    lines = [f"{len(groups)} failure group{'' if len(groups) == 1 else 's'} in {triage['regression']['directory']}"]
    for group in groups:
        sample = group["representative"]
        first = group["first_seen"]
        seed = "unseeded" if sample["seed"] is None else str(sample["seed"])
        lines += [f"- {group['id'][:12]} {group['class']}, {group['count']} — {group['signature']}",
                  f"  First observed {first['time'] or 'at an unrecorded time'} in {first['directory']}",
                  f"  {sample['item']} / {sample['test']} / {seed} / attempt {sample['attempt']}"]
        if sample["log"]:
            lines.append(f"  {prefix}{sample['log']}")
        if sample["simulator_error"]:
            lines.append(f"  Simulator: {sample['simulator_error']}")
        if group["positions"]:
            lines.append("  At " + ", ".join(f"{found['position']} ({found['count']})" for found in group["positions"]))
    return lines
