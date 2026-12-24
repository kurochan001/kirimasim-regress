# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Identify, merge and filter native RTL points without equating coverage kinds."""

from dataclasses import dataclass
from functools import cache, partial
from hashlib import sha256
import json
from pathlib import PurePosixPath
import re

from kirimasim_regress.plan.rtl_goals import KINDS, source_pattern
from kirimasim_regress.run.verilator_coverage import records, release


@dataclass(frozen=True, order=True)
class CodePoint:
    kind: str
    hierarchy: str
    source: str
    line: int
    column: int
    label: str
    id: str


def source_name(value, root):
    if not value or "\x00" in value:
        raise ValueError("missing or invalid native source path")
    file = PurePosixPath(value)
    if ".." in file.parts or not file.name:
        raise ValueError("invalid native source path")
    if file.is_absolute():
        if not file.is_relative_to(root) or file == root:
            raise ValueError("native source is outside the declared source root")
        file = file.relative_to(root)
    return file.as_posix()


def code_points(path, version, source_root):
    """Use complete point metadata with a portable source path for the identifier."""
    if release(version) != "5.052":
        raise ValueError(f"unsupported RTL coverage version {version!r}; supported release is 5.052")
    root = PurePosixPath(source_root)
    if not root.is_absolute() or ".." in root.parts or "\x00" in source_root:
        raise ValueError("source_root must be an absolute path without parent components")
    points = {}
    for number, fields, hits in records(path):
        if fields["t"] not in KINDS:
            continue
        try:
            source = source_name(fields.get("f"), root)
            if (any(not fields.get(key) for key in ("h", "o"))
                or not re.fullmatch(r"[0-9]+", fields.get("l", ""))
                or not re.fullmatch(r"[0-9]+", fields.get("n", "0"))):
                raise ValueError("incomplete RTL point")
        except ValueError as error:
            raise ValueError(f"{path.name}:{number}: {error}") from None
        identity = json.dumps({**fields, "f": source}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        point = CodePoint(fields["t"], fields["h"], source, int(fields["l"]), int(fields.get("n", 0)),
                          fields["o"], sha256(identity.encode("utf-8")).hexdigest())
        if point in points:
            raise ValueError(f"{path.name}:{number}: duplicate RTL point {point.id}")
        points[point] = hits
    if not points:
        raise ValueError(f"{path.name}: no RTL coverage points")
    return points


def merge_code(merger, sources, version, source_root):
    return merger.merge(sources, version, read=partial(code_points, source_root=source_root), kind="RTL")


def matching_exclusions(available, entries):
    """The approved exclusions by their point. available has the kind of each point that can be excluded."""
    found = {}
    for entry in entries:
        identifier = entry["point"]
        if identifier in found:
            raise ValueError(f"duplicate exclusion {identifier}")
        if available.get(identifier) != entry["kind"]:
            raise ValueError(f"unknown {entry['kind']} exclusion {identifier}")
        found[identifier] = entry
    return found


def selector(scope, sources=()):
    """Whether an instance and its source file lie in a code goal. The answers are kept, as a design has few instances and
    files for its many points."""
    patterns = [source_pattern(text) for text in sources]

    @cache
    def fits(hierarchy, source):
        return ((hierarchy == scope or hierarchy.startswith(f"{scope}."))
                and (not patterns or any(pattern.fullmatch(source) for pattern in patterns)))
    return fits


def score(points, scope, kind, minimum, excluded, sources=()):
    fits = selector(scope, sources)
    included = [(point, hits) for point, hits in sorted(points.items())
                if point.kind == kind and fits(point.hierarchy, point.source)]
    counted, missed = 0, []
    excluded_ids = []
    for point, hits in included:
        if point.id in excluded:
            excluded_ids.append(point.id)
        elif hits:
            counted += 1
        else:
            missed.append(point.id)
    total = counted + len(missed)
    status = "not measured" if total == 0 else ("reached" if counted * 100 >= total * minimum else "not reached")
    return {"status": status, "raw_total": len(included), "raw_counted": sum(hits > 0 for _, hits in included),
            "total": total, "counted": counted, "missed": missed, "excluded": excluded_ids}
