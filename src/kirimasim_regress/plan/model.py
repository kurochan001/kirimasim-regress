# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The checks across a plan, its normalized form, its JSON and its digest (docs/notes/m1a-proposal.md).

The checks of single values are made as the plan is read (read.py); these are
the checks that need the whole plan: names used twice, builds that a test
names, names in braces against the configuration, and the warnings.
"""

import hashlib
import json
import unicodedata
from pathlib import Path

from kirimasim_regress.plan import layout as L
from kirimasim_regress.plan import values as v
from kirimasim_regress.plan.read import SCHEMA
from kirimasim_regress.plan.rtl_goals import KINDS

# Where each reserved name in braces is filled by the tool (docs/notes/m1a-proposal.md, "Names in braces").
TEMPLATES = {"input_arg": {"name", "path"}, "param_arg": {"name", "value"}, "seed_arg": {"seed"}}
PATH_FIELDS = ("args", "path", "cwd", "interpreter", "script")


def effective(test, defaults):
    """A test with each key it does not set taken from the defaults; params and env merged key by key."""
    merged = {key: value for key, value in defaults.items() if key != "first_seed"}
    for key, value in test.items():
        if key in ("params", "env", "inputs", "input_copy") and isinstance(merged.get(key), dict):
            merged[key] = {**merged[key], **value}
        elif key == "pass" and isinstance(merged.get("pass"), dict):
            merged["pass"] = {**merged["pass"], **value}
        else:
            merged[key] = value
    return merged


def check_exit_codes(merged, label, here, problems):
    """Each exit code of a runner script has one meaning: pass, error or a failed build."""
    lists = (merged.get("pass", {}).get("exit_codes", [0]), merged.get("error_exit_codes", []),
             merged.get("build_exit_codes", []))
    for code in sorted({code for codes in lists for code in codes if sum(code in other for other in lists) > 1}):
        problems.error(here, f"{label}: the exit code {code} stands in more than one of pass.exit_codes, "
                             "error_exit_codes and build_exit_codes")


def seed_list(test, defaults):
    """The seeds of a test's runs, or [None] for one run without a seed."""
    seeds = effective(test, defaults).get("seeds")
    if seeds is None:
        return [None]
    if isinstance(seeds, list):
        return seeds
    first = defaults.get("first_seed", 1)
    return list(range(first, first + seeds))


def tests(model):
    for i, item in enumerate(model["item"]):
        for j, test in enumerate(item.get("test", [])):
            yield i, j, item, test


def references(model):
    """The defining item and exact test name of every reference, in the plan's order."""
    if not any(item.get("uses") for item in model["item"]):
        return
    owners = {test["name"].casefold(): (item["id"], test["name"]) for _, _, item, test in tests(model)}
    for item in model["item"]:
        for name in item.get("uses", []):
            yield item["id"], owners[name.casefold()]


def consumers(model):
    """The items that get credit for each shared test. Every other test has only its owner."""
    result = {}
    for borrower, (owner, name) in references(model):
        result.setdefault(name, [owner]).append(borrower)
    return result


