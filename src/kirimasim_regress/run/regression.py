# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Running a regression: selection, jobs, places, time limits, interrupts and outputs (M1b).

docs/notes/m1b-proposal.md says what each part does. M1b runs runner-script
tests; a test that names a build waits for the adapters of M1c and is recorded
as error without being started.
"""

import datetime
import hashlib
import html
import json
import os
import platform
import random
import re
import shlex
import shutil
import signal
import sys
import time
import uuid
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from kirimasim_regress import __version__, first_errors, place_names
from kirimasim_regress.plan import values as v
from kirimasim_regress.plan.model import consumers, digest, references, effective, seed_list, tests, to_json
from kirimasim_regress.run.adapters import adapter_for, first_line
from kirimasim_regress.run.exploration import Exploration, derive_seed
from kirimasim_regress.run.judge import judge, read_log
from kirimasim_regress.run import (code_coverage, experiment, formal, functional_coverage, kirimasim_coverage, log_coverage,
                                   measurements)
from kirimasim_regress.run.processes import MARK, end_job, job_left, launch, open_log
from kirimasim_regress.run.slurm_pool import SlurmPool

if TYPE_CHECKING:
    from kirimasim_regress.replay import Replay

ORDER = ("fail", "error", "timeout", "not run")
GRACE = "10s"
LOG_LIMIT = 2**30


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def stamp(moment):
    return moment.isoformat(timespec="seconds").replace("+00:00", "Z") if moment else None


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_atomic(path, text):
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


@dataclass
class Run:
    """One attempt of one test with one seed."""
    item: str
    test: str
    seed: object
    attempt: int
    spec: dict
    order: tuple
    cpus: int = 1
    wave: bool = False
    command: list = field(default_factory=list)
    klass: str = ""
    reason: str = ""
    first_error: str = ""
    exit_code: object = None
    start: object = None
    end: object = None
    directory: object = None
    params: dict = field(default_factory=dict)
    inputs: dict = field(default_factory=dict)
    process: object = None
    mark: str = ""
    deadline: float = 0.0
    log: object = None
    input_probe: object = None
    kind: str = "test"
    adapter: object = None
    build: object = None
    timeout: object = None
    known: bool = False
    scheduler: dict = field(default_factory=dict)
    measurements: dict | None = None
    formal: dict | None = None
    simulator_error: dict | None = None
    first_error_case: str | None = None

    @property
    def seed_name(self):
        return "unseeded" if self.seed is None else str(self.seed)

    @property
    def label(self):
        return f"{self.test}/build" if self.kind == "build" else f"{self.test}/{self.seed_name}/attempt-{self.attempt}"


def follow_see(message, out):
    """A runner's message that names a file with "see <file>", with the first line of that file about an error."""
    found = re.search(r"\bsee (\S+)", message or "")
    if not found or not Path(out).is_dir():
        return message
    for path in sorted(Path(out).rglob(Path(found.group(1)).name)):
        line = first_line(read_log(path), r"(?i)error") if path.is_file() else ""
        if line:
            return f"{message}; {line.strip()}"
    return message


@dataclass
class Options:
    out: object = None
    jobs: int = 1
    root: object = None
    items: list = field(default_factory=list)
    tests: list = field(default_factory=list)
    tags: list = field(default_factory=list)
    priority: object = None
    random_seeds: bool = False
    master_seed: object = None
    wave_rerun: bool = False
    allow_known: bool = False
    allow_skipped: bool = False
    provenance: dict | None = None
    coverage: bool = False
    unr_review: Path | None = None
    replay: "Replay | None" = None
    until_goals: bool = False
    backend: str = "local"
    shard: tuple[int, int] | None = None


def is_selected(item, test, merged, options, shared):
    if options.priority is not None and not (item.get("priority") and item["priority"] <= options.priority):
        return False
    if not (options.items or options.tests or options.tags):
        return True
    selected_ids = {i.casefold() for i in options.items}
    return (any(item_id.casefold() in selected_ids for item_id in shared.get(test["name"], (item["id"],)))
            or test["name"].casefold() in {t.casefold() for t in options.tests}
            or bool(set(merged.get("tags", [])) & set(options.tags)))


def error_source(row):
    seed = "" if row["seed"] is None else f" seed {row['seed']}"
    return f"{row['test']}{seed} attempt {row['attempt']}"


def initial_jobs(model, shared, options, master, omitted, exploration=None):
    """Expand primary attempts once, before a machine takes its share or assigns attempt numbers."""
    runs = []
    for i, item in enumerate(model["item"]):
        for j, test in enumerate(item.get("test", [])):
            merged = effective(test, model["defaults"])
            replay = options.replay
            if not is_selected(item, test, merged, options, shared):
                omitted.append((item["id"], test["name"]))
                continue
            if replay:
                seeds = list(replay.candidates.get((item["id"], test["name"]), {}))
            elif exploration and isinstance(merged.get("seeds"), int):
                seeds = exploration.seeds(test["name"], merged["seeds"])
            elif options.random_seeds and isinstance(merged.get("seeds"), int):
                seeds = [derive_seed(master, test["name"], k) for k in range(merged["seeds"])]
            else:
                seeds = seed_list(test, model["defaults"])
            if not seeds:
                omitted.append((item["id"], test["name"]))
                continue
            priority = item.get("priority", 10**9)
            for seed in seeds:
                runs.append((item["id"], test["name"], seed, merged, (priority, i, j), merged.get("cpus", 1)))
    runs.sort(key=lambda job: job[4])
    return runs


