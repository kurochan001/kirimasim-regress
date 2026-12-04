# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Slurm command transport for a single cluster with array accounting."""

from dataclasses import dataclass
import os
import re
import subprocess
from pathlib import Path


class SlurmError(RuntimeError):
    """The command failed or returned an output the transport cannot use."""


@dataclass(frozen=True)
class Array:
    script: Path
    workdir: Path
    output: Path
    length: int
    concurrency: int
    cpus: int
    minutes: int
    arguments: tuple[str, ...] = ()
    partition: str | None = None
    memory_mib: int | None = None
    licenses: str | None = None
    name: str | None = None

    def flags(self):
        if any(type(value) is not int or value < 1 for value in (self.length, self.concurrency, self.cpus, self.minutes)):
            raise ValueError("Slurm array size, concurrency, CPUs and time must be positive integers")
        if self.memory_mib is not None and (type(self.memory_mib) is not int or self.memory_mib < 1):
            raise ValueError("Slurm memory must be a positive number of MiB")
        if not all(path.is_absolute() for path in (self.script, self.workdir, self.output)):
            raise ValueError("Slurm script, working directory and output paths must be absolute")
        cap = min(self.length, self.concurrency)
        flags = ["--parsable", "--no-requeue", "--nodes=1", "--ntasks=1", f"--cpus-per-task={self.cpus}",
                 f"--array=0-{self.length - 1}%{cap}", f"--time={self.minutes}", f"--chdir={self.workdir}",
                 f"--output={self.output}"]
        if self.memory_mib is not None:
            flags.append(f"--mem={self.memory_mib}M")
        for option, value in (("partition", self.partition), ("licenses", self.licenses), ("job-name", self.name)):
            if value is not None:
                flags.append(f"--{option}={value}")
        return [*flags, str(self.script), *self.arguments]


@dataclass(frozen=True)
class Accounting:
    state: str
    exit_code: int
    signal: int
    submitted: str | None
    started: str | None
    ended: str | None


@dataclass(frozen=True)
class ArrayAccounting:
    elements: dict[int, Accounting]
    cancelled_before_allocation: Accounting | None = None
    grouped: tuple[tuple[tuple[range, ...], Accounting], ...] = ()

    def for_element(self, index):
        if index in self.elements:
            return self.elements[index]
        return next((record for ranges, record in self.grouped if any(index in span for span in ranges)), None)


def array_id(value):
    if type(value) is not int or value < 1:
        raise ValueError("expected a numeric Slurm array ID")
    return str(value)


def element(value, job):
    found = re.fullmatch(r"([1-9][0-9]*)_([0-9]+)", value)
    if not found:
        raise SlurmError(f"unexpected Slurm array element {value!r}")
    if found[1] != job:
        raise SlurmError(f"array element {value} does not belong to {job}")
    return int(found[2])


def grouped_elements(value, job):
    match = re.fullmatch(r"([1-9][0-9]*)_\[([0-9,:-]+)(?:%[1-9][0-9]*)?\]", value)
    if not match or match[1] != job:
        raise SlurmError(f"unexpected grouped Slurm array elements {value!r}")
    ranges = []
    for item in match[2].split(","):
        span = re.fullmatch(r"([0-9]+)(?:-([0-9]+)(?::([1-9][0-9]*))?)?", item)
        if not span:
            raise SlurmError(f"invalid Slurm element range {item!r}")
        first, last, step = int(span[1]), int(span[2] or span[1]), int(span[3] or 1)
        if first > last:
            raise SlurmError(f"invalid Slurm element range {item!r}")
        ranges.append(range(first, last + 1, step))
    return tuple(ranges)


def state(value):
    found = re.fullmatch(r"([A-Z_]+)(?: by [0-9]+)?", value)
    if not found:
        raise SlurmError(f"unexpected Slurm state {value!r}")
    return found[1]


def optional_time(value):
    return None if value in ("", "Unknown", "None", "N/A") else value


