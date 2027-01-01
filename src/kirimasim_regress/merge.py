# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Assemble saved, independently scheduled attempts without starting a simulator or runner."""

from collections import defaultdict
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import stat
from tempfile import TemporaryDirectory

from kirimasim_regress import config, history, part_files
from kirimasim_regress.plan.model import to_json
from kirimasim_regress.plan.read import Plan
from kirimasim_regress.run.regression import Options, Regression, Run, incomplete_items, partition_record, write_atomic


def copy_folder(parent, target):
    """Open each component relative to its parent, and refuse special files and symbolic links."""
    target.mkdir(parents=True, exist_ok=False)
    for name in sorted(os.listdir(parent)):
        mode = os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode
        if stat.S_ISDIR(mode):
            with part_files.opened(parent, name, folder=True) as child:
                copy_folder(child, target / name)
        elif stat.S_ISREG(mode):
            with part_files.opened(parent, name) as fd, os.fdopen(fd, "rb", closefd=False) as source:
                with (target / name).open("xb") as out:
                    shutil.copyfileobj(source, out)
        else:
            raise ValueError(f"{name}: expected a regular file or directory")


def copy_attempt(saved, directory, destination):
    # Files.results checked the canonical attempt path. A blocked attempt may have no files.
    if not directory:
        return
    with part_files.descend(saved.fd, Path(directory).parts) as source:
        copy_folder(source, destination / directory)


def confirm(meta, baseline):
    for key in ("selection", "master_seed", "tool", "shard_options", "environment"):
        if json.dumps(meta[key], sort_keys=True) != json.dumps(baseline[key], sort_keys=True):
            raise ValueError(f"shard mismatch in {key}")
    if meta["plan"]["digest"] != baseline["plan"]["digest"]:
        raise ValueError("shard plan digest mismatch")
    if meta["shard"]["count"] != baseline["shard"]["count"]:
        raise ValueError("incompatible shard count")
    if meta.get("provenance", {}).get("commit") != baseline.get("provenance", {}).get("commit"):
        raise ValueError("different source commits")


def add_versions(known, values, label):
    for name, value in values.items():
        if not isinstance(value, str) or not value or known.setdefault(name, value) != value:
            raise ValueError(f"{name}: incompatible {label}")


def check_settings(row, declared, seen):
    """Inputs are fixed by the defining test, across its seeds and any diagnostic reruns."""
    found = row.get("inputs", {})
    test = row["test"]
    if not isinstance(found, dict) or not found.keys() <= declared.keys():
        raise ValueError(f"{test}: invalid saved settings file names")
    # A skipped or blocked attempt can stop before the runner has read all its files.
    if row["start"] or row["class"] in ("pass", "fail", "timeout"):
        missing = declared.keys() - found.keys()
        if missing:
            raise ValueError(f"{test}: missing settings file hashes for {', '.join(sorted(missing))}")
    for name, record in found.items():
        checksum = record.get("sha256") if isinstance(record, dict) else None
        if not isinstance(checksum, str) or not re.fullmatch("[0-9a-f]{64}", checksum):
            raise ValueError(f"{test}: invalid saved settings file hash for {name}")
        key = (row["item"], test, name)
        if seen.setdefault(key, checksum) != checksum:
            raise ValueError(f"{test}: settings file {name} differs between attempts")


def timestamp(value):
    return datetime.fromisoformat(value) if value else None


def restore(row, root, spec=None, order=()):
    run = Run(row["item"], row["test"], row["seed"], row["attempt"], spec or {}, order,
              kind=row["kind"], wave=row["wave"])
    run.klass, run.known, run.reason = row["class"], row["known"], row["reason"]
    run.start, run.end = timestamp(row["start"]), timestamp(row["end"])
    run.directory = root / row["directory"] if row["directory"] else None
    run.command, run.first_error = row["command"], row["first_error"]
    if not all(isinstance(word, str) for word in run.command):
        raise ValueError("invalid recorded command")
    run.simulator_error, run.formal = row.get("simulator_error"), row.get("formal")
    return run


