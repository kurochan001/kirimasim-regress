# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Read the fixed children of a UVM template summary (docs/notes/uvm-parts-proposal.md)."""

from collections import Counter
from hashlib import sha256

from kirimasim_regress import failure_signatures, history
from kirimasim_regress.part_files import Files, opened, parse, root_directory
from kirimasim_regress.report import ORDER, seed_text

SCHEMA = "kirimasim-regress.triage-parts/1"
TEMPLATE = "kirimasim-uvm-template.regression/1"
PARTS = ("sim", "evidence", "formal")
INCOMPLETE = ("missing", "unfinished", "interrupted")


def count(value):
    return type(value) is int and value >= 0


def validate(doc):
    if not isinstance(doc, dict) or doc.get("schema") != TEMPLATE:
        raise ValueError(f"summary.json: expected {TEMPLATE}")
    parts, runs = doc.get("parts"), doc.get("simulations")
    if any(doc.get(key) not in (None, ".") for key in ("path", "directory")):
        raise ValueError("summary.json: a parent path cannot redirect a read")
    if (not isinstance(parts, dict) or not parts or type(doc.get("partial")) is not bool
            or not isinstance(doc.get("run"), str) or not doc["run"] or not isinstance(doc.get("items"), dict)
            or any(not isinstance(value, str) for value in doc["items"].values())
            or not isinstance(runs, dict) or not all(count(runs.get(key)) for key in ("runs", "passed"))
            or runs["passed"] > runs["runs"]):
        raise ValueError("summary.json: invalid selection, items or simulation counts")
    if doc.get("master_seed") is not None and ("sim" not in parts or not count(doc["master_seed"])):
        raise ValueError("summary.json: master_seed requires a selected simulation and a nonnegative integer")
    if not isinstance(doc.get("failures", []), list):
        raise ValueError("summary.json: invalid failures")
    for name, record in parts.items():
        if name not in PARTS or not isinstance(record, dict):
            raise ValueError(f"summary.json: unknown or invalid part {name}")
        if any(record.get(key, name) != name for key in ("name", "directory", "path")):
            raise ValueError(f"{name}: the directory must be the part name")
        results = record.get("results")
        if (not isinstance(record.get("tags"), list) or any(not isinstance(tag, str) for tag in record["tags"])
                or not isinstance(record.get("start"), str) or "end" not in record
                or record["end"] is not None and not isinstance(record["end"], str)
                or not count(record.get("jobs")) or not isinstance(results, dict)
                or any(key not in ("pass", *ORDER) or not count(n) for key, n in results.items())
                or record["jobs"] != sum(results.values())):
            raise ValueError(f"{name}: invalid selection, times or original job counts")


def check_failures(doc, parts):
    """The writer may omit a log for a failed simulation. It cannot redirect the attempt."""
    snapshots = {part["name"]: snapshot for part, snapshot in parts}
    seen = set()
    for record in doc.get("failures", []):
        name = record["part"]
        key = (record["item"], record["test"], record["seed"])
        attempt = record.get("attempt", 1)
        if (name not in doc["parts"] or (name, key) in seen or type(attempt) is not int
                or attempt != 1 or (key[2] is not None and type(key[2]) is not int)):
            raise ValueError(f"summary.json: invalid original failure in {name}")
        seen.add((name, key))
        snapshot = snapshots[name]
        if not snapshot:
            continue
        row = snapshot.primary.get(key)
        if key[0] == "build":
            row = next((job for job in snapshot.builds if history.attempt_identity(job) == key), row)
        directory = f"{name}/{row['directory']}" if row and row["directory"] else None
        if (not row or record["result"] != row["class"] or row["class"] == "pass"
                or any(record.get(field, directory) != directory for field in ("path", "directory"))
                or record.get("log", "") not in ("", f"{directory}/output.log")):
            raise ValueError(f"{name}: inconsistent failure or log for {key}")


def check(name, record, snapshot):
    meta = snapshot.metadata
    jobs = [*snapshot.builds, *snapshot.primary.values()]
    totals = dict(Counter(job["class"] for job in jobs))
    for key, actual in (("tags", meta["selection"]["tags"]), ("start", meta["start"]), ("end", meta["end"]),
                        ("jobs", len(jobs)), ("results", totals), ("plan_digest", snapshot.summary["plan_digest"]),
                        ("results_sha256", snapshot.results_sha256)):
        if (key in record and record[key] != actual and
                (meta["finished"] or key in ("plan_digest", "results_sha256"))):
            raise ValueError(f"{name}: summary.json {key} differs from saved regression")
    if any(failure_signatures.time_key(meta[key]) == failure_signatures.LATEST
           for key in ("start", "end") if meta.get(key) is not None):
        raise ValueError(f"{name}: invalid regression time")
    if meta["finished"] and (not meta["start"] or not meta["end"]
                             or failure_signatures.time_key(meta["start"]) > failure_signatures.time_key(meta["end"])):
        raise ValueError(f"{name}: invalid regression interval")
    if meta["interrupted"] or any(row["reason"] == "interrupted" for row in jobs):
        state = "interrupted"
    elif not meta["finished"] or meta.get("cleanup_error"):
        state = "unfinished"
    else:
        state = "complete"
    diagnostics = []
    for row in snapshot.diagnostics:
        key = history.attempt_identity(row)
        original = snapshot.primary[key]
        diagnostics.append({"part": name, **history.attempt_label(key),
                            "attempt": row["attempt"], "class": row["class"], "log": failure_signatures.log_name(row),
                            "primary": {"attempt": original["attempt"], "class": original["class"],
                                        "log": failure_signatures.log_name(original)}})
    return {"state": state, "jobs": len(jobs), "results": totals, "diagnostics": diagnostics,
            "finished": meta["finished"], "interrupted": meta["interrupted"], "partial": snapshot.summary["partial"]}