class Slurm:
    def __init__(self, *, sbatch="sbatch", squeue="squeue", sacct="sacct", scancel="scancel", command_timeout=15):
        self.commands = {"sbatch": sbatch, "squeue": squeue, "sacct": sacct, "scancel": scancel}
        self.timeout = command_timeout

    def call(self, tool, *args, missing_job_ok=False):
        excluded = ("SBATCH_", "SQUEUE_", "SACCT_", "SCANCEL_")
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(excluded) and key not in ("SLURM_CLUSTERS", "SLURM_TIME_FORMAT")}
        env.update(LC_ALL="C", TZ="UTC")
        try:
            process = subprocess.run([self.commands[tool], *args], text=True, capture_output=True,
                                     stdin=subprocess.DEVNULL, env=env, timeout=self.timeout, check=False)
        except subprocess.TimeoutExpired as error:
            raise SlurmError(f"{tool} did not return within {self.timeout} seconds") from error
        except OSError as error:
            raise SlurmError(f"{tool}: {error.strerror}") from error
        if process.returncode:
            message = process.stderr.strip() or f"exit code {process.returncode}"
            if missing_job_ok and message == "slurm_load_jobs error: Invalid job id specified":
                return ""
            raise SlurmError(f"{tool}: {message}")
        return process.stdout

    def submit(self, request):
        response = self.call("sbatch", *request.flags()).strip()
        found = re.fullmatch(r"([1-9][0-9]*)(?:;[A-Za-z0-9_.-]+)?", response)
        if not found:
            raise SlurmError(f"sbatch returned an invalid array ID: {response!r}")
        return int(found[1])

    def queued(self, job):
        handle = array_id(job)
        response = self.call("squeue", "--noheader", "--array", f"--jobs={handle}", "--format=%i|%T",
                             missing_job_ok=True)
        statuses = {}
        for line in filter(None, response.splitlines()):
            identity, separator, value = line.partition("|")
            if not separator:
                raise SlurmError(f"invalid squeue row: {line!r}")
            index = element(identity.strip(), handle)
            if index in statuses:
                raise SlurmError(f"squeue repeated array element {identity}")
            statuses[index] = state(value.strip())
        return statuses

    def accounting(self, job):
        handle = array_id(job)
        fields = "JobID%256,State%32,ExitCode,Submit,Start,End"
        response = self.call("sacct", "--allocations", "--noheader", "--parsable2", f"--jobs={handle}",
                             f"--format={fields}")
        statuses = {}
        cancelled = None
        grouped = []
        for line in filter(None, response.splitlines()):
            parts = [value.strip() for value in line.split("|")]
            if len(parts) != 6:
                raise SlurmError(f"invalid sacct row: {line!r}")
            identity, value, exit_status, *times = parts
            if "." in identity:
                continue
            exit_parts = re.fullmatch(r"([0-9]+):([0-9]+)", exit_status)
            if not exit_parts:
                raise SlurmError(f"invalid sacct exit status for {identity}")
            record = Accounting(state(value), int(exit_parts[1]), int(exit_parts[2]), *map(optional_time, times))
            if identity == handle:
                # Slurm can retain one allocation-free cancellation row for pending elements.
                # It does not identify their indexes, so keep it separate from element results.
                if record.state == "CANCELLED" and (record.started is None or record.started == record.ended):
                    if cancelled is not None:
                        raise SlurmError(f"sacct repeated the cancellation record for {handle}")
                    cancelled = record
                continue
            if "[" in identity:
                grouped.append((grouped_elements(identity, handle), record))
                continue
            index = element(identity, handle)
            if index in statuses:
                raise SlurmError(f"invalid or repeated sacct evidence for {identity}")
            statuses[index] = record
        return ArrayAccounting(statuses, cancelled, tuple(grouped))

    def cancel(self, job, index=None):
        handle = array_id(job)
        if index is not None:
            if type(index) is not int or index < 0:
                raise ValueError("expected a nonnegative Slurm element index")
            handle = f"{handle}_{index}"
        self.call("scancel", handle)
