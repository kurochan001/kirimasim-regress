# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Read each input relative to open directories. Never reopen a checked path by its display name."""

from contextlib import ExitStack, contextmanager
import errno
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
import stat

from kirimasim_regress import failure_signatures, first_errors, report
from kirimasim_regress.plan.log_goals import relative_path
from kirimasim_regress.plan.model import effective, tests


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_number(value):
    raise ValueError(f"invalid JSON number: {value}")


def parse(content):
    return json.loads(content, object_pairs_hook=unique, parse_constant=invalid_number)


@contextmanager
def opened(parent, name, *, folder=False):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    if folder:
        flags |= os.O_DIRECTORY
    try:
        fd = os.open(name, flags, dir_fd=parent)
    except OSError as error:
        if error.errno in (errno.ENOTDIR, errno.ELOOP, errno.ENXIO, errno.EMLINK):
            raise ValueError(f"{name}: unexpected file type or symbolic link") from None
        raise
    try:
        if not folder and not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"{name}: expected a regular file")
        yield fd
    finally:
        os.close(fd)


@contextmanager
def descend(parent, components):
    with ExitStack() as stack:
        for name in components:
            parent = stack.enter_context(opened(parent, name, folder=True))
        yield parent


@contextmanager
def root_directory(path):
    if ".." in path.parts:
        raise ValueError("parent component in regression path")
    with opened(None, path.anchor or ".", folder=True) as anchor:
        components = path.parts[1:] if path.anchor else path.parts
        with descend(anchor, components) as root:
            yield Files(root)


class Files:
    def __init__(self, fd):
        self.fd = fd

    @contextmanager
    def file(self, name):
        path = relative_path(name)
        if path.as_posix() != name:
            raise ValueError(f"{name}: ambiguous relative path")
        with descend(self.fd, path.parts[:-1]) as parent:
            with opened(parent, path.name) as fd:
                with os.fdopen(fd, "rb", closefd=False) as stream:
                    yield stream

    def content(self, name):
        with self.file(name) as stream:
            data = stream.read()
        if name == "plan.json":
            parse(data.decode("utf-8"))
        return data

    def document(self, name, required=True):
        try:
            doc = parse(self.content(name).decode("utf-8"))
        except FileNotFoundError:
            if required:
                raise
            return None
        if not isinstance(doc, dict):
            raise ValueError(f"{name}: expected a JSON object")
        return doc

    def check_log(self, row):
        name = row["directory"]
        if not name:
            if name == "" or row.get("start") or row["class"] in ("pass", "fail", "timeout"):
                raise ValueError("missing attempt directory in result")
            return
        if row["kind"] == "build":
            expected = f"builds/{row['test']}"
        else:
            seed = "unseeded" if row["seed"] is None else row["seed"]
            expected = f"runs/{row['test']}/{seed}/attempt-{row['attempt']}"
        if name != expected:
            raise ValueError(f"{name}: expected {expected}")
        try:
            with self.file(name + "/output.log"):
                pass
        except FileNotFoundError:
            if row.get("start") or row["class"] in ("pass", "fail", "timeout"):
                raise

    def legacy_evidence(self, row, spec):
        """Capture older evidence here, so grouping never resolves a path from a row."""
        if ("simulator_error" in row or "first_error_case" in row or not row["directory"]
                or first_errors.by_evidence(row["reason"])):
            return
        row["simulator_error"] = None
        for file in first_errors.RESULT_FILES:
            try:
                result = self.document(row["directory"] + "/" + file, False)
            except json.JSONDecodeError:
                continue
            if isinstance(result, dict) and result.get("schema") == first_errors.SCHEMA:
                row["simulator_error"] = first_errors.from_result(result, file)
                break
        if spec.get("junit"):
            path = row["directory"] + "/out/" + spec["junit"]
            try:
                data = self.content(path)
            except FileNotFoundError:
                return
            row["first_error_case"] = first_errors.junit_case(BytesIO(data), row["first_error"])

    def results(self, model):
        raw = self.content("results.jsonl")
        rows = list(report.result_rows("results.jsonl", StringIO(raw.decode("utf-8")), parse=parse))
        specs = {(item["id"], test["name"]): effective(test, model["defaults"])
                 for _, _, item, test in tests(model)}
        builds = {build["name"] for build in model["build"]}
        primary = {}
        for row in rows:
            pair = (row["item"], row["test"])
            key = (*pair, row["seed"])
            if row["kind"] == "build":
                if (row["wave"] or row["attempt"] != 1 or row["item"] != "build"
                        or row["test"] not in builds or row["seed"] is not None):
                    raise ValueError("invalid build identity")
            elif pair not in specs:
                raise ValueError(f"unknown test in saved plan: {pair}")
            elif isinstance(specs[pair].get("seeds"), list) and row["seed"] not in specs[pair]["seeds"]:
                raise ValueError(f"seed absent from the saved plan: {key}")
            elif row["wave"]:
                if row["attempt"] != 2 or key not in primary or primary[key]["class"] not in failure_signatures.FAILURES:
                    raise ValueError(f"diagnostic without a failed original: {key}")
            elif row["attempt"] != 1 or key in primary:
                raise ValueError(f"invalid original attempt: {key}")
            else:
                primary[key] = row
        for row in rows:
            self.check_log(row)
            if row["kind"] == "test" and not row["wave"] and row["class"] in failure_signatures.FAILURES:
                self.legacy_evidence(row, specs[row["item"], row["test"]])
        return sha256(raw).hexdigest(), rows
