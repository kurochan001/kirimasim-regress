# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Select original failed test and seed pairs from saved results."""

from collections import defaultdict
from dataclasses import dataclass, field
import json
import re

from kirimasim_regress.report import read_results
from kirimasim_regress.run.regression import sha256


@dataclass
class Replay:
    source: str
    plan_digest: str
    results_sha256: str
    candidates: dict
    selected: list = field(default_factory=list)

    def check_inputs(self, runs, root, fill):
        selected = []
        for run in runs:
            inputs = run.spec.get("inputs", {})
            expected = self.candidates[run.item, run.test][run.seed]
            for kind, checksum in (expected or {}).items():
                source = root / fill(inputs[kind]) if kind in inputs else None
                if source is None or not source.is_file() or sha256(source) != checksum:
                    raise ValueError(f"{run.label}: settings file {kind} does not match the saved SHA-256")
            selected.append({"item": run.item, "test": run.test, "seed": run.seed,
                             "settings_verified": expected is not None and inputs.keys() == expected.keys()})
        self.selected = selected

    def record(self):
        return {"source": self.source, "plan_digest": self.plan_digest,
                "results_sha256": self.results_sha256, "attempts": self.selected}


def read_replay(directory):
    metadata = json.loads((directory / "regression.json").read_text(encoding="utf-8"))
    if (not isinstance(metadata, dict) or metadata.get("schema") != "kirimasim-regress.regression/1"
        or type(metadata.get("finished")) is not bool or not isinstance(metadata.get("plan"), dict)
        or not isinstance(metadata["plan"].get("digest"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", metadata["plan"]["digest"])):
        raise ValueError("invalid saved regression or plan digest")
    results = directory / "results.jsonl"
    initial = sha256(results)
    candidates = defaultdict(dict)
    for row in read_results(results, metadata["finished"]):
        if row["kind"] != "test" or row["wave"] or row["attempt"] != 1:
            continue
        if row["class"] not in ("fail", "error", "timeout") and not (
                row["class"] == "not run" and row["reason"].startswith("interrupted")):
            continue
        seed = row["seed"]
        if seed is not None and not 0 <= seed < 2**32:
            raise ValueError(f"{row['test']}: saved seed is outside the supported range")
        inputs = row.get("inputs")
        if inputs is not None:
            if not isinstance(inputs, dict) or any(not isinstance(data, dict) or not isinstance(data.get("sha256"), str)
                                                   or not re.fullmatch(r"[0-9a-f]{64}", data["sha256"]) for data in inputs.values()):
                raise ValueError(f"{row['test']}: invalid saved settings file hashes")
            inputs = {name: data["sha256"] for name, data in inputs.items()}
        candidates[row["item"], row["test"]][seed] = inputs
    if sha256(results) != initial:
        raise ValueError("the saved results changed while being read")
    return Replay(directory.resolve().name, metadata["plan"]["digest"], initial, dict(candidates))
