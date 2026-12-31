# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Read kirimasim.coverage/1, found through the result file of each run.

The rules are those of kirimasim's specification ASSERTION_COVERAGE_SPEC, "The JSON format of coverage". The points of
a file are kept once, as a point set, and each run has only its counts, in the order of that set.
"""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from kirimasim_regress.plan.log_goals import relative_path
from kirimasim_regress.run.log_coverage import VERDICTS, file_inside
from kirimasim_regress.run.rtl_counters import selector

MANIFEST_SCHEMA = "kirimasim-regress.kirimasim-cases/1"
RESULT_SCHEMA = "kirimasim.result/1"
COVERAGE_SCHEMA = "kirimasim.coverage/1"
DEFINITIONS = "functional-1"
CODE_DEFINITIONS = ("code-1", "code-2", "code-3", "code-4")
PLAN_KINDS = {"line": ("line",), "branch": ("branch",), "toggle": ("toggle",), "expression": ("expr",),
              "fsm": ("fsm_state", "fsm_arc")}
LARGEST = 2**64 - 1
CASE_FIELDS = ("configuration", "case", "kind", "result", "run")
COVER_HITS = {"cover-property": ("successes", "cover property"), "cover-sequence": ("matches", "cover sequence")}
BIN_KINDS = ("coverpoint-bin", "cross-bin", "coverpoint-default-bin")


class PointSets:
    """The distinct lists of points of a regression. Two files with the same list have the same number."""

    def __init__(self):
        self.rows, self.numbers, self.measured = [], {}, []

    def add(self, points):
        key = json.dumps(points, ensure_ascii=False, separators=(",", ":"))
        if key not in self.numbers:
            self.numbers[key] = len(self.rows)
            self.rows.append(points)
        return self.numbers[key]

    def add_code(self, code, names):
        """The number of the points of a code section. Its rows are made anew only for a list that was not seen yet, as
        a design can have many thousand of them and every run lists them all."""
        rows, left = code["points"], code["unmeasured"]
        try:
            key = (tuple(code["kinds"]), tuple(code["scopes"]), tuple(names),
                   tuple([(row["kind"], row["instance"], *row["source"], row["ordinal"], row["arm"]) for row in rows]),
                   tuple([(row["kind"], row["instance"], *row["source"], row["ordinal"], row["arm"], row["reason"])
                          for row in left]))
            known = key in self.numbers
        except (KeyError, TypeError):
            raise ValueError("invalid code points") from None
        if not known:
            points, unmeasured = code_rows(code, names), unmeasured_rows(code, names)
            self.numbers[key] = len(self.rows)
            self.rows.append(points)
            self.measured.append({"kinds": [kind for name in code["kinds"] for kind in PLAN_KINDS[name]],
                                  "scopes": code["scopes"], "unmeasured": unmeasured})
        return self.numbers[key]


class Files:
    """The coverage files of a regression. Each is read once, also when a regression collects after every round."""

    def __init__(self, functional=True, code=True, version=None):
        """version is what kirimasim --version prints. It stands for a build of the plan that left no result file."""
        self.version = version and version.partition(",")[0]
        self.parts = [name for name, wanted in (("functional", functional), ("code", code)) if wanted]
        self.sets = {"functional": PointSets(), "code": PointSets()}
        self.seen = {}
        self.bin_names = {}  # by coverage file, separate from the points used to add runs

    def read(self, out, result):
        """What a result file and its coverage file say. An error of one part does not hide the other part."""
        if result not in self.seen:
            try:
                version, name, checksum = read_result(result)
            except (OSError, ValueError, RecursionError) as error:
                self.seen[result] = {"version": None, "error": str(error)}
                return self.seen[result]
            found = self.seen[result] = {"version": version, "error": None}
            try:
                path, content = find_coverage(out, result, name, checksum)
                data = document(content)
                found.update(path=path, sha256=checksum, fingerprint=data["design"])
                for part in self.parts:
                    try:
                        found[part] = self.points(part, data)
                        if part == "functional":
                            names = tuple(bin_name(row) for row in data["points"])
                            if any(names):
                                self.bin_names[path] = names + (None,) * len(data["directives"])
                    except ValueError as error:
                        found[part] = str(error)
            except (OSError, ValueError, RecursionError) as error:
                found["error"] = str(error)
        return self.seen[result]

    def points(self, part, data):
        if part == "functional":
            points, counts = functional_points(data)
            return self.sets[part].add(points), counts
        code = code_section(data)
        number = self.sets[part].add_code(code, data["sources"])
        counts = [row.get("count") for row in code["points"]]
        require(all(type(count) is int and 0 <= count <= LARGEST for count in counts), "invalid count of a code point")
        return number, counts


def require(condition, message):
    if not condition:
        raise ValueError(message)


def whole(value, minimum=0):
    return type(value) is int and minimum <= value <= LARGEST


def read_cases(data):
    """The cases of a manifest, each with the result file that kirimasim wrote for it."""
    require(isinstance(data.get("cases"), list) and data["cases"], f"expected a {MANIFEST_SCHEMA} manifest with cases")
    cases, identities, files = [], set(), set()
    for number, case in enumerate(data["cases"], 1):
        require(isinstance(case, dict) and all(isinstance(case.get(key), str) and case[key].strip() for key in CASE_FIELDS)
                and case["kind"] in ("functional", "diagnostic") and case["result"] in VERDICTS,
                f"case {number}: invalid configuration, case, kind, result or run")
        identity, file = (case["configuration"], case["case"]), (case["configuration"], relative_path(case["run"]))
        require(identity not in identities and file not in files, f"{'/'.join(identity)}: duplicate case or result file")
        identities.add(identity)
        files.add(file)
        cases.append({key: case[key] for key in CASE_FIELDS})
    return cases


def read_result(path):
    """The version of kirimasim, and the path and the SHA-256 of the one coverage file that a result file names."""
    data = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(data, dict) and data.get("schema") == RESULT_SCHEMA, f"{path.name}: expected a {RESULT_SCHEMA} file")
    tool, files = data.get("tool"), data.get("files")
    require(isinstance(tool, dict) and tool.get("name") == "kirimasim" and isinstance(files, dict)
            and all(isinstance(tool.get(key), str) and tool[key] for key in ("version", "commit")),
            f"{path.name}: no version and commit of kirimasim")
    names, sums = files.get("coverage"), files.get("coverage_sha256")
    require(isinstance(names, list) and len(names) == 1 and isinstance(names[0], str) and names[0],
            f"{path.name}: expected one coverage file, found {len(names) if isinstance(names, list) else 'none'}")
    require(isinstance(sums, list) and len(sums) == 1 and isinstance(sums[0], str) and re.fullmatch(r"[0-9a-f]{64}", sums[0]),
            f"{path.name}: no SHA-256 of the coverage file")
    return f"kirimasim {tool['version']} (commit {tool['commit']})", names[0], sums[0]


def find_coverage(out, result, name, checksum):
    """The bytes of the coverage file. kirimasim keeps the path as it was given, which can be relative to a directory
    that is not known here. The file beside the result file is tried too, and the SHA-256 decides."""
    seen = False
    for candidate in dict.fromkeys((result.parent / name, result.parent / Path(name).name, out / Path(name).name)):
        try:
            path = candidate.resolve()
            if not path.is_relative_to(out) or not path.is_file():
                continue
        except (OSError, RuntimeError, ValueError):
            continue
        seen, content = True, path.read_bytes()
        if sha256(content).hexdigest() == checksum:
            return path, content
    raise ValueError(f"{Path(name).name}: the file has changed since kirimasim wrote it" if seen
                     else f"{Path(name).name}: missing file or path outside the output directory")


def instance_labels(instances):
    """A label for each covergroup instance: its type, and its option.name or a number where a type has several."""
    types = Counter(row["type"] for row in instances)
    names = Counter((row["type"], row.get("name", "")) for row in instances)
    numbers, labels = Counter(), {}
    for row in instances:
        kind, name = row["type"], row.get("name", "")
        numbers[kind] += 1
        named = bool(name) and names[kind, name] == 1
        labels[tuple(row["id"])] = (kind, named, f"{kind}#{name}" if named else
                                    f"{kind}#{numbers[kind]}" if types[kind] > 1 else kind)
    return labels


def document(content):
    """The parts that every coverage file has."""
    data = json.loads(content)
    require(isinstance(data, dict) and data.get("schema") == COVERAGE_SCHEMA, f"expected a {COVERAGE_SCHEMA} file")
    require(data.get("definitions") == DEFINITIONS,
            f"unknown coverage definitions {data.get('definitions')!r}; this tool knows {DEFINITIONS}")
    require(isinstance(data.get("design"), str) and re.fullmatch(r"[0-9a-f]{64}", data["design"]), "invalid design identity")
    names = data.setdefault("sources", [])
    require(isinstance(names, list) and all(isinstance(name, str) for name in names), "invalid source names")
    return data


def place(row, names):
    """The source position of a row. A file outside the coverage root has no name."""
    source = row.get("source")
    require(isinstance(source, list) and len(source) == 3 and all(whole(value) for value in source), "invalid source position")
    name = names[source[0]] if source[0] < len(names) else ""
    return {"source": name or f"source {source[0]}", "line": source[1], "column": source[2]}


def bin_name(row):
    """An optional name. Bad display text cannot change the verdict of the evidence."""
    name = row.get("name")
    if isinstance(name, str) and name.strip() and name.isprintable():
        return name
    return None


def functional_points(data):
    """The points and their counts, in the order of the file: the bins, then the cover statements."""
    require(all(isinstance(data.get(key), list) and all(isinstance(row, dict) for row in data[key])
                for key in ("instances", "points", "unmeasured", "directives")), "invalid lists of functional points")
    names = data["sources"]

    for row in data["instances"]:
        require(isinstance(row.get("id"), list) and len(row["id"]) == 5 and all(whole(value) for value in row["id"])
                and isinstance(row.get("type"), str) and row["type"] and isinstance(row.get("name", ""), str)
                and whole(row.get("items"), 1), "invalid covergroup instance")
    labels = instance_labels(data["instances"])
    require(len(labels) == len(data["instances"]), "a covergroup instance is listed twice")

    points, counts, bins, sizes = [], [], defaultdict(set), {}
    for row in data["points"]:
        identity = tuple(row["instance"]) if isinstance(row.get("instance"), list) else None
        require(identity in labels and row.get("kind") in BIN_KINDS and isinstance(row.get("label"), str)
                and all(whole(row.get(key)) for key in ("point", "bin", "bins", "weight", "hits")) and whole(row.get("at_least"), 1),
                "invalid bin")
        item, default = (identity, row["point"]), row["kind"] == "coverpoint-default-bin"
        require(row["bin"] not in bins[item] and default == (row["bin"] >= row["bins"])
                and sizes.setdefault(item, row["bins"]) == row["bins"], "a bin is listed twice or out of its range")
        bins[item].add(row["bin"])
        group, named, label = labels[identity]
        points.append({"kind": "covergroup", "hierarchy": f"{label}.{row['label']}[{row['bin']}]", "label": row["label"],
                       **place(row, names), "group": group, "instance": ".".join(map(str, identity)), "named": named,
                       "at_least": row["at_least"], "counted": not default and row["weight"] > 0})
        counts.append(row["hits"])
    require(all(set(range(size)) <= bins[item] for item, size in sizes.items()), "a covergroup item lacks some of its bins")
    empty = {(tuple(row["instance"]), row.get("point")) for row in data["unmeasured"] if isinstance(row.get("instance"), list)}
    items = Counter(identity for identity, _ in sizes.keys() | empty)
    require(all(items[tuple(row["id"])] == row["items"] for row in data["instances"]), "a covergroup instance lacks some of its items")

    seen = set()
    for row in data["directives"]:
        require(row.get("kind") in COVER_HITS and isinstance(row.get("name"), str) and row["name"], "invalid cover statement")
        field, label = COVER_HITS[row["kind"]]
        position = place(row, names)
        require(whole(row.get(field)) and (row["name"], *row["source"]) not in seen, "a cover statement is invalid or listed twice")
        seen.add((row["name"], *row["source"]))
        points.append({"kind": "user", "hierarchy": row["name"], "label": label, **position, "group": None})
        counts.append(row[field])
    require(points, "no functional coverage points")
    return points, counts


def code_section(data):
    code = data.get("code")
    require(code is not None, "the file has no code coverage. Run kirimasim with --code-coverage")
    require(isinstance(code, dict) and code.get("definitions") in CODE_DEFINITIONS,
            f"unknown code coverage definitions {code.get('definitions') if isinstance(code, dict) else code!r}; "
            f"this tool knows {', '.join(CODE_DEFINITIONS)}")
    require(isinstance(code.get("kinds"), list) and code["kinds"] and all(kind in PLAN_KINDS for kind in code["kinds"])
            and isinstance(code.get("scopes"), list) and code["scopes"] and all(isinstance(name, str) for name in code["scopes"]),
            "invalid kinds or scopes of the code coverage")
    require(all(isinstance(code.get(key), list) and all(isinstance(row, dict) for row in code[key])
                for key in ("points", "unmeasured")), "invalid lists of code points")
    return code


def code_kind(kind, arm):
    """The kind of the plan for a row, and whether a goal counts it. A masked, unknown or skipped term did not decide its
    expression, and an unknown or other value is no state that the design names."""
    if kind == "expression":
        return "expr", arm.partition("@")[0] in ("true", "false")
    if kind == "fsm":
        return ("fsm_arc" if arm.startswith("arc@") else "fsm_state"), not arm.endswith(("@other", "@unknown"))
    return kind, True


def code_rows(code, names):
    points, seen = [], set()
    for row in code["points"]:
        require(row["kind"] in code["kinds"] and isinstance(row["instance"], str) and row["instance"] and whole(row["ordinal"])
                and isinstance(row["arm"], str), "invalid code point")
        position = place(row, names)
        require(row["source"][0] < len(names) and names[row["source"][0]],
                f"the source of {row['instance']} has no name. Run kirimasim with --coverage-root at the project")
        identity = (row["kind"], row["instance"], position["source"], position["line"], position["column"], row["ordinal"], row["arm"])
        require(identity not in seen, "a code point is listed twice")
        seen.add(identity)
        kind, counted = code_kind(row["kind"], row["arm"])
        points.append({"kind": kind, "hierarchy": row["instance"], **position, "label": row["arm"] or "statement",
                       "id": sha256(json.dumps(identity, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest(),
                       "counted": counted})
    require(points, "no code points")
    return points


def unmeasured_rows(code, names):
    """How many rows of each instance, file and reason kirimasim lists as unmeasured. Rows of no instance are in no scope."""
    found = Counter()
    for row in code["unmeasured"]:
        require(row["kind"] in PLAN_KINDS and isinstance(row["instance"], str) and isinstance(row["reason"], str),
                "invalid unmeasured row")
        source = place(row, names)["source"]
        for kind in PLAN_KINDS[row["kind"]] if row["instance"] else ():
            found[kind, row["instance"], source, row["reason"]] += 1
    return [{"kind": kind, "hierarchy": instance, "source": source, "reason": reason, "rows": number}
            for (kind, instance, source, reason), number in sorted(found.items())]


def observe(run, directory, out, manifest, observation, files, part, declared=()):
    """One observation for each configuration of a manifest, with the counted cases by their path. The manifest of a runner
    serves both kinds of coverage. For the code, declared has the builds that the test may measure."""
    configurations, versions = {}, set()
    cases = read_cases(manifest)
    unknown = sorted({case["configuration"] for case in cases} - set(declared)) if declared else []
    require(not unknown, f"the manifest names the build {', '.join(unknown)}, which code_coverage does not declare")
    for case in cases:
        configuration = case["configuration"]
        row, sources = configurations.setdefault(configuration, (observation(run, configuration, None, "kirimasim"), {}))
        credited = not run.wave and run.klass == case["result"] == "pass" and case["kind"] == "functional"
        entry = {**case, "path": None, "sha256": None, "fingerprint": None, "eligible": credited, "point_set": None, "counts": []}
        row["cases"].append(entry)
        try:
            found = files.read(out, file_inside(out, case["run"]))
            versions.update({found["version"]} - {None})
            require(found["error"] is None, found["error"])
            path = found["path"]
            entry.update(path=path.relative_to(directory).as_posix(), sha256=found["sha256"], fingerprint=found["fingerprint"])
            require(path not in sources, "two cases of the configuration name one coverage file")
            require(isinstance(found[part], tuple), found[part])
            entry["point_set"], entry["counts"] = found[part]
        except (OSError, ValueError) as error:
            row["errors"].append(f"{case['case']}: {error}")
            row["incomplete"] |= credited
        else:
            if credited:
                sources[path] = entry
    for row, sources in configurations.values():
        if len(versions) == 1:
            row["version"] = next(iter(versions))
        elif versions:
            row["errors"].append(f"the cases ran on different versions: {', '.join(sorted(versions))}")
            row["incomplete"] = not run.wave and run.klass == "pass"
            sources.clear()
    return configurations


def measure(observations, sources, part):
    """The point set, the summed counts, the design and an error of the passing cases of one scope."""
    cases = [case for index, _ in observations for case in sources[index].values()]
    if any(row["incomplete"] for _, row in observations) or not cases:
        return None, [], None, None
    if len({case["path"] for case in cases}) != len(cases):
        return None, [], None, "a coverage file was reused by different primary attempts"
    designs = {case["fingerprint"] for case in cases}
    if len(designs) != 1:
        return None, [], None, "different designs or measuring options in the scope"
    design = designs.pop()
    sets = {case["point_set"] for case in cases}
    if len(sets) != 1:
        return None, [], design, ("the runs list different covergroup instances" if part == "functional" else
                                  "the runs measured different kinds, scopes or points")
    counts = [sum(values) for values in zip(*(case["counts"] for case in cases))]
    if max(counts) > LARGEST:
        if part == "functional":
            return None, [], design, "a sum of hits is beyond 64 bits"
        counts = [min(count, LARGEST) for count in counts]
    return sets.pop(), counts, design, None


def belongs(point, selector, name):
    if selector == "cover":
        return point["kind"] == "user" and point["hierarchy"] == name
    return point["group"] == name and point["counted"]


def evaluate(points, counts, selector, name, required):
    """The status, the reached number and the total of a goal. A bin is reached at its own at_least."""
    found = [(point, count) for point, count in zip(points, counts) if belongs(point, selector, name)]
    if not found or (selector == "cover" and len(found) != 1):
        return "not measured", None, None
    if selector == "cover":
        hits = found[0][1]
        return ("reached" if hits >= required else "not reached"), hits, None
    covered, total = sum(count >= point["at_least"] for point, count in found), len(found)
    return ("reached" if covered * 100 >= total * required else "not reached"), covered, total


def notes(points, groups):
    """What a reader has to know about the groups of the goals before trusting a sum over several runs."""
    instances = defaultdict(set)
    for point in points:
        if point["group"] in groups:
            instances[point["group"]].add((point["instance"], point["named"]))
    return [f"{group}: only the order of construction tells its {len(found)} instances apart. Give each an option.name"
            for group, found in sorted(instances.items()) if len(found) > 1 and not all(named for _, named in found)]


def goal_points(points, goal):
    """The numbers of the points that lie in the kind, the scope and the sources of a code goal, counted or not."""
    fits = selector(goal["scope"], goal.get("sources", ()))
    for number, point in enumerate(points):
        if point["kind"] == goal["kind"] and fits(point["hierarchy"], point["source"]):
            yield number


def score(points, counts, measured, goal, excluded):
    """The numbers of a code goal before and after the exclusions, what is shown apart from them, and why there are none."""
    kind, scope = goal["kind"], goal["scope"]
    apart, unmeasured = defaultdict(lambda: [0, 0]), Counter()
    total = counted = raw_total = raw_counted = 0
    left_out, note = [], None
    if not any(scope == name or scope.startswith(f"{name}.") for name in measured["scopes"]):
        note = f"the runs measured only {', '.join(measured['scopes'])}"
    elif kind not in measured["kinds"]:
        note = f"the runs did not measure {kind}"
    else:
        for number in goal_points(measured["unmeasured"], goal):
            row = measured["unmeasured"][number]
            unmeasured[row["reason"]] += row["rows"]
        for number in goal_points(points, goal):
            point, hit = points[number], counts[number] > 0
            if not point["counted"]:
                name, _, value = point["label"].partition("@")
                numbers = apart[name if kind == "expr" else value]
                numbers[0] += hit
                numbers[1] += 1
                continue
            raw_total += 1
            raw_counted += hit
            if point["id"] in excluded:
                left_out.append(point["id"])
            else:
                total += 1
                counted += hit
        if not total:
            note = "every point is excluded" if raw_total else "no point lies in the scope and the sources"
    status = "not measured" if not total else ("reached" if counted * 100 >= total * goal["required"] else "not reached")
    return {"status": status, "raw_total": raw_total, "raw_counted": raw_counted, "total": total, "counted": counted,
            "excluded": left_out, "apart": dict(apart), "unmeasured": dict(unmeasured), "note": note}


def number_sets(data, rows):
    """Keep the point sets that the evidence names, numbered in the order of their first use."""
    order = {}
    for entry in [*data["measurements"], *(case for row in data["observations"] for case in row["cases"])]:
        if entry.get("point_set") is not None:
            entry["point_set"] = order.setdefault(entry["point_set"], len(order))
    data["point_sets"] = [rows[number] for number in order]