def check_model(plan, problems, named_paths=None, root=None):
    """The checks that need the whole plan. named_paths is None when no configuration was read."""
    model, place = plan.model, plan.place
    if "name" not in model["plan"]:
        problems.error(place("plan"), "plan: the plan needs a name")
    builds = {}
    for i, build in enumerate(model["build"]):
        for key in ("name", "simulator"):
            if key not in build:
                problems.error(place("build", i), f"build {i + 1}: the build needs {key}")
        if "name" in build:
            if build["name"].casefold() in builds:
                problems.error(place("build", i), f"the build name {build['name']} is used twice")
            builds[build["name"].casefold()] = build
        for key in ("files", "options", "design_inputs"):
            for word in build.get(key, []):
                check_braces(word, f"build {build.get('name', i + 1)}: {key}", set(), place("build", i),
                             problems, named_paths)
    ids, names = {}, {}
    for i, item in enumerate(model["item"]):
        if "id" not in item:
            problems.error(place("item", i), f"item {i + 1}: the item needs an ID")
        elif item["id"].casefold() in ids:
            problems.error(place("item", i), f"the item ID {item['id']} is used twice")
        else:
            ids[item["id"].casefold()] = item
        if not item.get("test") and not item.get("uses"):
            problems.warning(place("item", i), f"item {item.get('id', i + 1)}: the item has no test")
        if "coverage" in item and not item["coverage"].get("goals"):
            problems.warning(place("item", i), f"item {item.get('id', i + 1)}: coverage has no goals")
    for i, j, item, test in tests(model):
        here = place("item", i, "test", j)
        label = f"item {item.get('id', i + 1)}, test {test.get('name', j + 1)}"
        if "name" not in test:
            problems.error(here, f"{label}: the test needs a name")
        elif test["name"].casefold() in names:
            problems.error(here, f"the test name {test['name']} is used twice")
        else:
            names[test["name"].casefold()] = test
        if ("build" in test) == ("script" in test):
            problems.error(here, f"{label}: a test has either a build or a script")
        elif "build" in test and test["build"].casefold() not in builds:
            problems.error(here, f"{label}: the build {test['build']} is not defined")
        merged = effective(test, model["defaults"])
        if "log_coverage" in test and "script" not in test:
            problems.error(here, f"{label}: log_coverage is for runner scripts")
        if "functional_coverage" in test and "script" not in test:
            problems.error(here, f"{label}: functional_coverage is for runner scripts")
        if "code_coverage" in test and "script" not in test:
            problems.error(here, f"{label}: code_coverage is for runner scripts")
        if "measurements" in test and "script" not in test:
            problems.error(here, f"{label}: measurements is for runner scripts")
        if "formal" in test and "script" not in test:
            problems.error(here, f"{label}: formal is for runner scripts")
        if "experiment" in test and "script" not in test:
            problems.error(here, f"{label}: experiment is for runner scripts")
        if "first_error_pattern" in test and "script" not in test:
            problems.error(here, f"{label}: first_error_pattern is for runner scripts")
        for key in ("error_exit_codes", "build_exit_codes"):
            if key in test and "script" not in test:
                problems.error(here, f"{label}: {key} is for runner scripts")
        if "script" in test:
            check_exit_codes(merged, label, here, problems)
        if "timeout" not in merged:
            problems.warning(here, f"{label}: the test has no time limit")
        if merged.get("params") and "param_arg" not in merged:
            problems.warning(here, f"{label}: the test has parameters and no rule to pass them (param_arg)")
        unpassed = [kind for kind in merged.get("inputs", {}) if kind not in merged.get("input_copy", {})]
        if unpassed and "input_arg" not in merged:
            problems.warning(here, f"{label}: the settings files {', '.join(unpassed)} have no rule to pass them "
                                   "(input_arg or input_copy)")
        if "known_issue" in merged and "known_error" not in merged:
            problems.warning(here, f"{label}: known_issue without known_error makes every failure of the test known")
        if "skip" in merged and "known_issue" in merged:
            problems.warning(here, f"{label}: the test has both skip and known_issue; skip wins")
        check_test_braces(merged, label, here, problems, named_paths)
        if root is not None:
            for kind, path in merged.get("inputs", {}).items():
                filled = fill_paths(path, named_paths)
                if filled is not None and not (Path(root) / filled).exists():
                    problems.warning(here, f"{label}: the settings file {kind} ({filled}) does not exist yet")
    for i, item in enumerate(model["item"]):
        seen = set()
        for name in item.get("uses", []):
            key = name.casefold()
            if key not in names:
                problems.error(place("item", i), f"uses: unknown test {name}")
            elif names[key] in item.get("test", []):
                problems.error(place("item", i), f"uses: cannot refer to the item's own test {name}")
            elif key in seen:
                problems.error(place("item", i), f"uses: {name} is listed twice")
            seen.add(key)
    coverage = model.get("coverage", {})
    limits = L.EXPLORATION_FIELDS.keys() & coverage.keys()
    if limits and limits != L.EXPLORATION_FIELDS.keys():
        problems.error(place("coverage"), "coverage: set explore_rounds, explore_seeds and explore_time together")
    if coverage.get("code") or coverage.get("exclude"):
        declared = {build["name"] for build in builds.values()}
        declared.update(name for _, _, _, test in tests(model) for name in test.get("code_coverage", {}).get("builds", []))
        for key, fields in (("code", KINDS), ("exclude", ("point",))):
            seen = set()
            for index, row in enumerate(coverage.get(key, [])):
                here = place("coverage", key, index)
                if row["build"] not in declared:
                    problems.error(here, f"coverage.{key}: unknown coverage build {row['build']}")
                for field in fields:
                    if field not in row:
                        continue
                    # Two goals for one scope can differ in the sources that they count.
                    identity = ((row["build"], row["scope"], *row.get("sources", []), field) if key == "code"
                                else (row["build"], row["point"]))
                    if identity in seen:
                        problems.error(here, f"coverage.{key}: duplicate {' / '.join(identity)}")
                    seen.add(identity)


