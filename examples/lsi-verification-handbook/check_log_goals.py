# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Compare M3a's named log goals with a saved Icarus Verilog corpus run."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess
import sys

from kirimasim_regress.plan.log_goals import DEFAULT_PATTERN, relative_path
from kirimasim_regress.run.log_coverage import MANIFEST_SCHEMA, VERDICTS, count_hits, file_inside, parse_cases

REVISION = "2a9aa2f08957180e40279b2d0c47845e77c9c3f2"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def case_manifest(out, test):
    """Translate case records, independently of the runner's coverage totals."""
    cases = []
    for path in sorted(out.rglob("result.json")):
        relative = path.relative_to(out)
        case = read_json(file_inside(out, relative.as_posix()))
        if not isinstance(case, dict):
            raise ValueError(f"{relative}: the case result must be an object")
        status = case.get("status")
        if status is None:
            # TMR saves aggregate fault checks with a success flag beside the case results.
            if test == "local-tmr" and type(case.get("success")) is bool and "id" in case:
                continue
            if test == "local-video-async" and "case" in case and type(case.get("success")) is bool:
                raise ValueError("the runner credits passing scenarios and counter checks, without named COVER lines")
            raise ValueError(f"{relative}: no recognized case verdict")
        configuration = case.get("configuration") or (relative.parts[0] if len(relative.parts) > 2 else "default")
        name = case.get("id")
        kind = case.get("category")
        if kind is None:
            kind = "diagnostic" if case.get("mutation") or status in ("detected", "survived") else "functional"
        if (not isinstance(configuration, str) or not isinstance(name, str)
            or kind not in ("functional", "diagnostic", "mutation")):
            raise ValueError(f"{relative}: invalid configuration, case ID or category")
        if test == "local-reduction":
            name = relative.parent.as_posix()
        if status in ("detected", "survived"):
            status = "pass" if status == "detected" else "fail"
        if status not in VERDICTS:
            raise ValueError(f"{relative}: unrecognized verdict {status!r}")
        fallback = (relative.parent / "simulation.log").as_posix()
        log = relative_path(case.get("log", fallback)).as_posix()
        if kind != "functional" and not (out / log).is_file():
            continue
        file_inside(out, log)
        cases.append({"configuration": configuration, "case": name, "result": status,
                      "kind": "functional" if kind == "functional" else "diagnostic", "log": log})
    if not cases:
        raise ValueError("no case logs with a saved verdict")
    return {"schema": MANIFEST_SCHEMA, "cases": cases}


def covered_goals(out, manifest):
    pattern = re.compile(DEFAULT_PATTERN)
    found = defaultdict(set)
    for configuration, _, kind, result, log in parse_cases(manifest):
        goals = found[configuration]
        if kind == "functional" and result == "pass":
            goals.update(count_hits(file_inside(out, log), pattern))
    return found


def catalog_goals(out, catalog, test):
    goals = {goal for entry in catalog["requirements"] for goal in entry.get("goals", ())}
    if re.fullmatch(r"local-arbiter-ports[234]", test):
        ports = read_json(out / "manifest.json")["configuration"]["ports"]
        if type(ports) is not int or ports not in (2, 3, 4):
            raise ValueError("unknown arbiter port count")
        for entry in catalog["requirements"]:
            if entry["kind"] == "mask-cross":
                goals.update(f"mask/{mask}/ready{ready}" for mask in range(2 ** ports) for ready in (0, 1))
            elif entry["kind"] == "per-port":
                goals.update(f"serve/port{port}" for port in range(ports))
            elif entry["kind"] == "rotation":
                goals.update(f"rotate/from{port}/to{(port + 1) % ports}" for port in range(ports))
    return goals


def reference_goals(out, catalog, test):
    """Read the comparison only after counting the logs."""
    declared = catalog_goals(out, catalog, test)
    if test == "local-reduction":
        profiles = read_json(out / "summary.json")["measurements"]
        reports = {name: {"required": row["coverage_required"], "missing": row["missing"]}
                   for name, row in profiles.items()}
    else:
        data = read_json(out / "coverage.json")
        reports = {"default": data} if "missing" in data else data
    for configuration, report in sorted(reports.items()):
        required = report["required"]
        if isinstance(required, list):
            goals = set(required)
        elif "requirements" in report:
            goals = {goal for entry in report["requirements"] for goal in entry.get("goals", ())}
        else:
            goals = declared
        missing = set(report["missing"])
        if (not goals <= declared or not missing <= goals
            or (type(required) is int and len(goals) != required)):
            raise ValueError(f"{configuration}: the reference has unknown applicable requirements")
        yield configuration, goals, missing


def compare(regression, corpus):
    if subprocess.check_output(["git", "-C", corpus, "rev-parse", "HEAD"], text=True).strip() != REVISION:
        raise ValueError(f"the example needs corpus revision {REVISION}")
    plan = read_json(regression / "plan.json")
    with (regression / "results.jsonl").open(encoding="utf-8") as results:
        jobs = [json.loads(row) for row in results]
    primary = {row["test"]: row for row in jobs if row["kind"] == "test" and not row["wave"]}
    total_examples, total_jobs, compared, matching = 0, 0, 0, 0
    issues = []
    for item in plan["item"]:
        selected = False
        for test in item["test"]:
            runner = file_inside(corpus, test["script"])
            catalog = runner.with_name("requirements.json")
            if not catalog.is_file():
                continue
            selected = True
            total_jobs += 1
            name = test["name"]
            try:
                row = primary[name]
                if row["class"] != "pass":
                    raise ValueError("no passing primary attempt")
                attempt = (regression / row["directory"]).resolve()
                out = (attempt / "out").resolve()
                if not out.is_relative_to(regression) or not out.is_dir():
                    raise ValueError("attempt output is unavailable")
                actual = covered_goals(out, case_manifest(out, name))
                for configuration, goals, reference in reference_goals(out, read_json(catalog), name):
                    if configuration not in actual:
                        issues.append({"test": name, "configuration": configuration, "error": "no case logs"})
                        continue
                    compared += 1
                    missing = goals - actual[configuration]
                    if missing == reference:
                        matching += 1
                    else:
                        issues.append({"test": name, "configuration": configuration,
                                       "missing_from_logs": sorted(missing), "reference_missing": sorted(reference)})
            except (OSError, ValueError, KeyError) as error:
                issues.append({"test": name, "error": str(error)})
        total_examples += selected
    return {"corpus": REVISION, "examples_with_catalog": total_examples, "test_configurations": total_jobs,
            "coverage_configurations_compared": compared, "matching": matching, "issues": issues}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regression", type=Path, required=True, help="the saved Icarus Verilog regression directory")
    parser.add_argument("--corpus", type=Path, required=True, help="a checkout of the pinned corpus")
    args = parser.parse_args(argv)
    try:
        report = compare(args.regression.resolve(), args.corpus.resolve())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(bool(report["issues"]))


if __name__ == "__main__":
    sys.exit(main())