def read_part(root, directory, name, record):
    part = {"name": name, "triage": None, "diagnostics": [], "earlier": []}
    if record is not None:
        part["tags"] = record["tags"]
    try:
        with opened(root.fd, name, folder=True) as child:
            saved = Files(child)
            if record is None:
                if any(has_result(saved, file) for file in ("regression.json", "results.jsonl")):
                    raise ValueError(f"{name}: saved result absent from summary.json")
            else:
                snapshot = history.read_snapshot(directory / name, saved=saved)
                part.update(check(name, record, snapshot))
                if part["state"] in INCOMPLETE:
                    part["reason"] = "provisional groups from an " + part["state"] + " regression"
                return part, snapshot
    except FileNotFoundError as error:
        if record is not None:
            return {**part, "state": "missing", "reason": f"missing {error.filename}"}, None
    except OSError as error:
        return {**part, "state": "missing", "reason": str(error)}, None
    return {**part, "state": "unselected"}, None


def has_result(files, name):
    try:
        with files.file(name):
            return True
    except FileNotFoundError:
        return False


def read_parent(directory):
    try:
        with root_directory(directory) as root:
            data = root.content("summary.json")
            doc = parse(data.decode("utf-8"))
            validate(doc)
            parts = [read_part(root, directory, name, doc["parts"].get(name)) for name in PARTS]
            simulation = next(snapshot for part, snapshot in parts if part["name"] == "sim")
            if simulation is not None:
                master = simulation.metadata.get("master_seed")
                if master != doc.get("master_seed") or (master is not None and not count(master)):
                    raise ValueError("sim: summary.json master_seed differs from saved regression")
            check_failures(doc, parts)
    except OSError as error:
        return {"directory": str(directory), "state": "missing", "reason": str(error)}, [
            ({"name": name, "state": "missing", "reason": str(error), "triage": None, "earlier": [],
              "diagnostics": []}, None) for name in PARTS]
    info = {"directory": str(directory), "summary_sha256": sha256(data).hexdigest(),
            "selection": {"partial": doc["partial"], "master_seed": doc.get("master_seed")},
            "items": doc["items"], "simulations": doc["simulations"], "run": doc["run"]}
    return info, parts


def reference(path, part, earlier, current):
    result = {"directory": str(path), "state": part["state"]}
    if earlier:
        result.update(history.named({"start": earlier.metadata.get("start")}, earlier))
    if not current:
        result["reason"] = "no current snapshot"
    elif part["state"] != "complete":
        result["reason"] = part.get("reason", "part omitted from earlier selection")
    else:
        history.check_reference(path, current.metadata.get("start"), earlier.metadata.get("start"))
        if earlier.summary["plan_digest"] != current.summary["plan_digest"]:
            result.update(state="different plan", reason="saved plan digests differ")
        elif not current.metadata.get("start") or not earlier.metadata.get("start"):
            result["reason"] = "start time missing"
    return result


def triage(directory, earlier):
    try:
        info, current = read_parent(directory)
        prior = [read_parent(path) for path in earlier]
        incomplete = False
        for index, (part, snapshot) in enumerate(current):
            name = part["name"]
            comparable = []
            incomplete |= part["state"] in INCOMPLETE
            for path, (source, saved) in zip(earlier, prior):
                previous, old = saved[index]
                incomplete |= previous["state"] in INCOMPLETE
                ref = reference(path / name, previous, old, snapshot)
                ref["summary_sha256"] = source.get("summary_sha256")
                part["earlier"].append(ref)
                if "reason" not in ref:
                    comparable.append((path / name, old))
            if snapshot:
                part["triage"] = history.triage_snapshots(directory / name, snapshot, comparable)
    except (KeyError, TypeError, AttributeError, IndexError, RecursionError) as error:
        raise ValueError(f"invalid saved part or summary: {error}") from None
    return {"schema": SCHEMA, "state": "incomplete" if incomplete else "complete", **info,
            "parts": [part for part, _ in current]}, int(incomplete)


def describe(result):
    yield f"{result['directory']} — {result['state']}"
    if "selection" in result:
        selection = "partial" if result["selection"]["partial"] else "full"
        sims = result["simulations"]
        items = ", ".join(f"{number} {label}" for label, number in Counter(result["items"].values()).items())
        yield f"Selection: {selection}, items ({items}), {sims['passed']}/{sims['runs']} simulations passed"
    for part in result["parts"]:
        name = part["name"]
        groups = part["triage"]
        if groups:
            failures = sum(part["results"].get(key, 0) for key in failure_signatures.FAILURES)
            yield (f"\n{name}: {part['state']}, {part['jobs']} jobs, {failures} failures, "
                   f"{len(groups['groups'])} groups, tags {', '.join(part['tags']) or 'all'}")
        else:
            yield f"\n{name}: {part['state']}"
        if "reason" in part:
            yield "  " + part["reason"]
        for ref in part["earlier"]:
            if "reason" in ref:
                yield f"  No comparison with {ref['directory']}: {ref['reason']}"
        if groups:
            yield from failure_signatures.describe(groups, prefix=name + "/")[1:]
        for row in part["diagnostics"]:
            parent = row["primary"]
            yield (f"  {row['item']} / {row['test']} / {seed_text(row['seed'])}: attempt 1 {parent['class']}, "
                   f"diagnostic attempt {row['attempt']} {row['class']}")
            for attempt in (parent, row):
                if attempt["log"]:
                    yield f"  {name}/{attempt['log']}"