def check_braces(value, label, allowed, place, problems, named_paths):
    try:
        found = v.brace_names(value)
    except ValueError as error:
        problems.error(place, f"{label}: {error}")
        return
    for name in found:
        if name in v.RESERVED:
            if name not in allowed:
                where = ", ".join(field for field, names in TEMPLATES.items() if name in names)
                problems.error(place, f"{label}: {{{name}}} is filled by the tool only in {where}")
        elif named_paths is not None and name not in named_paths:
            problems.error(place, f"{label}: the configuration does not define the path {{{name}}}")


def check_test_braces(test, label, place, problems, named_paths):
    for field in PATH_FIELDS:
        values = test.get(field, [])
        for value in values if isinstance(values, list) else [values]:
            check_braces(value, f"{label}: {field}", set(), place, problems, named_paths)
    for field in ("env", "inputs"):
        for key, value in test.get(field, {}).items():
            check_braces(value, f"{label}: {field}.{key}", set(), place, problems, named_paths)
    for field, allowed in TEMPLATES.items():
        if field in test:
            check_braces(test[field], f"{label}: {field}", allowed, place, problems, named_paths)


def fill_paths(value, named_paths):
    try:
        names = v.brace_names(value)
    except ValueError:
        return None
    if any(name not in (named_paths or {}) for name in names):
        return None
    return v.fill(value, named_paths or {})


def normal_text(value):
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n"))
    if isinstance(value, list):
        return [normal_text(entry) for entry in value]
    if isinstance(value, dict):
        return {normal_text(key): normal_text(entry) for key, entry in value.items()}
    return value


def ordered(table, order):
    out = {key: table[key] for key in order if key in table}
    out.update({key: table[key] for key in sorted(table) if key not in out})
    return out


def normalize(model):
    """The plan in its normalized form: keys in a fixed order, text in NFC with LF line breaks."""
    model = normal_text(model)

    def tables(fields):
        # The keys of a table have no order of their own: a workbook gives them by column, TOML as written.
        for key in ("params", "inputs", "env", "input_copy", "source"):
            if isinstance(fields.get(key), dict):
                fields[key] = dict(sorted(fields[key].items()))
        return fields

    def test_form(test):
        test = tables(dict(test))
        if "pass" in test:
            test["pass"] = ordered(test["pass"], L.PASS_ORDER)
        return ordered(test, L.TEST_ORDER)

    defaults = tables(dict(model["defaults"]))
    if "pass" in defaults:
        defaults["pass"] = ordered(defaults["pass"], L.PASS_ORDER)
    out = {"schema": SCHEMA, "plan": ordered(tables(dict(model["plan"])), L.PLAN_ORDER)}
    if defaults:
        out["defaults"] = ordered(defaults, L.DEFAULT_ORDER)
    if model.get("coverage"):
        out["coverage"] = dict(sorted(model["coverage"].items()))
    if model.get("triage"):
        out["triage"] = model["triage"]
    if model["build"]:
        out["build"] = [ordered(build, L.BUILD_ORDER) for build in model["build"]]
    out["item"] = [ordered({**item, "test": [test_form(test) for test in item.get("test", [])]}, L.ITEM_ORDER)
                   for item in model["item"]]
    return out


def to_json(model):
    return json.dumps(normalize(model), indent=2, ensure_ascii=False) + "\n"


def digest(model):
    return hashlib.sha256(to_json(model).encode("utf-8")).hexdigest()
