#!/usr/bin/env python3
# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Write a kirimasim-regress plan for the pure-Icarus simulation examples
of lsi-verification-handbook.

It reads tools/regressions.json of a checkout of
https://github.com/kurochan001/lsi-verification-handbook, selects the same
examples as that repository's tools/run_kirimasim_examples.py (kind
"simulation" whose tools are exactly iverilog and vvp), expands each
configuration matrix, and writes one test per configuration. Test names and
arguments follow that repository's tools/run_regression.py, so that results can
be compared job by job.

With --examples uvm it selects instead the simulation examples that need only
Verilator, make, a C++ compiler and the UVM library. Their plan writes
{uvm_home} for the place of that library, which differs between machines.

With --examples spice it selects the simulation examples that run ngspice, alone
or with Icarus Verilog or Verilator. Their runners find the pinned ngspice
through the command lsi-ngspice-config, which has to come first in PATH.

With --examples formal it selects the formal examples that run on the pinned
YoWASP tools, as tools/run_regression.py --suite formal does, without a child
that its parent runs and without those that need OSS CAD Suite. Each test runs
through formal_manifest.py, which writes the formal manifest of M8 from the
runner's summary, and records every check without a rule. The plan writes
{formal_python} for the Python that has the pinned tools, {formal_manifest} for
formal_manifest.py and {rdl_python} for the Python with the SystemRDL compiler;
the configuration file of kirimasim-regress says where they are.

Each test carries the time limits of tools/run_regression.py: a job limit of
10800 s and no limit for each command, unless --job-timeout, --command-timeout,
--child-timeout or --build-timeout give those of a reference run.

The plan is written as an Excel workbook (which needs openpyxl), as JSON (the
form for plans that tools generate) or as TOML, by the suffix of --out. The
workbook follows the generic layout of docs/PLAN.md. The plan schema and the
layout are drafts and may change.

    python3 examples/lsi-verification-handbook/make_plan.py \
        --lsi ../lsi-verification-handbook --out lsi-smoke.xlsx
