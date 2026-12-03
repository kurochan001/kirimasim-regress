# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Read functional counters and check native merges for the supported Verilator releases."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

HEADER = "# SystemC::Coverage-3"
BIN_KEYS = {"5.052": "bin", "5.054": "B"}
RECORD = re.compile(r"C '(.*)' ([0-9]+)")


@dataclass(frozen=True, order=True)
class Point:
    kind: str
    hierarchy: str
    label: str
    source: str
    line: int
    column: int
    group: str | None = None


def release(version):
    match = re.fullmatch(r"Verilator ([0-9]+\.[0-9]+)(?: [^\r\n]+)?", version) if isinstance(version, str) else None
    if match is None or match[1] not in BIN_KEYS or " devel" in version:
        raise ValueError(f"unsupported Verilator version {version!r}; supported releases are {', '.join(BIN_KEYS)}")
    return match[1]


def records(path):
    """Read raw metadata fields and counters without using internal simulator code."""
    with path.open(encoding="utf-8") as stream:
        if stream.readline().rstrip("\r\n") != HEADER:
            raise ValueError(f"{path.name}: expected a {HEADER} database")
        for number, line in enumerate(stream, 2):
            if not line.strip():
                continue
            match = RECORD.fullmatch(line.rstrip("\r\n"))
            if match is None or not match[1].startswith("\x01"):
                raise ValueError(f"{path.name}:{number}: invalid native coverage record")
            fields = {}
            for entry in match[1][1:].split("\x01"):
                key, separator, value = entry.partition("\x02")
                if not key or not separator or "\x02" in value or key in fields:
                    raise ValueError(f"{path.name}:{number}: invalid or duplicate metadata field")
                fields[key] = value
            if not fields.get("t"):
                raise ValueError(f"{path.name}:{number}: missing coverage kind")
            yield number, fields, int(match[2])


def functional_points(path, version):
    """Keep each separately named native functional counter, including zeroes."""
    bin_key = BIN_KEYS[release(version)]
    found = {}
    for number, fields, hits in records(path):
        kind = fields["t"]
        if kind not in ("covergroup", "user"):
            continue
        label = fields.get(bin_key if kind == "covergroup" else "o")
        hierarchy, source = fields.get("h"), fields.get("f")
        if not label or not hierarchy or not source or not re.fullmatch(r"[0-9]+", fields.get("l", "")):
            raise ValueError(f"{path.name}:{number}: incomplete functional point")
        if not re.fullmatch(r"[0-9]+", fields.get("n", "0")):
            raise ValueError(f"{path.name}:{number}: invalid column")
        group = None
        if kind == "covergroup":
            suffix = f".{label}"
            group = hierarchy.removesuffix(suffix).rpartition(".")[0]
            if not hierarchy.endswith(suffix) or not group:
                raise ValueError(f"{path.name}:{number}: invalid covergroup instance or bin hierarchy")
        point = Point(kind, hierarchy, label, source, int(fields["l"]), int(fields.get("n", 0)), group)
        if point in found:
            raise ValueError(f"{path.name}:{number}: duplicate functional point {hierarchy}")
        found[point] = hits
    if not found:
        raise ValueError(f"{path.name}: no functional coverage points")
    return found


class VerilatorMerge:
    def __init__(self, command="verilator_coverage"):
        self.command = command
        self.version = None

    def invoke(self, args):
        try:
            result = subprocess.run([self.command, *args], capture_output=True, text=True, errors="replace", timeout=60)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ValueError(f"could not run verilator_coverage: {error}") from None
        if result.returncode:
            detail = (result.stderr or result.stdout).strip().splitlines()
            message = detail[0] if detail else f"exit {result.returncode}"
            raise ValueError(f"verilator_coverage: {message}")
        return result.stdout.strip()

    def merge(self, sources, version, *, read=functional_points, kind="functional"):
        """Compare the tool's output with the independent sum of identical point sets."""
        expected_release = release(version)
        if not sources:
            raise ValueError("no coverage databases to merge")
        inputs = iter(sources.values())
        total = Counter(next(inputs))
        for points in inputs:
            if total.keys() != points.keys():
                raise ValueError(f"different {kind} point sets in the input databases")
            total.update(points)
        if len(sources) == 1:
            return dict(total)
        if self.version is None:
            self.version = self.invoke(["--version"])
        if release(self.version) != expected_release:
            raise ValueError(f"verilator_coverage {self.version!r} does not match database release {expected_release}")
        with TemporaryDirectory(prefix="kirimasim-functional-") as directory:
            merged = Path(directory) / "merged.dat"
            self.invoke(["--write", str(merged), *(str(path) for path in sources)])
            result = read(merged, version)
        if result != dict(total):
            raise ValueError(f"the native merge differs from the sum of the input {kind} counters")
        return result
