# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Record declared design and simulator evidence for regression comparisons."""

import hashlib
import json
import re

from kirimasim_regress.run.log_coverage import file_inside

SCHEMA = "kirimasim-regress.experiment/1"


def design_fingerprint(inputs, root, fill):
    hashes = []
    for logical in inputs:
        try:
            with (root / fill(logical)).open("rb") as stream:
                hashed = hashlib.file_digest(stream, "sha256").hexdigest()
        except OSError as error:
            raise ValueError(f"design input {logical}: {error.strerror}") from None
        hashes.append((logical, hashed))
    return hashlib.sha256(json.dumps(hashes, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def read_runner_identity(run, directory):
    attempt = run.directory.resolve()
    out = (attempt / "out").resolve()
    if not attempt.is_relative_to(directory) or not out.is_relative_to(attempt):
        raise ValueError("experiment evidence is outside the attempt")
    manifest = file_inside(out, run.spec["experiment"])
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("schema") != SCHEMA
        or not isinstance(data.get("design_fingerprint"), str) or not re.fullmatch(r"[0-9a-f]{64}", data["design_fingerprint"])
        or not isinstance(data.get("simulator"), str) or not re.fullmatch(r"\S+", data["simulator"])
        or not isinstance(data.get("simulator_version"), str) or not data["simulator_version"].strip()
        or "\n" in data["simulator_version"] or "\r" in data["simulator_version"]):
        raise ValueError(f"expected {SCHEMA} with a SHA-256 design fingerprint, simulator and version")
    return {key: data[key] for key in ("design_fingerprint", "simulator", "simulator_version")}
