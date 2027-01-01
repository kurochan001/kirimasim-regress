# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Recheck only human exclusions that explicitly bind a UNR manifest and point."""

import json
from pathlib import Path
import re
from subprocess import DEVNULL, TimeoutExpired, run
from tempfile import NamedTemporaryFile, TemporaryDirectory

from kirimasim_regress import part_files
from kirimasim_regress.plan.rtl_goals import EXCLUSION_FIELDS


def requested(entry):
    evidence = entry["evidence"].lower()
    return evidence.startswith("reviewed/manifest.json") or "manifest.json#sha256=" in evidence or "&point_key=" in evidence


def valid(record, row):
    if not isinstance(record, dict) or any(not isinstance(record.get(key), str) for key in (*EXCLUSION_FIELDS, "detail")):
        return False
    entry = {key: record[key] for key in EXCLUSION_FIELDS}
    return (record["build"] == row["build"] and requested(entry) and record.get("decision") in ("applied", "suspended")
            and (record["decision"] == "applied") == (entry in row["exclusions"]))


def check(root, code, entry, digest):
    # The checker's evidence paths are relative to the supplied row.
    with NamedTemporaryFile(dir=root, suffix=".json", delete_on_close=False) as row:
        row.write(json.dumps(entry, ensure_ascii=False).encode())
        row.close()
        command = ["kirimasim-unr", "audit", str(root / "current"), "--code", str(code),
                   "--exclusion", row.name, "--build", entry["build"]]
        result = run(command, stdin=DEVNULL, capture_output=True, timeout=60, check=False)
    if result.returncode == 4:
        return "UNR requested another review"
    if result.returncode:
        return "UNR audit failed"
    answer = part_files.parse(result.stdout.decode("utf-8"))
    if (not isinstance(answer, dict) or answer.get("status") != "MATCHED" or answer.get("manifest_sha256") != digest
            or any(answer.get(field) != entry[field] for field in ("build", "kind", "point"))):
        return "inconsistent UNR audit response"
    return None


def suspension(data, measurement, entry, root, code):
    match = re.fullmatch(r"reviewed/manifest\.json#sha256=([0-9a-f]{64})&point_key=[0-9a-f]{64}", entry["evidence"])
    if not match:
        return "invalid UNR reference"
    if data["partial"] or data["interrupted"] or data["unselected_builds"]:
        return "partial or interrupted regression"
    number = measurement.get("point_set")
    if number is None or measurement["error"]:
        return "no complete kirimasim measurement"
    slots = [i for i, point in enumerate(data["point_sets"][number])
             if point["id"] == entry["point"] and point["kind"] == entry["kind"] and point["counted"]]
    if len(slots) != 1:
        return "point missing or ambiguous"
    if measurement["counts"][slots[0]]:
        return "simulation hit"
    if root is None:
        return "supply --unr-review for this reference"
    try:
        return check(root, code, entry, match[1])
    except TimeoutExpired:
        return "UNR audit timed out"
    except OSError:
        return "UNR audit or review directory unavailable"
    except (ValueError, RecursionError):
        return "invalid UNR audit response"


def review(data, requests, root):
    """Give every decision the same unadjusted counters, then return the decisions in plan order."""
    decisions = []
    with TemporaryDirectory() as work:
        code = Path(work) / "code.json"
        with code.open("w", encoding="utf-8") as out:
            json.dump(data, out, ensure_ascii=False)
        for measurement in data["measurements"]:
            for entry in requests.get(measurement["build"], []):
                reason = suspension(data, measurement, entry, root, code)
                decisions.append((measurement, entry, reason))
    for measurement, entry, reason in decisions:
        decision = dict(entry, decision="suspended" if reason else "applied", detail=reason or "UNR matched")
        measurement.setdefault("reviews", []).append(decision)
        if not reason:
            measurement["exclusions"].append(entry)
