# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Schedule regression jobs on Slurm and reconcile worker and scheduler evidence."""

from dataclasses import asdict
from datetime import datetime
import json
import math
from pathlib import Path
import sys
import time

from kirimasim_regress.plan.values import seconds
from kirimasim_regress.run.slurm import Array, Slurm, SlurmError
from kirimasim_regress.run.slurm_worker import CANCEL, SCHEMA, STARTED, STATUS, write_json

BATCH_SIZE = 64
POLL_INTERVAL = 0.4
ACCOUNTING_WAIT = 15
TERMINAL = {"BOOT_FAIL", "CANCELLED", "COMPLETED", "DEADLINE", "FAILED", "NODE_FAIL", "OUT_OF_MEMORY",
            "PREEMPTED", "REVOKED", "SPECIAL_EXIT", "TIMEOUT"}
BOOTSTRAP = """#!/usr/bin/env python3
import os
import sys

python, package, manifest = sys.argv[1:]
path = os.environ.get("PYTHONPATH")
os.environ["PYTHONPATH"] = os.pathsep.join([package, path]) if path else package
os.execv(python, [python, "-m", "kirimasim_regress.run.slurm_worker", manifest])
"""


class SlurmPool:
    def __init__(self, regression):
        self.regression = regression
        self.settings = regression.settings
        self.root = regression.options.out / "slurm"
        self.transport = Slurm()
        self.number = 0
        self.queue_limit = seconds(self.settings.get("slurm.queue_timeout", "1h"))
        self.default_time = self.settings.get("slurm.job_timeout", "1h")

    def take_batch(self, pending):
        cpus = pending[0].cpus
        runs = []
        while pending and pending[0].cpus == cpus and len(runs) < BATCH_SIZE:
            runs.append(pending.popleft())
        return runs

    def run(self, pending):
        regression = self.regression
        while pending and not regression.interrupted and not regression.cleanup_failed:
            runs = self.take_batch(pending)
            self.run_batch(runs)
            for run in reversed(runs):
                regression.queue_diagnostic(run, pending)
        while pending:
            run = pending.popleft()
            run.klass, run.reason = "not run", "interrupted" if regression.interrupted else "cleanup error"
            regression.record(run)

    def run_batch(self, runs):
        regression = self.regression
        self.number += 1
        batch = self.root / f"batch-{self.number:04}"
        batch.mkdir(parents=True)
        bootstrap = self.root / "worker.py"
        if not bootstrap.exists():
            bootstrap.write_text(BOOTSTRAP, encoding="utf-8")
        manifest = batch / "manifest.json"
        name = f"kreg_{regression.id}_{self.number}"
        requests = [self.request(run) for run in runs]
        write_json(manifest, {"schema": SCHEMA, "name": name, "jobs": requests})
        minutes = math.ceil((max(request["seconds"] for request in requests) + regression.grace + 15) / 60)
        request = Array(bootstrap, batch, batch / "%A_%a.log", len(runs), regression.options.jobs // runs[0].cpus,
                        runs[0].cpus, minutes, (sys.executable, str(Path(__file__).resolve().parents[2]), str(manifest)),
                        self.settings.get("slurm.partition"), self.settings.get("slurm.memory_mib"),
                        self.settings.get("slurm.licenses"), name)
        if regression.interrupted:
            for run in runs:
                run.klass, run.reason = "not run", "interrupted"
                regression.record(run)
            return
        try:
            job = self.transport.submit(request)
        except SlurmError as error:
            (batch / CANCEL).touch()
            regression.cleanup_failed = True
            for index, run in enumerate(runs):
                run.scheduler = {"backend": "slurm", "name": name, "index": index}
                run.klass, run.reason = "error", f"Slurm submission unconfirmed: {error}"
                regression.record(run)
            return
        try:
            write_json(batch / "array.json", {"schema": SCHEMA, "name": name, "job": job})
            for index, run in enumerate(runs):
                run.scheduler = {"backend": "slurm", "name": name, "job": job, "index": index}
            self.wait_for_batch(job, batch, runs, minutes)
        except OSError:
            self.cancel(job)
            raise
        finally:
            regression.running = []

    def request(self, run):
        regression = self.regression
        run.directory.mkdir(parents=True, exist_ok=False)
        timeout = run.spec.get("timeout", self.default_time)
        env, path = regression.job_environment(run)
        return {"item": run.item, "test": run.test, "seed": run.seed, "attempt": run.attempt,
                "directory": str(run.directory), "cwd": str(regression.job_cwd(run)), "command": run.command,
                "env": env, "path": path, "mark": regression.job_mark(run), "seconds": seconds(timeout),
                "timeout_reason": f"time limit {timeout}", "log_limit": regression.log_limit, "grace": regression.grace,
                "inputs": [{"kind": kind, "file": str(found["file"]), "sha256": found["sha256"],
                            "copy": run.spec.get("input_copy", {}).get(kind)} for kind, found in run.inputs.items()]}

    def cancel(self, job, index=None):
        try:
            self.transport.cancel(job, index)
        except SlurmError as error:
            self.regression.say(f"Slurm cancellation for {job if index is None else f'{job}_{index}'}: {error}")

    def wait_for_batch(self, job, batch, runs, minutes):
        regression = self.regression
        remaining = dict(enumerate(runs))
        began = last_contact = time.monotonic()
        hard_limit = began + self.queue_limit + minutes * 60 + ACCOUNTING_WAIT
        stop_at = None
        missing = {}
        requested = {}
        forced = False
        problem = "Slurm accounting unavailable"
        while remaining:
            now = time.monotonic()
            if (regression.interrupted or regression.cleanup_failed) and stop_at is None:
                (batch / CANCEL).touch()
                stop_at = now + regression.grace + 6
            if stop_at is not None and now >= stop_at and not forced:
                self.cancel(job)
                forced = True
                hard_limit = min(hard_limit, now + ACCOUNTING_WAIT)
            try:
                queued = self.transport.queued(job)
                accounting = self.transport.accounting(job)
            except SlurmError as error:
                problem = str(error)
                if now >= hard_limit or now - last_contact >= ACCOUNTING_WAIT:
                    break
                time.sleep(POLL_INTERVAL)
                continue
            last_contact = now
            regression.running = [run for index, run in remaining.items()
                                  if queued.get(index) in ("RUNNING", "CONFIGURING", "COMPLETING")]
            for index, run in list(remaining.items()):
                active = queued.get(index)
                outcome = accounting.for_element(index)
                worker = (run.directory / STARTED).is_file()
                if active == "PENDING" and index not in requested and (stop_at is not None or now >= began + self.queue_limit):
                    if regression.interrupted:
                        requested[index] = "interrupted"
                    elif regression.cleanup_failed:
                        requested[index] = "cleanup error"
                    else:
                        requested[index] = "Slurm queue timeout"
                    (run.directory / CANCEL).touch()
                    self.cancel(job, index)
                if active is not None:
                    missing.pop(index, None)
                    continue
                if outcome is None and (len(runs) == 1 or (index in requested and not worker)):
                    outcome = accounting.cancelled_before_allocation
                if outcome is not None and outcome.state in TERMINAL:
                    if (outcome.state == "COMPLETED" and not (run.directory / STATUS).is_file()
                        and now - missing.setdefault(index, now) < ACCOUNTING_WAIT):
                        continue
                    self.finish(run, outcome, requested.get(index))
                    remaining.pop(index)
                elif now - missing.setdefault(index, now) >= ACCOUNTING_WAIT:
                    self.finish(run, None, requested.get(index), problem)
                    remaining.pop(index)
            if now >= hard_limit:
                break
            if remaining:
                time.sleep(POLL_INTERVAL)
        if remaining:
            (batch / CANCEL).touch()
            self.cancel(job)
            for index, run in remaining.items():
                self.finish(run, None, requested.get(index), problem)

    def finish(self, run, outcome, requested, problem=""):
        regression = self.regression
        if outcome is not None:
            run.scheduler.update(asdict(outcome))
            submitted, started = outcome.submitted, outcome.started
            if submitted and started:
                try:
                    run.scheduler["queue_seconds"] = (datetime.fromisoformat(started)
                                                       - datetime.fromisoformat(submitted)).total_seconds()
                except ValueError:
                    pass
        if requested == "Slurm queue timeout":
            klass, reason = "error", requested
        elif outcome is None:
            regression.cleanup_failed = True
            klass, reason = ("not run", "interrupted; " + problem) if regression.interrupted else ("error", problem)
        elif outcome.state in ("NODE_FAIL", "BOOT_FAIL"):
            regression.cleanup_failed = True
            klass, reason = "error", f"Slurm node failure ({outcome.state})"
        elif outcome.state in ("TIMEOUT", "DEADLINE"):
            klass, reason = "timeout", "Slurm time limit"
        elif outcome.state == "CANCELLED":
            if regression.interrupted or requested == "cleanup error":
                klass, reason = "not run", "interrupted" if regression.interrupted else requested
            else:
                klass, reason = "error", "Slurm external cancellation"
        elif outcome.state == "COMPLETED":
            klass, reason = self.worker_result(run)
        else:
            klass, reason = "error", f"Slurm allocation ended in state {outcome.state}"
        regression.classify_finished(run, klass, reason)

    def worker_result(self, run):
        try:
            record = json.loads((run.directory / STATUS).read_text(encoding="utf-8"))
            if (record["schema"] != SCHEMA or record["job"] != run.scheduler["job"] or
                record["index"] != run.scheduler["index"] or record["class"] not in (None, "not run", "timeout", "error")
                or not isinstance(record["reason"], str) or type(record["cleanup"]) is not bool
                or (record["exit_code"] is not None and type(record["exit_code"]) is not int)
                or (record["class"] is None and (not record["start"] or type(record["exit_code"]) is not int))):
                raise ValueError("invalid worker outcome")
            run.start = datetime.fromisoformat(record["start"]) if record["start"] else None
            run.end = datetime.fromisoformat(record["end"])
            run.exit_code = record["exit_code"]
            klass, reason = record["class"], record["reason"]
            if not record["cleanup"]:
                self.regression.cleanup_failed = True
                return klass or "error", f"{reason}; cleanup error" if reason else "Slurm worker could not verify cleanup"
            return klass, reason
        except (KeyError, TypeError, OSError, ValueError) as error:
            return "error", f"Slurm worker evidence unavailable: {error}"