"""

import argparse
import hashlib
import io
import itertools
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

TOOLS = {"iverilog", "vvp"}
# The commands of the pinned YoWASP packages and Z3 that the corpus's formal examples use.
FORMAL_TOOLS = {"yowasp-sby", "yowasp-yosys", "yowasp-yosys-smtbmc", "yowasp-yosys-witness", "z3"}
FORMAL_OPTIONS = {"timeout", "formal-python", "rdl-python", "formal-timeout", "child-timeout"}
# The sets of examples that --examples chooses: the name of the plan, and which
# simulation entries belong. The UVM set is the entries that need only Verilator,
# make, a C++ compiler and the UVM library, whose place they take as --uvm-home.
SETS = {
    "icarus": ("lsi-verification-handbook pure-Icarus simulation examples",
               lambda entry: set(entry["tools"]) == TOOLS),
    "uvm": ("lsi-verification-handbook UVM examples on Verilator",
            lambda entry: (set(entry["tools"]) == {"c++", "make", "verilator"}
                           and "uvm-home" in entry["options"]
                           and set(entry["options"]) <= {"timeout", "build-timeout", "uvm-home"})),
    "spice": ("lsi-verification-handbook examples with ngspice",
              lambda entry: ("lsi-ngspice-config" in entry["tools"]
                             and set(entry["tools"]) <= {"lsi-ngspice-config", "iverilog", "vvp",
                                                         "verilator", "make", "c++"})),
    "formal": ("lsi-verification-handbook formal examples on YoWASP",
               lambda entry: set(entry["tools"]) <= FORMAL_TOOLS and set(entry["options"]) <= FORMAL_OPTIONS),
}
# The kind of registry entry that each set takes.
KINDS = {"icarus": "simulation", "uvm": "simulation", "spice": "simulation", "formal": "formal"}
# How a formal test runs: through the wrapper that writes formal.json from the runner's summary.
FORMAL_INTERPRETER = "{formal_python} {formal_manifest} --python {formal_python}"
MAX_SEED = 2**31 - 4  # tools/run_regression.py accepts this upper bound.
JOB_TIMEOUT = 10800  # The default of --job-timeout in tools/run_regression.py, in seconds.
# The limits that tools/run_regression.py passes to a runner as its own arguments,
# in that runner's order, when the registry entry lists the option.
RUNNER_LIMITS = ("child-timeout", "build-timeout")
# The runner options that this generator writes as tools/run_regression.py does. That
# runner also passes others, such as --python, which a plan here would lack.
OPTIONS = {"timeout", "uvm-home", "formal-python", "rdl-python", *RUNNER_LIMITS}
# The runner options that tools/run_regression.py passes only when it is given a
# value, as this generator does not: the runner then keeps its own default.
UNWRITTEN = {"formal-timeout"}
# The headings of the generic workbook layout in docs/PLAN.md and docs/PLAN.ja.md.
# Both languages name the same columns. Other fields keep their key as the heading.
HEADINGS = {
    "en": {"id": "ID", "title": "Title", "test": "Test", "script": "Script", "args": "Args",
           "seeds": "Seeds", "pass.exit_codes": "Pass exit codes", "formal": "Formal", "field": "Field", "value": "Value"},
    "ja": {"id": "ID", "title": "項目", "test": "テスト", "script": "スクリプト", "args": "引数",
           "seeds": "種", "pass.exit_codes": "合格の終了コード", "formal": "フォーマル", "field": "フィールド", "value": "値"},
}


def toml_string(value):
    """Quote a TOML basic string, escaping control characters and DEL."""
    return json.dumps(str(value), ensure_ascii=False).replace("\x7f", r"\u007f")


def toml_list(values):
    return "[" + ", ".join(toml_string(v) for v in values) + "]"


def select(registry, examples="icarus"):
    """The examples of a set, sorted by id.

    The set "icarus" is what run_kirimasim_examples.py selects.
    """
    version = registry.get("schema_version") if isinstance(registry, dict) else None
    if type(version) is not int or version != 1:
        raise ValueError("expected registry schema_version 1")
    entries = registry.get("examples")
    if not isinstance(entries, list) or not entries:
        raise ValueError("expected a nonempty list of registry examples")
    selected = []
    seen = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError(f"examples[{index}] must be an object")
        for key in ("id", "kind", "script"):
            if not isinstance(entry.get(key), str) or not entry[key]:
                raise ValueError(f"examples[{index}].{key} must be a nonempty string")
        name = entry["id"]
        if name in (".", "..") or not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
            raise ValueError(f"invalid example id: {name!r}")
        if name in seen:
            raise ValueError(f"duplicate example id: {name}")
        seen.add(name)
        if "summary" in entry and not isinstance(entry["summary"], str):
            raise ValueError(f"{name}.summary must be a string")
        for key in ("tools", "options"):
            values = entry.get(key)
            if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
                raise ValueError(f"{name}.{key} must be a list of strings")
        if entry["kind"] == KINDS[examples] and SETS[examples][1](entry):
            selected.append(entry)
    if examples == "formal":
        # A child of a selected parent runs inside that parent, and
        # tools/run_regression.py --suite formal does not run it on its own.
        owned = {child for entry in selected for child in (entry.get("children") or {})}
        selected = [entry for entry in selected if entry["id"] not in owned]
    return sorted(selected, key=lambda e: e["id"])


def configurations(entry):
    matrix = entry.get("matrix", {})
    if not isinstance(matrix, dict):
        raise ValueError(f"{entry['id']}.matrix must be an object")
    for key, values in matrix.items():
        if not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", key):
            raise ValueError(f"{entry['id']}: invalid matrix key {key!r}")
        if not isinstance(values, list) or not values:
            raise ValueError(f"{entry['id']}.matrix.{key} must be a nonempty list of integers or strings")
        for value in values:
            if type(value) not in (int, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", str(value)):
                raise ValueError(f"{entry['id']}.matrix.{key}: invalid matrix value {value!r}")
        if len(set(map(str, values))) != len(values):
            raise ValueError(f"{entry['id']}.matrix.{key} has duplicate values")
    for values in itertools.product(*matrix.values()):
        yield dict(zip(matrix, values))


def test_name(entry, configuration):
    """The job identity of run_regression.py: id, then -<key><value> per key."""
    return entry["id"] + "".join(f"-{k}{v}" for k, v in configuration.items())


def test_args(entry, configuration, profile, seed, limits=None):
    args = []
    if entry.get("profile"):
        args += ["--profile", profile]
        if seed is not None:
            args += ["--seed", str(seed)]
    for key, value in configuration.items():
        args += [f"--{key}", str(value)]
    if "uvm-home" in entry["options"]:
        # The place of the UVM library differs between machines: the plan names it,
        # and the configuration file of kirimasim-regress says where it is.
        args += ["--uvm-home", "{uvm_home}"]
    if "formal-python" in entry["options"]:
        args += ["--formal-python", "{formal_python}"]
    if "rdl-python" in entry["options"]:
        args += ["--rdl-python", "{rdl_python}"]
    for name in RUNNER_LIMITS:
        if (limits or {}).get(name) is not None and name in entry["options"]:
            args += [f"--{name}", str(float(limits[name]))]  # as tools/run_regression.py writes it
    return args


def check_seconds(name, value, required=False):
    if value is None and not required:
        return
    if type(value) is not int or value <= 0:
        raise ValueError(f"--{name} must be a whole number of seconds greater than 0")


def source_commit(root):
    # A Git hook can pass the calling repository's work tree and ref locations.
    env = os.environ.copy()
    for key in ("GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_NAMESPACE"):
        env.pop(key, None)
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "--git-dir=.git", "rev-parse", "--verify", "HEAD"],
            capture_output=True, text=True, check=True, env=env)
    except (OSError, subprocess.CalledProcessError):
        return ""
    return result.stdout.strip()


def make_plan(registry, *, profile, seed, registry_sha256, commit, examples="icarus",
              job_timeout=JOB_TIMEOUT, command_timeout=None, child_timeout=None, build_timeout=None,
              record_seed=False):
    """The plan as a dictionary of the plan schema (the draft of docs/PLAN.md).

    The time limits are in seconds. job_timeout is each test's `timeout`;
    command_timeout is its `command_timeout`, which the tool passes through
    `timeout_arg`; child_timeout and build_timeout go into the arguments of the
    runners that take them, as tools/run_regression.py passes them.
    """
    if type(seed) is not int or not 0 <= seed <= MAX_SEED:
        raise ValueError(f"--seed must be an integer between 0 and {MAX_SEED}")
    check_seconds("job-timeout", job_timeout, required=True)
    limits = {"command-timeout": command_timeout, "child-timeout": child_timeout,
              "build-timeout": build_timeout}
    for name, value in limits.items():
        check_seconds(name, value)
    selected = select(registry, examples)
    if not selected:
        raise ValueError(f"the registry has no examples of the set {examples!r}")
    for entry in selected:
        other = sorted(set(entry["options"]) - OPTIONS - UNWRITTEN)
        if other:
            raise ValueError(f"{entry['id']} takes " + ", ".join("--" + o for o in other)
                             + ", which tools/run_regression.py can pass and make_plan.py does not write")
    literal_seed = None if record_seed else seed
    items = []
    test_names = set()
    for entry in selected:
        item = {"id": entry["id"]}
        if entry.get("summary"):
            item["title"] = entry["summary"]
        item["test"] = []
        for configuration in configurations(entry):
            name = test_name(entry, configuration)
            if name in test_names:
                raise ValueError(f"duplicate test name: {name}")
            test_names.add(name)
            test = {
                "name": name,
                "script": entry["script"],
                "args": test_args(entry, configuration, profile, literal_seed, limits),
                "timeout": f"{job_timeout}s",
                "out_arg": "--out",
            }
            if record_seed and entry.get("profile"):
                test["seeds"] = [seed]
                test["seed_arg"] = "--seed={seed}"
            if "timeout" in entry["options"]:
                test["timeout_arg"] = "--timeout"
                if command_timeout is not None:
                    test["command_timeout"] = f"{command_timeout}s"
            test["junit"] = "junit.xml"
            test["pass"] = {"exit_codes": [0]}
            if examples == "formal":
                test["interpreter"] = FORMAL_INTERPRETER
                test["formal"] = {"manifest": "formal.json"}
            item["test"].append(test)
        items.append(item)
    defaults = shared_defaults(items)
    return {
        "plan": {
            "name": SETS[examples][0],
            # How the plan was generated (docs/notes/m1a-proposal.md, "The model of a plan").
            "source": {
                "repository": "https://github.com/kurochan001/lsi-verification-handbook",
                "commit": commit,
                "registry": "tools/regressions.json",
                "registry_sha256": registry_sha256,
                "profile": profile,
                "seed": seed,
            },
        },
        **({"defaults": defaults} if defaults else {}),
        "item": items,
    }


# The fields that stand once in the defaults when every test gives them the same value.
SHARED = ("timeout", "out_arg", "timeout_arg", "command_timeout", "junit", "seeds", "seed_arg", "pass", "interpreter")
# The fields that stay with each test, as the plan allows them only there.
OWN = ("formal",)


def shared_defaults(items):
    """Move each field that every test gives the same value into the defaults, as docs/PLAN.md says."""
    tests = [test for item in items for test in item["test"]]
    defaults = {}
    for key in SHARED:
        if tests and all(key in test and test[key] == tests[0][key] for test in tests):
            defaults[key] = tests[0][key]
            for test in tests:
                del test[key]
    return defaults


def counts(plan):
    return len(plan["item"]), sum(len(i["test"]) for i in plan["item"])


def to_json(plan):
    return json.dumps(plan, indent=2, ensure_ascii=False) + "\n"


def to_toml(plan):
    """TOML for this plan's shape; the standard library reads TOML but does not write it."""
    head, source = plan["plan"], plan["plan"]["source"]
    lines = [
        "# Generated by kirimasim-regress examples/lsi-verification-handbook/make_plan.py",
        "# Do not edit; generate again from the registry instead.",
    ]
    if not plan["item"]:
        lines.append("item = []")
    lines += [
        "",
        "[plan]",
        f"name = {toml_string(head['name'])}",
        "",
        "[plan.source]",
    ] + [f"{k} = {v if type(v) is int else toml_string(v)}" for k, v in source.items()]
    if plan.get("defaults"):
        lines += ["", "[defaults]"] + toml_fields(plan["defaults"], "")
    for item in plan["item"]:
        lines += ["", "[[item]]", f"id = {toml_string(item['id'])}"]
        if "title" in item:
            lines.append(f"title = {toml_string(item['title'])}")
        if not item["test"]:
            lines.append("test = []")
        for test in item["test"]:
            lines += ["", "  [[item.test]]"]
            for key in ("name", "script"):
                lines.append(f"  {key} = {toml_string(test[key])}")
            lines.append(f"  args = {toml_list(test['args'])}")
            lines += toml_fields(test, "  ")
            if "formal" in test:
                lines.append(f"  formal = {{ manifest = {toml_string(test['formal']['manifest'])} }}")
    return "\n".join(lines) + "\n"


