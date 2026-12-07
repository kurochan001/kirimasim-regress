# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Run one Linux L2 regression and compare its 166 verdicts with the reference."""

import argparse
import hashlib
import json
import os
import select
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import kirimasim_shims
from kirimasim_regress.report import create_report, provenance
from kirimasim_regress.report_publish import publish_report


ROOT = Path(__file__).resolve().parents[1]
CORPUS_COMMIT = "2a9aa2f08957180e40279b2d0c47845e77c9c3f2"
CONFIGURATIONS = 166
SIMULATOR_COMMITS = {"icarus": "ca6b8d3", "kirimasim": "4f29ce63"}


def reference_verdicts(reference):
    summary = json.loads(reference)
    if summary["complete"] is not True or summary["integrity_error"]:
        raise ValueError("the reference campaign is incomplete")
    rows = summary["results"]
    verdicts = {}
    for row in rows:
        if not row["started"] or row["id"] in verdicts:
            raise ValueError(f"the reference has an unstarted or duplicate job: {row['id']}")
        if row["success"]:
            verdict = "pass"
        elif row["message"] == "job timeout":
            verdict = "timeout"
        else:
            verdict = "fail"
        verdicts[row["id"]] = verdict
    if len(verdicts) != CONFIGURATIONS:
        raise ValueError(f"expected {CONFIGURATIONS} reference jobs, found {len(verdicts)}")
    return verdicts


def compare(output, expected, reference):
    results = output / "regression/results.jsonl"
    actual = {}
    differences = []
    for line in results.read_text(encoding="utf-8").splitlines():
        result = json.loads(line)
        name = result["test"]
        if name in actual:
            differences.append({"test": name, "error": "duplicate result"})
        actual[name] = result["class"]
    for name in sorted(expected.keys() | actual.keys()):
        if expected.get(name) != actual.get(name):
            differences.append({"test": name, "expected": expected.get(name), "actual": actual.get(name)})
    comparison = {
        "reference_sha256": hashlib.sha256(reference).hexdigest(),
        "reference_jobs": len(expected),
        "actual_jobs": len(actual),
        "differences": differences,
    }
    (output / "comparison.json").write_text(json.dumps(comparison, indent=2) + "\n", encoding="utf-8")
    print(f"L2 comparison: {len(actual)}/{len(expected)} jobs, {len(differences)} differences", flush=True)
    return not differences


def run_regression(command, environment):
    if environment.get("GITLAB_CI") != "true":
        return subprocess.run(command, env=environment).returncode

    # A shell runner can lose its group leader before its descendants exit.
    # Let the regression handle SIGTERM so it also ends jobs in other sessions.
    try:
        runner = os.pidfd_open(os.getpgrp())
    except ProcessLookupError:
        return 130
    try:
        supervisor = select.poll()
        supervisor.register(runner, select.POLLIN)
        with subprocess.Popen(command, env=environment) as process:
            previous = signal.signal(signal.SIGTERM, lambda signum, _: process.send_signal(signum))
            try:
                while process.poll() is None:
                    if supervisor.poll(250):
                        process.terminate()
                        break
                return process.wait()
            finally:
                signal.signal(signal.SIGTERM, previous)
    finally:
        os.close(runner)


def run(args):
    source = provenance(args.ci_commit, args.ci_run)
    if args.report_share and source is None:
        raise ValueError("--report-share requires --ci-commit and --ci-run")
    inputs = args.inputs.resolve()
    corpus = inputs / "corpus"
    revision = subprocess.check_output(["git", "-C", corpus, "rev-parse", "HEAD"], text=True).strip()
    if revision != CORPUS_COMMIT:
        raise ValueError(f"expected corpus {CORPUS_COMMIT}, found {revision}")
    reference = (inputs / f"{args.simulator}-reference.json").read_bytes()
    expected = reference_verdicts(reference)

    output = args.out.resolve()
    output.mkdir(parents=True)
    plan = output / "plan.json"
    command = [sys.executable, ROOT / "examples/lsi-verification-handbook/make_plan.py",
               "--lsi", corpus, "--out", plan]
    if args.simulator == "kirimasim":
        command += ["--job-timeout", "900", "--command-timeout", "70", "--child-timeout", "900"]
    subprocess.run(command, check=True)

    with tempfile.TemporaryDirectory(prefix="kirimasim-l2-") as directory:
        temporary = Path(directory)
        config = temporary / "config.toml"
        config.write_text("", encoding="utf-8")
        environment = dict(os.environ)
        if args.simulator == "icarus":
            tools = inputs / "icarus/bin"
            for executable in ("iverilog", "vvp"):
                if not (tools / executable).is_file():
                    raise FileNotFoundError(tools / executable)
            environment["PATH"] = os.pathsep.join((str(tools), environment.get("PATH", os.defpath)))
            version = subprocess.run([tools / "iverilog", "-V"], capture_output=True, text=True,
                                     check=True).stdout.partition("\n")[0]
        else:
            shims, adapter, version = kirimasim_shims.write(corpus, inputs / "kirimasim", temporary / "shims", 60)
            config.write_text("[paths]\n" + f"kirimasim_shims = {json.dumps(str(shims))}\n"
                              + f"kirimasim_adapter = {json.dumps(str(adapter))}\n", encoding="utf-8")
            data = json.loads(plan.read_text(encoding="utf-8"))
            data["defaults"]["path"] = ["{kirimasim_shims}"]
            data["defaults"]["env"] = {"KIRIMASIM_ADAPTER_CONFIG": "{kirimasim_adapter}"}
            plan.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(version, flush=True)
        if SIMULATOR_COMMITS[args.simulator] not in version:
            raise ValueError(f"incorrect simulator revision in {version!r}")
        regression = output / "regression"
        run_command = [sys.executable, "-m", "kirimasim_regress", "run", plan, "--root", corpus,
                       "--config", config, "--out", regression, "-j", str(args.jobs)]
        if source:
            run_command += ["--ci-commit", source["commit"], "--ci-run", source["ci_run"]]
        status = run_regression(run_command, environment)
    if status in (0, 1):
        status = report_regression(regression, status, args.report_share)
    matched = compare(output, expected, reference) if (regression / "results.jsonl").is_file() else False
    if status < 0:
        return 128 - status
    return status or int(not matched)


def report_regression(directory, status, share):
    try:
        metadata = json.loads((directory / "regression.json").read_text(encoding="utf-8"))
        if metadata["finished"] is not True:
            return status or 1
        report = create_report(directory)
        print(f"{report}: report written", flush=True)
        if share:
            published = publish_report(report, directory, share)
            print(f"{published}: report published", flush=True)
    except (KeyError, TypeError, ValueError, OSError) as error:
        print(f"L2 report: {error}", file=sys.stderr, flush=True)
        return status or 1
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--simulator", choices=("icarus", "kirimasim"), required=True)
    parser.add_argument("--jobs", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ci-commit")
    parser.add_argument("--ci-run")
    parser.add_argument("--report-share", type=Path)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    try:
        return run(args)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"L2 acceptance: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
