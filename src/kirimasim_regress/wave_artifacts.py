# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Locate archived waveforms within an attempt and link them from reports."""

import shlex

from kirimasim_regress.plan.log_goals import relative_path

FORMATS = {".vcd", ".fst", ".ghw"}


def attempt_path(directory, row):
    value = row.get("directory")
    if not value:
        return None
    try:
        root = directory.resolve()
        attempt = (root / relative_path(value)).resolve()
        if attempt.is_relative_to(root) and attempt.is_dir():
            return attempt
    except (OSError, RuntimeError, ValueError):
        pass
    return None


def available(attempt):
    if attempt is None:
        return []
    found = set()
    for candidate in attempt.rglob("*"):
        if candidate.suffix.lower() not in FORMATS:
            continue
        try:
            resolved = candidate.resolve()
            if resolved.is_relative_to(attempt) and resolved.is_file():
                found.add(resolved.relative_to(attempt))
        except (OSError, RuntimeError):
            continue
    return sorted(found)


def report_command(directory, row):
    if row["kind"] != "test" or not row.get("directory"):
        return None
    waveform = None
    recorded = row.get("waveform")
    if recorded:
        try:
            relative = relative_path(recorded).relative_to(relative_path(row["directory"]))
            if relative.suffix.lower() in FORMATS:
                waveform = relative
        except ValueError:
            pass
    if waveform is None and row["wave"]:
        paths = available(attempt_path(directory, row))
        if len(paths) == 1:
            waveform = paths[0]
    if waveform is None:
        return None
    seed = "unseeded" if row["seed"] is None else row["seed"]
    selector = f"{row['test']}/{seed}/attempt-{row['attempt']}"
    return shlex.join(["kirimasim-regress", "view", str(directory.resolve()), selector, "--waveform", waveform.as_posix()])