def allocation(jobs, index, count):
    """Take every count-th scheduled test and seed. Build and diagnostic jobs stay local."""
    mine = jobs[index - 1::count]
    record = {"index": index, "count": count, "total": len(jobs),
              "jobs": [{"item": item, "test": name, "seed": seed} for item, name, seed, *_ in mine]}
    return mine, record


def partition_record(model, metadata):
    """Calculate the assignment again. A saved list alone cannot authorize extra attempts."""
    shard = metadata["shard"]
    if (not isinstance(shard, dict) or "replay" in metadata or "exploration" in metadata
            or any(type(shard.get(key)) is not int for key in ("index", "count", "total"))
            or not 1 <= shard["index"] <= shard["count"] <= 1000000):
        raise ValueError("invalid shard index or count")
    selected = metadata["selection"]
    opts = Options(items=selected["items"], tests=selected["tests"], tags=selected["tags"], priority=selected["priority"],
                   random_seeds=selected["random_seeds"])
    if opts.random_seeds and type(metadata.get("master_seed")) is not int:
        raise ValueError("the shard needs a saved master seed")
    omitted = []
    jobs = initial_jobs(model, consumers(model), opts, metadata.get("master_seed"), omitted)
    mine, expected = allocation(jobs, shard["index"], shard["count"])
    if (not jobs or len(omitted) != selected["not_selected"]
            or json.dumps(expected, sort_keys=True) != json.dumps(shard, sort_keys=True)):
        raise ValueError("the saved shard jobs do not match the selection")
    return jobs, mine


def incomplete_items(jobs, mine, shared):
    assigned = {(item, name, seed) for item, name, seed, *_ in mine}
    return {user for item, name, seed, *_ in jobs if (item, name, seed) not in assigned
            for user in shared.get(name, (item,))}


