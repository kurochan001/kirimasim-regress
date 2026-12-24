# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Small result and coverage files in the form of kirimasim, for the tests. Written after its ASSERTION_COVERAGE_SPEC."""
from hashlib import sha256
import json


def instance(number, kind="top.watch::seen", items=1, **extra):
    return dict(id=[1, 0, 0, 3, number], type=kind, items=items, percentage=0, **extra)


def bins(number, hits, label="value", point=0, at_least=1, weight=1, default=None):
    row = dict(instance=[1, 0, 0, 3, number], point=point, kind="coverpoint-bin", label=label, source=[1, 4, 5],
               bins=len(hits), at_least=at_least, weight=weight)
    rows = [dict(row, bin=index, hits=count) for index, count in enumerate(hits)]
    if default is not None:
        rows.append(dict(row, bin=len(hits), kind="coverpoint-default-bin", hits=default))
    return rows


def cover(name, hits, kind="cover-property"):
    row = dict(kind=kind, name=name, source=[0, 9, 3], attempts=20)
    return dict(row, matches=hits) if kind == "cover-sequence" else dict(row, successes=hits, vacuous=7)


def row(kind, arm, count, instance="top.u", line=3, column=5, ordinal=0, source=0):
    return dict(kind=kind, instance=instance, source=[source, line, column], ordinal=ordinal, arm=arm, count=count)


def code(points, kinds=("line", "branch", "toggle", "expression", "fsm"), scopes=("top.u",), unmeasured=(), **extra):
    return dict(dict(definitions="code-4", kinds=list(kinds), scopes=list(scopes), points=list(points),
                     unmeasured=[dict(kind=kind, instance=instance, source=[0, number, 3], ordinal=0, arm="", reason=reason)
                                 for number, (kind, instance, reason) in enumerate(unmeasured, 1)]), **extra)


def document(instances, points, directives=(), design="a", **extra):
    return dict(dict(schema="kirimasim.coverage/1", definitions="functional-1", design=design * 64, sources=["top.sv", ""],
                     instances=instances, points=points, unmeasured=[], directives=list(directives)), **extra)


def save(directory, data, name="coverage.json", version="0.7.1"):
    content = json.dumps(data).encode()
    (directory / name).write_bytes(content)
    stem = name.removesuffix(".json")
    result = dict(schema="kirimasim.result/1", tool=dict(name="kirimasim", version=version, commit="e7a1e0c8ec14"),
                  files=dict(waveforms=[], coverage=["elsewhere/" + name], coverage_sha256=[sha256(content).hexdigest()]))
    (directory / f"{stem}-result.json").write_text(json.dumps(result))
    return f"{stem}-result.json"