def toml_fields(table, indent):
    """The shared fields of a test or of the defaults, in the order of SHARED."""
    lines = []
    for key in SHARED:
        if key == "pass" and key in table:
            codes = ", ".join(str(c) for c in table["pass"]["exit_codes"])
            lines.append(f"{indent}pass.exit_codes = [{codes}]")
        elif key == "seeds" and key in table:
            lines.append(f"{indent}seeds = {json.dumps(table[key])}")
        elif key in table:
            lines.append(f"{indent}{key} = {toml_string(table[key])}")
    return lines


def exit_codes_cell(codes):
    """One code as a number; several as text separated by `;`, as in a workbook cell."""
    return codes[0] if len(codes) == 1 else "; ".join(str(c) for c in codes)


def workbook_cell(key, value):
    if key == "pass" and value is not None:
        return exit_codes_cell(value["exit_codes"])
    if key in ("seeds", "formal") and value is not None:
        return json.dumps(value)
    return value


def workbook_sheets(plan, headings="en"):
    """The rows of each sheet, in the generic workbook layout (the draft of docs/PLAN.md).

    `plan` has one row per test; a row with an empty ID belongs to the item above.
    A field that every test gives the same value stands in `defaults`, and a field
    that differs between tests has a column of its own name. `about` holds the
    plan's name and where the plan came from. The headings are English or Japanese;
    the names of the sheets and of the fields are the same in both.
    """
    names = HEADINGS[headings]
    head, source = plan["plan"], plan["plan"]["source"]
    tests = [test for item in plan["item"] for test in item["test"]]
    fields = {("pass.exit_codes" if key == "pass" else key):
              [workbook_cell(key, test.get(key)) for test in tests]
              for key in SHARED + OWN}
    shared = {("pass.exit_codes" if key == "pass" else key):
              workbook_cell(key, value)
              for key, value in plan.get("defaults", {}).items()}
    columns = [key for key, values in fields.items() if any(v is not None for v in values)]
    rows = [[names[key] for key in ("id", "title", "test", "script", "args")]
            + [names.get(key, key) for key in columns]]
    position = iter(range(len(tests)))
    for item in plan["item"]:
        label = [item["id"], item.get("title")]
        if not item["test"]:
            rows.append(label)
        for test in item["test"]:
            index = next(position)
            rows.append(label + [test["name"], test["script"], shlex.join(test["args"])]
                        + [fields[key][index] for key in columns])
            label = [None, None]
    pair = [names["field"], names["value"]]
    return {
        "plan": rows,
        "defaults": [pair] + [[key, value] for key, value in shared.items()],
        "about": [pair, ["name", head["name"]]] + [["source." + key, value] for key, value in source.items()],
    }