class Combination:
    """Validate the source set once and retain only information needed to produce the new regression."""

    def __init__(self, target):
        self.target = target
        self.sources = {}
        self.settings = {}
        self.baseline = None
        self.tools, self.designs = {}, {}
        self.attempts, self.builds = {}, defaultdict(list)
        self.scripts = {}
        self.inventory = None

    def include(self, path):
        with part_files.root_directory(path) as saved:
            snapshot = history.read_snapshot(path, saved=saved)
            meta = snapshot.metadata
            if ("shard" not in meta or meta.get("cleanup_error") or "merge" in meta
                    or (meta["finished"] and meta["interrupted"])):
                raise ValueError(f"{path.name}: requires a saved shard without cleanup errors")
            whole, mine = partition_record(snapshot.model, meta)
            index = meta["shard"]["index"]
            if index in self.sources:
                raise ValueError(f"duplicate shard {index}")
            if not self.baseline:
                self.baseline, self.model, self.whole = meta, snapshot.model, whole
            confirm(meta, self.baseline)
            add_versions(self.scripts, meta["runner_hashes"], "runner script")
            if any("script" in job[3] and job[3]["script"] not in meta["runner_hashes"] for job in mine):
                raise ValueError("missing runner fingerprint")
            if mine and self.inventory is not None and snapshot.simulators.keys() != self.inventory:
                raise ValueError("simulator inventory differs between nonempty shards")
            if mine:
                self.inventory = set(snapshot.simulators)
            add_versions(self.tools, snapshot.simulators, "simulator version")
            add_versions(self.designs, snapshot.design_fingerprints, "design fingerprint")
            if any(note["message"].startswith("design inputs changed") for note in meta.get("experiment_notes", [])):
                raise ValueError("design inputs changed during a shard")
            assigned = {job[:3]: job[3] for job in mine}
            if self.attempts.keys() & assigned:
                raise ValueError("overlapping attempt assignments")
            self.sources[index] = {"index": index, "finished": meta["finished"], "results_sha256": snapshot.results_sha256,
                                   "jobs": len(mine), "received": len(snapshot.primary), "runner": meta["system"],
                                   "start": meta["start"], "end": meta["end"]}
            builds = {job[3]["build"].casefold() for job in mine if "build" in job[3]}
            for row in snapshot.builds:
                if row["test"].casefold() not in builds:
                    raise ValueError("unassigned build in shard")
                copy_attempt(saved, row["directory"], self.target / "shards" / str(index))
                self.builds[row["test"]].append(dict(row, source_shard=index))
            for row in (*snapshot.primary.values(), *snapshot.diagnostics):
                key = history.attempt_identity(row)
                if key not in assigned:
                    raise ValueError("unassigned attempt in shard")
                check_settings(row, assigned[key].get("inputs", {}), self.settings)
                copy_attempt(saved, row["directory"], self.target)
                self.attempts.setdefault(key, []).append(dict(row, source_shard=index))

    def records(self, regression):
        # A build is local to a worker. Keep all build logs and one representative row per build.
        for name in sorted(self.builds):
            entries = self.builds[name]
            chosen = min(entries, key=lambda r: (r["class"] == "pass", r["source_shard"]))
            if chosen["directory"]:
                source = self.target / "shards" / str(chosen["source_shard"]) / chosen["directory"]
                shutil.copytree(source, self.target / chosen["directory"])
            regression.records.append(restore(chosen, self.target))
            yield chosen
        for item, test, seed, spec, order, _ in self.whole:
            for row in sorted(self.attempts.get((item, test, seed), []), key=lambda r: r["attempt"]):
                run = restore(row, self.target, spec, order)
                if "build" in spec:
                    run.build = regression.builds[spec["build"].casefold()]
                regression.records.append(run)
                yield row

    def finish(self):
        meta = self.baseline
        count = meta["shard"]["count"]
        missing = sorted(set(range(1, count + 1)) - self.sources.keys())
        unfinished = sorted(key for key, row in self.sources.items() if not row["finished"])
        if any(source["finished"] and source["end"] is None for source in self.sources.values()):
            raise ValueError("a finished shard needs its end time")
        policy = meta["shard_options"]
        if (set(policy) != {"coverage", "wave_rerun", "allow_skipped", "allow_known"}
            or not all(type(value) is bool for value in policy.values())):
            raise ValueError("invalid saved shard options")
        plan = Plan(self.target / "plan.json")
        plan.model = self.model
        selection = meta["selection"]
        options = Options(out=self.target, items=selection["items"], tests=selection["tests"], tags=selection["tags"],
                          priority=selection["priority"], random_seeds=selection["random_seeds"], master_seed=meta["master_seed"],
                          **policy)
        regression = Regression(plan, config.Settings(), options)
        regression.runs()
        present = [job for job in self.whole if job[:3] in self.attempts]
        regression.incomplete = incomplete_items(self.whole, present, regression.shared)
        regression.interrupted = bool(missing or unfinished)
        regression.master = meta["master_seed"]
        regression.started = min(timestamp(row["start"]) for row in self.sources.values())
        regression.ended = max((timestamp(row["end"]) for row in self.sources.values() if row["end"]), default=None)
        regression.design_fingerprints = self.designs
        (self.target / "plan.json").write_text(to_json(self.model), encoding="utf-8")
        with (self.target / "results.jsonl").open("x", encoding="utf-8") as stream:
            for row in self.records(regression):
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        if options.coverage:
            regression.collect_coverage(self.tools)
            regression.save_coverage()
        regression.write_regression(finished=not regression.interrupted, simulators=self.tools)
        record = self.target / "regression.json"
        saved = json.loads(record.read_bytes())
        if meta.get("provenance", {}).get("commit"):
            saved["provenance"] = {"commit": meta["provenance"]["commit"]}
        saved["environment"] = meta["environment"]
        saved["merge"] = {"count": count, "missing": missing, "unfinished": unfinished,
                          "runner_hashes": self.scripts, "selected": len(self.whole), "received": len(present),
                          "sources": [self.sources[key] for key in sorted(self.sources)]}
        write_atomic(record, json.dumps(saved, indent=2, ensure_ascii=False) + "\n")
        regression.write_summary()
        regression.write_junit()
        summary = self.target / "summary.md"
        info = [f"Combined {len(self.sources)} of {count} shards. Received {len(present)} of {len(self.whole)} primary attempts."]
        if missing or unfinished:
            info += [f"Missing shards {missing}. Unfinished shards {unfinished}.", "", "## Missing primary attempts", ""]
            info += [f"- {item} / {name} / {seed}" for item, name, seed, *_ in self.whole
                     if (item, name, seed) not in self.attempts]
        with summary.open("a", encoding="utf-8") as output:
            output.write("\n" + "\n".join(info) + "\n")
        return 1 if regression.interrupted else regression.status()


def combine(parts, out):
    """Stage the combined data beside its final name. Leave no regression behind on a failed check."""
    if not parts:
        raise ValueError("merge needs at least one shard")
    if os.path.lexists(out):
        raise ValueError(f"{out}: choose a new directory")
    out = out.parent.resolve() / out.name
    if any(out.is_relative_to(root.resolve()) for root in parts):
        raise ValueError("the output must be outside the input directories")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as work:
        staged = Path(work) / "combined"
        staged.mkdir()
        merger = Combination(staged)
        for part in parts:
            merger.include(part)
        status = merger.finish()
        if os.path.lexists(out):
            raise ValueError(f"{out}: another writer created the destination")
        staged.rename(out)
        return status