class Regression:
    def __init__(self, plan, settings, options, out=print):
        self.plan, self.settings, self.options, self.say = plan, settings, options, out
        self.model = plan.model
        self.shared = consumers(self.model)
        self.root = Path(options.root or plan.path.resolve().parent).resolve()
        self.paths = settings.paths
        self.grace = v.seconds(settings.get("run.grace", GRACE))
        self.log_limit = settings.get("run.log_limit", LOG_LIMIT)
        self.master = options.master_seed
        if options.random_seeds and self.master is None:
            self.master = random.SystemRandom().randrange(2**32)
        self.exploration = Exploration(self.model["coverage"], self.master) if options.until_goals else None
        self.id = uuid.uuid4().hex[:12]
        self.records, self.unselected = [], []
        self.shard, self.incomplete = None, set()
        self.progress_counts = Counter()
        self.interrupted = self.cleanup_failed = False
        self.started = self.ended = None
        self.attempts = {}
        self.builds = {b["name"].casefold(): b for b in self.model["build"] if "name" in b}
        self.adapters, self.p10 = {}, {}
        self.coverage = None
        self.functional_coverage = None
        self.code_coverage = None
        self.kirimasim_files = None
        self.functional_goals = functional_coverage.requirements_for(self.model) if options.coverage else {}
        self.design_fingerprints = {}
        self.experiment_notes = []
        self.slurm = None

    def adapter(self, simulator):
        if simulator not in self.adapters:
            self.adapters[simulator] = adapter_for(simulator, self.settings, self.root)
        return self.adapters[simulator]

    def has_p10(self, adapter):
        if adapter.command not in self.p10:
            self.p10[adapter.command] = adapter.has_p10_m1()
        return self.p10[adapter.command]

    def build_directory(self, build):
        return self.options.out / "builds" / build["name"]

    @property
    def partial(self):
        return bool(self.unselected or self.incomplete) or self.options.replay is not None or self.options.shard is not None

    # Jobs ------------------------------------------------------------------------------------------

    def check_exploration(self):
        """Check the initial schedule and selection before allocating seeds or creating output."""
        count = 0
        applicable_goals = False
        targeted = {i["id"] for i in self.model["item"] if i.get("coverage", {}).get("goals")}
        code_builds = {goal["build"] for goal in self.model["coverage"].get("code", [])}
        for _, _, item, test in tests(self.model):
            merged = effective(test, self.model["defaults"])
            if not is_selected(item, test, merged, self.options, self.shared):
                continue
            if isinstance(merged.get("seeds"), int):
                count += merged["seeds"]
            spec_build = merged.get("build", "").casefold()
            native = merged.get("code_coverage", {}).get("builds", [])
            build = self.builds.get(spec_build, {}).get("name")
            if (targeted.intersection(self.shared.get(test["name"], (item["id"],))) or build in code_builds
                    or code_builds.intersection(native)):
                applicable_goals = True
        if not count:
            raise ValueError("--until-goals needs at least one selected test with a seed count")
        if not applicable_goals:
            raise ValueError("--until-goals needs a required coverage goal for the selected tests")
        if count > self.exploration.limits["seeds"]:
            raise ValueError(f"the initial round needs {count} random seeds, more than coverage.explore_seeds")

    def runs(self):
        self.unselected.clear()
        jobs = initial_jobs(self.model, self.shared, self.options, self.master, self.unselected, self.exploration)
        if self.options.shard is not None:
            mine, self.shard = allocation(jobs, *self.options.shard)
            self.incomplete = incomplete_items(jobs, mine, self.shared)
            jobs = mine
        return [self.new_run(*job) for job in jobs]

    def new_run(self, item, test, seed, spec, order, cpus, wave=False):
        key = (test, seed)
        self.attempts[key] = self.attempts.get(key, 0) + 1
        return Run(item, test, seed, self.attempts[key], spec, order, cpus, wave)

    def fill(self, text, **names):
        return v.fill(text, {**self.paths, **{k: str(x) for k, x in names.items()}})

    def words(self, template, **names):
        return [self.fill(word, **names) for word in shlex.split(template)]

    def measured_goals(self, run):
        """The code goals of the build of a run that has to measure coverage, or None when no goal needs its coverage."""
        if not self.options.coverage:
            return None
        goals = [goal for goal in self.model.get("coverage", {}).get("code", []) if goal["build"] == run.build["name"]]
        items = self.shared.get(run.test, (run.item,))
        return goals if goals or any(item in self.functional_goals for item in items) else None

    def prepare(self, run):
        """The command, the settings files and the parameters of a run; or its class if it cannot start."""
        spec = run.spec
        if "skip" in spec:
            return "not run", f"skipped: {spec['skip']}"
        if "build" in spec:
            build = self.builds.get(spec["build"].casefold())
            run.build, run.adapter = build, self.adapter(build["simulator"]) if build else None
            if run.adapter is None:
                return "error", f"no adapter: {build['simulator'] if build else spec['build']} has no adapter yet"
            if run.adapter.name == "kirimasim":
                found = self.has_p10(run.adapter)
                if found is None:
                    return "error", f"simulator not found: {run.adapter.command}"
                if not found:
                    return "error", "kirimasim without P10 M1: --result and --fail-on-error are not accepted"
        replay = self.options.replay
        hashes = (replay.candidates[run.item, run.test][run.seed] or {}) if replay else {}
        for kind, path in sorted(spec.get("inputs", {}).items()):
            source = self.root / self.fill(path)
            if not source.is_file():
                run.first_error = f"the settings file {kind} ({self.fill(path)}) does not exist"
                return "error", "settings file missing"
            checksum = sha256(source)
            if kind in hashes and checksum != hashes[kind]:
                run.first_error = f"the settings file {kind} does not match the saved SHA-256"
                return "error", "settings file changed since replay preflight"
            run.inputs[kind] = {"path": self.fill(path), "sha256": checksum, "file": source}
        run.params = dict(spec.get("params", {}))
        run.directory = self.options.out / "runs" / run.test / run.seed_name / f"attempt-{run.attempt}"
        run.timeout = v.seconds(spec["timeout"]) if "timeout" in spec else None
        if run.adapter is not None:
            command = run.adapter.run_command(run, run.build, self.build_directory(run.build), self.root, self.fill,
                                              self.measured_goals(run))
        else:
            script = self.root / self.fill(spec["script"])
            if "interpreter" in spec:
                command = self.words(spec["interpreter"]) + [str(script)]
            elif script.suffix == ".py":
                command = [sys.executable, str(script)]
            else:
                command = [str(script)]
            command += [self.fill(arg) for arg in spec.get("args", [])]
            if "out_arg" in spec:
                command += [spec["out_arg"], str(run.directory / "out")]
            if "timeout_arg" in spec and "command_timeout" in spec:
                command += [spec["timeout_arg"], str(v.seconds(spec["command_timeout"]))]
        if run.seed is not None and "seed_arg" in spec and not (run.adapter and run.adapter.name == "kirimasim"):
            command += self.words(spec["seed_arg"], seed=run.seed)
        for name, value in sorted(run.params.items()):
            if "param_arg" in spec:
                value = ("1" if value else "0") if isinstance(value, bool) else value
                command += self.words(spec["param_arg"], name=name, value=value)
        for kind, found in sorted(run.inputs.items()):
            if kind not in spec.get("input_copy", {}) and "input_arg" in spec:
                command += self.words(spec["input_arg"], name=kind, path=found["file"])
        if run.wave and "wave_arg" in spec:
            command += [self.fill(arg) for arg in spec["wave_arg"]]
        run.command = command
        return None

    # Running ---------------------------------------------------------------------------------------

    def job_environment(self, run):
        env = {key: self.fill(value) for key, value in run.spec.get("env", {}).items()}
        path = [str((self.root / self.fill(entry)).resolve()) for entry in run.spec.get("path", [])]
        return env, path

    def job_mark(self, run):
        return f"{self.id}.{run.test}.{run.seed_name}.{run.attempt}"

    def job_cwd(self, run):
        if run.kind == "build":
            return self.root
        if run.adapter is not None:
            return run.directory
        return self.root / self.fill(run.spec["cwd"]) if "cwd" in run.spec else self.root

    def start(self, run):
        run.directory.mkdir(parents=True, exist_ok=False)
        for kind, name in run.spec.get("input_copy", {}).items():
            if kind in run.inputs:
                shutil.copyfile(run.inputs[kind]["file"], run.directory / name)
        env, path = self.job_environment(run)
        run.mark = self.job_mark(run)
        env = {**os.environ, **env, MARK: run.mark}
        if path:
            env["PATH"] = os.pathsep.join([*path, env.get("PATH", "")])
        run.log = open_log(run.directory)
        run.start = now()
        run.deadline = time.monotonic() + (run.timeout if run.timeout is not None else 10**9)
        try:
            run.process, run.input_probe = launch(run.command, self.job_cwd(run), env, run.log)
        except OSError as error:
            run.end = now()
            run.first_error = str(error)
            with run.log:
                run.log.write((run.first_error + "\n").encode("utf-8", errors="replace"))
            self.classify_finished(run, "error", "launch error")
            return False
        return True

    def stop(self, run):
        if not end_job(run.process, run.mark, self.grace, log=run.log, probe=run.input_probe):
            self.cleanup_failed = True
            run.reason = (run.reason + "; " if run.reason else "") + "cleanup error: a process of the job is left"

    def finish(self, run, klass=None, reason=""):
        run.log.close()
        run.end = now()
        run.exit_code = run.process.returncode
        if klass is None and job_left(run.process, run.mark, run.log, run.input_probe):
            self.stop(run)
        if run.input_probe is not None:
            run.input_probe.close()
        self.classify_finished(run, klass, reason)

    def classify_finished(self, run, klass=None, reason=""):
        if klass is None:
            log = run.directory / "output.log"
            if run.kind == "build":
                run.klass, run.reason, run.first_error = run.adapter.classify_build(run.exit_code, log)
            elif run.adapter is not None:
                run.klass, run.reason, run.first_error = run.adapter.classify(run, log, False)
            else:
                junit = run.directory / "out" / run.spec["junit"] if "junit" in run.spec else None
                run.klass, run.reason, run.first_error = judge(
                    run.exit_code, log, run.spec.get("pass", {}), junit, run.spec.get("junit_skipped") == "allow",
                    first_error_pattern=run.spec.get("first_error_pattern"),
                    error_codes=run.spec.get("error_exit_codes", ()),
                    build_codes=run.spec.get("build_exit_codes", ()))
                run.first_error = follow_see(run.first_error, run.directory / "out")
                if "measurements" in run.spec:
                    run.measurements = measurements.collect(run.directory, self.options.out, run.spec["measurements"])
                    if run.klass == "pass" and (measurement_verdict := measurements.verdict(run.measurements)):
                        run.klass, run.reason, run.first_error = measurement_verdict
                if "formal" in run.spec:
                    run.formal = formal.collect(run.directory, self.options.out, run.spec["formal"])
                    if run.klass == "pass" and (formal_verdict := formal.verdict(run.formal)):
                        run.klass, run.reason, run.first_error = formal_verdict
        else:
            run.klass, run.reason = klass, reason
        if run.klass == "fail" and "known_issue" in run.spec:
            pattern = run.spec.get("known_error")
            run.known = pattern is None or re.search(pattern, run.first_error or "") is not None
        if run.kind == "test" and run.klass in ("fail", "error", "timeout") and not first_errors.by_evidence(run.reason):
            run.simulator_error = first_errors.simulator_error(run.directory, self.root)
            if "junit" in run.spec:
                run.first_error_case = first_errors.junit_case(run.directory / "out" / run.spec["junit"], run.first_error)
        self.record(run)

    def record(self, run):
        self.records.append(run)
        row = {"kind": run.kind, "item": run.item, "test": run.test, "seed": run.seed, "attempt": run.attempt,
               "command": run.command, "class": run.klass, "reason": run.reason, "exit_code": run.exit_code,
               "first_error": run.first_error, "start": stamp(run.start), "end": stamp(run.end),
               "directory": str(run.directory.relative_to(self.options.out)) if run.directory else None,
               "wave": run.wave, "known": run.known, "known_issue": run.spec.get("known_issue") if run.known else None,
               "params": run.params,
               "inputs": {kind: {"path": found["path"], "sha256": found["sha256"]}
                          for kind, found in run.inputs.items()}}
        if run.scheduler:
            row["scheduler"] = run.scheduler
        if run.kind == "test" and run.directory and run.klass in ("fail", "error", "timeout"):
            row.update(simulator_error=run.simulator_error, first_error_case=run.first_error_case)
        if run.measurements is not None:
            row["measurements"] = run.measurements
        if run.formal is not None:
            row["formal"] = run.formal
        if run.wave and run.directory:
            waveform = run.directory / "wave.vcd"
            if f"--wave={waveform}" in run.command and waveform.is_file():
                row["waveform"] = waveform.relative_to(self.options.out).as_posix()
        if "experiment" in run.spec and run.start is not None and run.directory is not None:
            try:
                row.update(experiment.read_runner_identity(run, self.options.out))
            except (OSError, RuntimeError, ValueError) as error:
                detail = error.strerror if isinstance(error, OSError) else str(error)
                row["experiment_error"] = detail
                self.experiment_notes.append((run.label, detail))
        with open(self.options.out / "results.jsonl", "a", encoding="utf-8") as handle:
            handle.write(json.dumps({"schema": "kirimasim-regress.results/1", **row}, ensure_ascii=False) + "\n")
        counts = self.progress_counts
        counts[run.klass] += 1
        elapsed = int(time.monotonic() - self.clock)
        detail = f": {run.first_error or run.reason}" if run.klass != "pass" else ""
        self.say(f"[{len(self.records):4}/{self.total}  pass {counts['pass']}  fail {counts['fail']}  "
                 f"error {counts['error']}  timeout {counts['timeout']} | running {len(self.running)} | "
                 f"{elapsed // 3600:02}:{elapsed // 60 % 60:02}:{elapsed % 60:02}] {run.klass} {run.label}{detail}")

    def interrupt(self, signum, frame):
        self.interrupted = True

    def read_design_fingerprints(self, builds):
        found = {}
        for name in sorted(builds):
            build = self.builds.get(name.casefold(), {})
            if build.get("design_inputs"):
                try:
                    found[build["name"]] = experiment.design_fingerprint(build["design_inputs"], self.root, self.fill)
                except ValueError as error:
                    self.experiment_notes.append((name, str(error)))
        return found

    def prepare_pending(self, runs):
        pending = deque()
        for run in runs:
            found = self.prepare(run)
            if found:
                run.klass, run.reason = found
                self.record(run)
            else:
                pending.append(run)
        return pending

    def save_coverage(self):
        (self.options.out / "coverage").mkdir()
        for file, evidence in ((log_coverage.FILE, self.coverage), (functional_coverage.FILE, self.functional_coverage),
                               (code_coverage.FILE, self.code_coverage)):
            if evidence is not None:
                evidence["interrupted"] = self.interrupted
                # The long lists of counts beside point_sets would take a line for each number.
                form = {"separators": (",", ":")} if "point_sets" in evidence else {"indent": 2}
                write_atomic(self.options.out / file, json.dumps(evidence, ensure_ascii=False, **form) + "\n")

    def collect_coverage(self, simulators):
        options = self.options
        self.coverage = log_coverage.collect(self.model, self.records, options.out, simulators,
                                             self.partial, self.interrupted)
        functional_goals = self.functional_goals
        code_goals = self.model.get("coverage", {}).get("code")
        merge_tool = self.settings.get("simulator.verilator.coverage_command", "verilator_coverage")
        # Kept between the rounds of an exploration, so that a file of kirimasim is read once.
        self.kirimasim_files = self.kirimasim_files or kirimasim_coverage.Files(
            bool(functional_goals), bool(code_goals), simulators.get("kirimasim"))
        if functional_goals:
            self.functional_coverage = functional_coverage.collect(
                self.model, functional_goals, self.records, options.out, self.partial, self.interrupted, merge_tool,
                self.kirimasim_files)
        if code_goals:
            self.code_coverage = code_coverage.collect(
                self.model, self.records, options.out, self.partial, self.interrupted, merge_tool, self.kirimasim_files,
                review_root=options.unr_review)

    def explore(self, templates, simulators):
        count = sum(run.spec["seeds"] for run in templates.values())
        while True:
            self.collect_coverage(simulators)
            elapsed = time.monotonic() - self.clock
            reached = self.exploration.finish_round(elapsed, self.coverage, self.functional_coverage, self.code_coverage)
            if self.interrupted or self.cleanup_failed:
                self.exploration.stop = "interrupted" if self.interrupted else "cleanup error"
            elif reached:
                self.exploration.stop = "goals reached"
            else:
                self.exploration.stop = self.exploration.next_limit(elapsed, count)
            if self.exploration.stop is not None:
                return
            runs = []
            for template in templates.values():
                for seed in self.exploration.seeds(template.test, template.spec["seeds"]):
                    runs.append(self.new_run(template.item, template.test, seed, template.spec, template.order,
                                             template.cpus))
            self.exploration.start_round(runs)
            self.total += len(runs)
            self.loop(self.prepare_pending(runs))

    def execute(self):
        """Run the regression and write its files; return the regression's exit code."""
        options = self.options
        options.out.mkdir(parents=True)
        if options.backend == "slurm":
            self.slurm = SlurmPool(self)
        self.started, self.clock, self.running = now(), time.monotonic(), []
        initial = self.runs()
        if self.shard:
            self.runner_hashes = {}
            for script in sorted({run.spec["script"] for run in initial if "script" in run.spec}):
                path = self.root / self.fill(script)
                if path.is_file():
                    try:
                        self.runner_hashes[script] = sha256(path)
                    except OSError:
                        pass  # Record the runner's own error and leave this shard ineligible for merging.
            (options.out / "results.jsonl").touch()
        self.total = len(initial)
        selected_builds = {run.spec["build"] for run in initial if "build" in run.spec}
        if self.exploration:
            self.exploration.start_round(initial)
        write_atomic(options.out / "plan.json", to_json(self.model))
        self.write_regression(finished=False)
        pending = self.prepare_pending(initial)
        builds = {}
        for run in pending:
            if run.adapter is not None and run.adapter.needs_build:
                builds.setdefault(run.build["name"], (run.adapter, run.build))
        build_runs = deque()
        for name, (adapter, build) in builds.items():
            job = Run("build", name, None, 1, {}, (0, 0, 0), kind="build", adapter=adapter, build=build)
            job.directory = self.build_directory(build)
            job.command = adapter.build_command(build, job.directory, self.root, self.fill)
            build_runs.append(job)
        self.total += len(build_runs)
        previous = {sig: signal.signal(sig, self.interrupt) for sig in (signal.SIGINT, signal.SIGTERM)}
        try:
            starting_designs = self.read_design_fingerprints(selected_builds)
            self.loop(build_runs)
            done = {r.test: r for r in self.records if r.kind == "build"}
            for run in list(pending):
                job = done.get(run.build["name"]) if run.adapter is not None and run.adapter.needs_build else None
                if job is not None and job.klass != "pass":
                    pending.remove(run)
                    run.klass = "fail" if job.klass == "fail" else ("not run" if job.klass == "not run" else "error")
                    run.reason = job.reason if job.reason.startswith("build") else f"build {job.reason}".strip()
                    run.first_error = job.first_error
                    self.record(run)
            templates = ({run.test: run for run in pending if isinstance(run.spec.get("seeds"), int)}
                         if self.exploration else {})
            self.loop(pending)
            self.ended = now()
            simulators = {name: adapter.version() for name, adapter in self.adapters.items() if adapter}
            if self.exploration:
                self.explore(templates, simulators)
                self.ended = now()
            final_designs = self.read_design_fingerprints(starting_designs)
            for name, checksum in final_designs.items():
                if checksum == starting_designs[name]:
                    self.design_fingerprints[name] = checksum
                else:
                    self.experiment_notes.append((name, "design inputs changed during the regression"))
            if options.coverage:
                if not self.exploration:
                    self.collect_coverage(simulators)
                self.save_coverage()
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
        self.write_regression(finished=not self.interrupted and not self.cleanup_failed, simulators=simulators)
        self.write_summary()
        self.write_junit()
        if self.interrupted:
            return 130
        return self.status()

    def status(self):
        return int(bool(self.blocking() or self.cleanup_failed
                        or (not self.shard and (self.coverage_failures() or code_coverage.has_blocking_goal(self.code_coverage)))))

    def blocking(self):
        """The runs that keep the exit code from 0: those that did not pass, less what --allow-* lets through."""
        return [r for r in self.latest() if r.klass != "pass"
                and not (r.known and self.options.allow_known)
                and not (r.reason.startswith("skipped") and self.options.allow_skipped)]

    def queue_diagnostic(self, run, pending):
        if (self.options.wave_rerun and run.kind == "test" and not run.wave
            and run.klass in ("fail", "error", "timeout") and not (self.interrupted or self.cleanup_failed)):
            again = self.new_run(run.item, run.test, run.seed, run.spec, run.order, run.cpus, wave=True)
            if not self.prepare(again):
                pending.appendleft(again)
                self.total += 1

    def loop(self, pending):
        if self.slurm:
            self.slurm.run(pending)
            return
        free = self.options.jobs
        while pending or self.running:
            while pending and not self.interrupted and not self.cleanup_failed and pending[0].cpus <= free:
                run = pending.popleft()
                if not self.start(run):
                    self.queue_diagnostic(run, pending)
                    continue
                self.running.append(run)
                free -= run.cpus
            for run in list(self.running):
                ended, klass, reason = run.process.poll() is not None, None, ""
                if not ended and time.monotonic() >= run.deadline:
                    self.stop(run)
                    ended, klass, reason = True, "timeout", f"time limit {run.spec['timeout']}"
                elif not ended and (run.directory / "output.log").stat().st_size > self.log_limit:
                    self.stop(run)
                    ended, klass, reason = True, "error", "log limit"
                if ended:
                    self.running.remove(run)
                    free += run.cpus
                    self.finish(run, klass, reason)
                    self.queue_diagnostic(run, pending)
            if self.interrupted or self.cleanup_failed:
                for run in list(self.running):
                    self.stop(run)
                    self.running.remove(run)
                    self.finish(run, "not run", "interrupted" if self.interrupted else "cleanup error")
                while pending:
                    run = pending.popleft()
                    run.klass, run.reason = "not run", "interrupted" if self.interrupted else "cleanup error"
                    self.record(run)
                return
            time.sleep(0.05)

    # Outputs ---------------------------------------------------------------------------------------

    def latest(self):
        """The runs that judge the regression: every first attempt; a diagnostic rerun never replaces it."""
        return [r for r in self.records if not r.wave and r.kind == "test"]

    def write_regression(self, finished, simulators=None):
        settings = {key: {"value": value, "from": source} for key, (value, source) in self.settings.values.items()}
        record = {"schema": "kirimasim-regress.regression/1", "tool": __version__,
                  "python": platform.python_version(), "system": f"{platform.system()} {platform.release()}",
                  "plan": {"file": str(self.plan.path), "sha256": self.plan.file_sha256,
                           "digest": digest(self.model)},
                  "selection": {"items": self.options.items, "tests": self.options.tests, "tags": self.options.tags,
                                "priority": self.options.priority, "not_selected": len(self.unselected),
                                "random_seeds": self.options.random_seeds},
                  "jobs": self.options.jobs, "settings": settings,
                  "places": place_names.places(self.root, self.options.out),
                  "simulators": simulators or {},
                  "environment": {name: os.environ.get(name) for name in self.settings.get("run.record_env", [])},
                  "master_seed": self.master, "start": stamp(self.started), "end": stamp(self.ended),
                  "finished": finished, "interrupted": self.interrupted, "cleanup_error": self.cleanup_failed}
        if self.shard:
            record["shard"] = self.shard
            record["runner_hashes"] = self.runner_hashes
            fields = ("coverage", "wave_rerun", "allow_known", "allow_skipped")
            record["shard_options"] = {key: getattr(self.options, key) for key in fields}
        if self.plan.mapping_sha256:
            record["plan"]["mapping_sha256"] = self.plan.mapping_sha256
        if self.options.provenance:
            record["provenance"] = self.options.provenance
        if self.slurm:
            record["backend"] = "slurm"
        if self.options.replay is not None:
            record["replay"] = self.options.replay.record()
        if self.exploration:
            record["exploration"] = self.exploration.record()
        if self.design_fingerprints:
            record["design_fingerprints"] = self.design_fingerprints
        if self.experiment_notes:
            record["experiment_notes"] = [{"source": source, "message": message} for source, message in self.experiment_notes]
        if self.options.coverage:
            record["log_coverage"] = True
        if self.functional_coverage is not None:
            record["functional_coverage"] = True
        if self.code_coverage is not None:
            record["code_coverage"] = True
        write_atomic(self.options.out / "regression.json", json.dumps(record, indent=2, ensure_ascii=False) + "\n")

    def coverage_failures(self):
        return (log_coverage.blocked_items(self.coverage) | log_coverage.blocked_items(self.functional_coverage)
                | code_coverage.blocked_items(self.code_coverage))

    def item_verdicts(self):
        """The verdict of each item, in the words of the Excel report."""
        verdicts, unselected = {}, set(self.unselected)
        unmet = self.coverage_failures()
        borrowed = defaultdict(set)
        for borrower, key in references(self.model):
            borrowed[borrower].add(key)
        by_item = defaultdict(list)
        for run in self.latest():
            for item_id in self.shared.get(run.test, (run.item,)):
                by_item[item_id].append(run)
        for item in self.model["item"]:
            runs = by_item[item["id"]]
            if not runs:
                names = borrowed[item["id"]] | {(item["id"], test["name"]) for test in item.get("test", [])}
                verdicts[item["id"]] = "not selected" if names and names <= unselected else "not run"
            else:
                found = [k for k in ORDER if any(r.klass == k for r in runs)]
                coverage_verdict = "not run" if item["id"] in self.incomplete else "pass"
                if not self.shard and item["id"] in unmet:
                    coverage_verdict = "fail"
                verdicts[item["id"]] = found[0] if found else coverage_verdict
        return verdicts

    def write_summary(self):
        counts = {k: sum(1 for r in self.latest() if r.klass == k) for k in ("pass",) + ORDER}
        lines = [f"# Regression of {self.model['plan'].get('name', self.plan.path.name)}", ""]
        if self.interrupted:
            lines += ["The regression was interrupted; the results below are those of the runs that ended.", ""]
        if self.shard:
            part = self.shard
            lines += [f"Partial regression, shard {part['index']}/{part['count']} — "
                      f"{len(part['jobs'])} of {part['total']} selected jobs. Judge coverage after merging.", ""]
        if self.unselected:
            lines += [f"This is a partial regression: {len(self.unselected)} tests were not selected.", ""]
        if self.options.replay is not None:
            replay = self.options.replay
            lines += [f"Replay of {len(replay.selected)} primary attempts from `{replay.source}`.",
                      f"Earlier results SHA-256 `{replay.results_sha256}`.", ""]
            for entry in replay.selected:
                seed = "unseeded" if entry["seed"] is None else entry["seed"]
                proof = "settings hashes checked" if entry["settings_verified"] else "settings proof incomplete"
                lines.append(f"- {entry['item']} / {entry['test']} / {seed} — {proof}")
            lines.append("")
        if self.exploration:
            count = len(self.exploration.rounds)
            lines += [f"Seed exploration stopped after {count} rounds and {self.exploration.seeds_scheduled} "
                      f"scheduled random seeds ({self.exploration.stop}).", ""]
        if self.cleanup_failed:
            lines += ["A process of a job was left after its end: cleanup error.", ""]
        known = [r for r in self.latest() if r.known]
        if known:
            lines += [f"{len(known)} of the failures are known failures; they are counted apart and never as passes.",
                      ""]
        if self.coverage is None and any("coverage" in item for item in self.model["item"]):
            lines += ["Coverage was not collected, so the coverage goals were not checked.", ""]
        lines += ["| Class | Runs |", "| --- | --- |"] + [f"| {k} | {n} |" for k, n in counts.items()]
        lines += ["", "| Item | Verdict |", "| --- | --- |"]
        lines += [f"| {item} | {verdict} |" for item, verdict in self.item_verdicts().items()]
        if self.shared:
            omitted = set(self.unselected)
            lines += ["", "## Shared tests", ""]
            for borrower, (owner, name) in references(self.model):
                lines.append(f"- {borrower} uses {owner} / {name}")
            for item in self.model["item"]:
                missing = [name for owner, name in omitted if item["id"] in self.shared.get(name, (owner,))]
                lines.extend(f"- {item['id']}: {name} (not selected)" for name in sorted(missing))
        failures = [r for r in self.records if r.klass != "pass"]
        explained = None  # where the names of the paths are explained, above the first of them
        if failures:
            lines += ["", "## Runs that did not pass", ""]
            if any(r.command for r in failures):
                lines += [f"To repeat them in a new directory: `kirimasim-regress run --rerun {self.options.out} "
                          f"--root {self.root} --out <new directory>`, with `--test <test>` for one test. The commands "
                          "below can write over the evidence of this regression."]
            explained = len(lines)
            for r in failures:
                known = f" known failure ({r.spec.get('known_issue')})" if r.known else ""
                lines.append(f"- {r.klass}{known} {r.label} ({r.item}): {r.first_error or r.reason}")
                added = first_errors.addition(r.first_error, r.simulator_error)
                if added:
                    lines.append(f"  Simulator: {added}")
                if r.command:
                    lines.append(f"  `{shlex.join(r.command)}`")
        if self.coverage is not None:
            counts_ = log_coverage.goal_counts(self.coverage)
            lines += ["", "## Named goals from logs", "",
                      f"{sum(counts_.values())} required goals. {counts_['reached']} reached, "
                      f"{counts_['not reached']} not reached, {counts_['not measured']} not measured.", ""]
            for goal in self.coverage["goals"]:
                if goal["status"] != "reached":
                    scope = " / ".join(str(goal[key]) for key in ("configuration", "test", "seed")
                                       if goal[key] is not None)
                    suffix = f" ({scope})" if scope else ""
                    lines.append(f"- {goal['item']} / {goal['goal']}{suffix} — "
                                 f"{goal['status']}, {goal['counted']} of {goal['required']} hits")
            for _, row, error in log_coverage.errors(self.coverage):
                lines.append(f"- {error_source(row)} — {error}")
            lines += ["", f"[Saved log coverage]({log_coverage.FILE})"]
        if self.functional_coverage is not None:
            evidence = self.functional_coverage
            counts_ = log_coverage.goal_counts(evidence)
            lines += ["", "## Functional coverage", "",
                      f"{counts_['reached']} reached, {counts_['not reached']} not reached, "
                      f"{counts_['not measured']} not measured.", ""]
            for goal in evidence["goals"]:
                if goal["status"] != "reached":
                    scope = " / ".join(str(goal[key]) for key in ("item", "configuration", "test", "seed")
                                       if goal[key] is not None)
                    score = goal["counted"]
                    score_text = "no measurement" if score is None else (
                        f"{score}/{goal['total']} bins" if goal["selector"] == "group" else f"{score} hits")
                    lines.append(f"- {scope} / {goal['goal']} — {goal['status']}, {score_text}")
            for measurement in evidence["measurements"]:
                for text in filter(None, (measurement["error"], *measurement.get("notes", []))):
                    lines.append(f"- {measurement['item']} / {measurement['configuration']} — {text}")
            for _, measurement, point in functional_coverage.missed_points(evidence):
                name = ""
                if "bin_name" in point:
                    literal = html.escape(point["bin_name"], quote=False)
                    name = " (" + re.sub(r"([\\`*_\[\]])", r"\\\1", literal) + ")"
                needed = f" of {point['at_least']}" if point.get("at_least", 1) > 1 else ""
                lines.append(f"- {measurement['item']} / {measurement['configuration']} / "
                             f"{point['hierarchy']}{name} — {point['hits']}{needed} hits")
            for _, row, error in log_coverage.errors(evidence):
                lines.append(f"- {error_source(row)} — {error}")
            lines += ["", f"[Saved functional coverage]({functional_coverage.FILE})"]
        if self.code_coverage is not None:
            evidence = self.code_coverage
            lines += ["", "## RTL coverage", ""]
            lines.extend(code_coverage.summary_lines(evidence))
            if evidence["unselected_builds"]:
                lines.append(f"Unselected builds — {', '.join(evidence['unselected_builds'])}")
            for measurement in evidence["measurements"]:
                if measurement["error"]:
                    lines.append(f"- {measurement['build']} — {measurement['error']}")
            for _, row, error in log_coverage.errors(evidence):
                lines.append(f"- {error_source(row)} — {error}")
            lines += ["", f"[Saved RTL coverage]({code_coverage.FILE})"]
        if self.experiment_notes:
            lines += ["", "## Experiment evidence", ""]
            lines.extend(f"- {source} — {message}" for source, message in self.experiment_notes)
        names = self.place_names()
        lines = [names.put(line) for line in lines]
        if names.used:
            explained = len(lines) if explained is None else explained
            meanings = [f"`{name}` is {meaning}" for name, meaning in names.explained()]
            lines[explained:explained] = [""] * (lines[explained - 1] != "") + [f"Names of paths: {', '.join(meanings)}.", ""]
        write_atomic(self.options.out / "summary.md", "\n".join(lines) + "\n")

    def place_names(self):
        """The names that stand for paths in the files for people."""
        return place_names.PlaceNames(place_names.places(self.root, self.options.out), self.settings.paths)

    def write_junit(self):
        names = self.place_names()
        suite = ET.Element("testsuite", name=self.model["plan"].get("name", "plan"), tests=str(len(self.records)))
        written = Counter()
        for r in self.records:
            seconds = (r.end - r.start).total_seconds() if r.start and r.end else 0
            case = ET.SubElement(suite, "testcase", classname=r.item, name=r.label, time=f"{seconds:.3f}")
            element = {"fail": "failure", "timeout": "failure", "error": "error", "not run": "skipped"}.get(r.klass)
            message = r.reason or r.klass
            if r.known:
                message = f"known failure ({r.spec.get('known_issue')}): {message}"
                element = "skipped" if self.options.allow_known else "failure"
            if r.formal is not None:
                judged = [entry for entry in r.formal["observations"] if entry["rule"] is not None]
                if judged:
                    properties = ET.SubElement(case, "properties")
                    for entry in judged:
                        ET.SubElement(properties, "property", name=f"formal:{entry['name']}",
                                      value=f"{entry['verdict']}: {entry['status'] or 'missing'}")
            if element:
                child = ET.SubElement(case, element, message=names.put(message))
                child.text = names.put(r.first_error) or None
                written[element] += 1
        # The totals count the elements, so that a reader of the totals and a reader of the cases agree.
        for total, element in (("failures", "failure"), ("errors", "error"), ("skipped", "skipped")):
            suite.set(total, str(written[element]))
        ET.indent(suite)
        write_atomic(self.options.out / "junit.xml",
                     '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(suite, encoding="unicode") + "\n")

    def list_jobs(self):
        """The command of each selected run, for run --list; nothing is started or written."""
        lines = []
        self.options.out = self.options.out or Path("<out>")
        for run in self.runs():
            found = self.prepare(run)
            lines.append(f"{run.label}: " + (f"{found[0]} ({found[1]})" if found else shlex.join(run.command)))
        return lines