# What a workbook gives back as it was written: the characters of XML 1.0 without the
# carriage return, which XML turns into a line feed, and at most the 32,767 characters
# that Excel allows in a cell.
WORKBOOK_TEXT = re.compile("[^\t\n\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
CELL_LIMIT = 32767


def check_workbook_text(value):
    character = WORKBOOK_TEXT.search(value)
    if character:
        kind = "control character" if character.group() < " " else "character"
        raise ValueError(f"a workbook cannot hold this {kind}: {character.group()!r} in {value[:80]!r}")
    if len(value) > CELL_LIMIT:
        raise ValueError(f"a workbook cell holds at most {CELL_LIMIT} characters: {value[:80]!r}...")


def to_xlsx(plan, headings="en"):
    """The plan as the bytes of a workbook."""
    try:
        from openpyxl import Workbook
    except ImportError:
        raise ValueError("writing .xlsx needs openpyxl; install it, or write .json or .toml") from None
    book = Workbook()
    for number, (title, rows) in enumerate(workbook_sheets(plan, headings).items()):
        sheet = book.create_sheet() if number else book.active
        sheet.title = title
        sheet.freeze_panes = "A2"
        for r, row in enumerate(rows, 1):
            for c, value in enumerate(row, 1):
                if value is None or value == "":
                    continue
                if isinstance(value, str):
                    check_workbook_text(value)
                cell = sheet.cell(r, c)
                cell.value = value
                if isinstance(value, str):
                    cell.data_type = "s"  # text, also when it starts with "="
        for letter, width in zip("ABCDE", (30, 34, 44, 44, 64) if title == "plan" else (28, 72)):
            sheet.column_dimensions[letter].width = width
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--lsi", type=Path, required=True,
                   help="a checkout of lsi-verification-handbook")
    p.add_argument("--profile", choices=("smoke", "nightly"), default="smoke")
    p.add_argument("--seed", type=int, default=17,
                   help=f"runner seed from 0 to {MAX_SEED} (default: %(default)s)")
    p.add_argument("--record-seed", action="store_true", help="record profile runners' seed on each saved attempt")
    p.add_argument("--out", type=Path, required=True,
                   help="the plan to write: .xlsx (a workbook; needs openpyxl), .json or .toml")
    p.add_argument("--headings", choices=tuple(HEADINGS), default="en",
                   help="the language of a workbook's headings (default: %(default)s)")
    p.add_argument("--examples", choices=tuple(SETS), default="icarus",
                   help="the set of examples: those that need only Icarus Verilog; the UVM examples "
                        "on Verilator, whose plan writes {uvm_home} for the place of the UVM library; "
                        "the examples that run ngspice; or the formal examples on YoWASP, whose plan writes "
                        "{formal_python}, {formal_manifest} and {rdl_python} (default: %(default)s)")
    for name, default, reference in (
            ("job-timeout", JOB_TIMEOUT, "each test's timeout, the limit of the whole job"),
            ("command-timeout", None, "each test's command_timeout, passed to runners through --timeout"),
            ("child-timeout", None, "--child-timeout for the runners that take it"),
            ("build-timeout", None, "--build-timeout for the runners that take it")):
        p.add_argument("--" + name, type=int, default=default, metavar="SECONDS",
                       help=f"{reference}, as in tools/run_regression.py"
                            + (" (default: %(default)s)" if default else " (default: none)"))
    a = p.parse_args(argv)
    path = a.lsi / "tools/regressions.json"
    if a.out.suffix not in (".xlsx", ".json", ".toml"):
        p.error("--out must end in .xlsx, .json or .toml")
    if a.headings != "en" and a.out.suffix != ".xlsx":
        p.error("--headings applies to a workbook; --out must end in .xlsx")
    try:
        data = path.read_bytes()
        if a.out.exists() and a.out.samefile(path):
            p.error("--out must be a different file from the source registry")
        plan = make_plan(json.loads(data), profile=a.profile, seed=a.seed,
                         registry_sha256=hashlib.sha256(data).hexdigest(),
                         commit=source_commit(a.lsi), examples=a.examples,
                         job_timeout=a.job_timeout, command_timeout=a.command_timeout,
                         child_timeout=a.child_timeout, build_timeout=a.build_timeout, record_seed=a.record_seed)
        if a.out.suffix == ".xlsx":
            rendered = to_xlsx(plan, a.headings)
        else:
            rendered = (to_json(plan) if a.out.suffix == ".json" else to_toml(plan)).encode("utf-8")
        a.out.write_bytes(rendered)
    except (OSError, ValueError) as error:
        p.error(str(error))
    examples, tests = counts(plan)
    print(f"{examples} examples, {tests} tests -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
