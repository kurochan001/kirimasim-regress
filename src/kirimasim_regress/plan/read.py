# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Read a plan from a workbook, CSV, TOML or JSON into one model (docs/notes/m1a-proposal.md).

The model is a dict with the parts "plan", "defaults", "build" and "item"; an
item holds its tests under "test". Every value is read by the reader of its
field (layout.py), and every problem is recorded with its place.
"""

import csv
import hashlib
import datetime
import io
import json
import tomllib
from pathlib import Path

from kirimasim_regress.plan import layout as L
from kirimasim_regress.plan import values as v
from kirimasim_regress.plan.check import Place
from kirimasim_regress.plan.log_goals import log_pattern
from kirimasim_regress.plan.rtl_goals import CODE_FIELDS, EXCLUSION_FIELDS, code_goal, exclusion
from kirimasim_regress.plan.signature_rules import signature_rules

SCHEMA = "kirimasim-regress.plan/1"
FORMATS = (".xlsx", ".csv", ".toml", ".json")
COVERAGE_FIELDS = {"log_goal": log_pattern, **L.EXPLORATION_FIELDS}


class Plan:
    """A plan as it was read: the model, the place of each part, and what a workbook declared."""

    def __init__(self, path):
        self.path = Path(path)
        self.model = {"plan": {}, "defaults": {}, "build": [], "item": []}
        self.places = {}
        self.declared = {"params": [], "inputs": []}
        self.file_sha256 = None
        self.mapping_sha256 = None
        self.worksheet = None

    def place(self, *key):
        return self.places.get(key) or self.places.get(key[:2]) or Place(self.path.name)


def set_field(target, key, value):
    parts = key.split(".")
    for part in parts[:-1]:
        target = target.setdefault(part, {})
    target[parts[-1]] = value


def reader_for(kind, key):
    fields = {"test": L.TEST_FIELDS, "item": L.ITEM_FIELDS, "build": L.BUILD_FIELDS,
              "defaults": L.DEFAULT_FIELDS}[kind]
    if key in fields:
        return fields[key]
    head, _, rest = key.partition(".")
    if rest and head in L.TABLE_FIELDS and kind in ("test", "defaults"):
        return L.TABLE_FIELDS[head]
    return None


def put(problems, place, target, key, raw, reader):
    try:
        value = reader(raw)
    except ValueError as error:
        problems.error(place, f"{key}: {error}")
        return None
    set_field(target, key, value)
    return value


# Documents: TOML and JSON ------------------------------------------------------------------------

def read_table(problems, place, target, table, kind, where):
    """The keys of one table of a document; pass.* and the table fields keep their shape."""
    for key, raw in table.items():
        if key == "pass" and isinstance(raw, dict):
            for sub, value in raw.items():
                reader = reader_for(kind, f"pass.{sub}")
                if reader:
                    put(problems, place, target, f"pass.{sub}", value, reader)
                else:
                    problems.warning(place, f"{where}: the key pass.{sub} is not known")
        elif key in L.TABLE_FIELDS and kind in ("test", "defaults"):
            put(problems, place, target, key, raw, L.TEST_FIELDS[key])
        elif reader_for(kind, key):
            put(problems, place, target, key, raw, reader_for(kind, key))
        else:
            problems.warning(place, f"{where}: the key {key} is not known")


def toml_lines(text):
    """The lines of the table headers of a TOML plan, to name the place of a problem."""
    lines = {"plan": None, "defaults": None, "coverage": None, "triage": None, "build": [], "item": [], "test": {}}
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("[[item.test]]"):
            lines["test"].setdefault(len(lines["item"]) - 1, []).append(number)
        elif stripped.startswith("[[item]]"):
            lines["item"].append(number)
        elif stripped.startswith("[[build]]"):
            lines["build"].append(number)
        elif stripped.startswith("[plan") and lines["plan"] is None:
            lines["plan"] = number
        elif stripped.startswith("[defaults") and lines["defaults"] is None:
            lines["defaults"] = number
        elif stripped == "[coverage]" and lines["coverage"] is None:
            lines["coverage"] = number
        elif stripped == "[triage]" and lines["triage"] is None:
            lines["triage"] = number
    return lines


def read_document(plan, data, problems, kind, source):
    name = plan.path.name
    lines = toml_lines(source) if kind == "toml" else None

    def place(part, i=None, j=None):
        if kind == "json":
            where = {"plan": "$.plan", "defaults": "$.defaults", "coverage": "$.coverage", "triage": "$.triage",
                     "top": "$"}.get(part)
            if part == "build":
                where = f"$.build[{i}]"
            elif part == "item":
                where = f"$.item[{i}]"
            elif part == "test":
                where = f"$.item[{i}].test[{j}]"
            return Place(name, where)
        found = None
        if part in ("plan", "defaults", "coverage", "triage"):
            found = lines[part]
        elif part == "build" and i < len(lines["build"]):
            found = lines["build"][i]
        elif part == "item" and i < len(lines["item"]):
            found = lines["item"][i]
        elif part == "test":
            tests = lines["test"].get(i, [])
            found = tests[j] if j < len(tests) else (lines["item"][i] if i < len(lines["item"]) else None)
        return Place(name, str(found) if found else "")

    if not isinstance(data, dict):
        problems.error(place("top"), "a plan is a table with the parts plan, defaults, build and item")
        return
    for key in data:
        if key not in ("schema", "plan", "defaults", "coverage", "triage", "build", "item"):
            problems.warning(place("top"), f"the key {key} is not known")
    if "schema" in data and data["schema"] != SCHEMA:
        problems.error(place("top"), f"the schema {data['schema']!r} is not {SCHEMA}")
    head = data.get("plan", {})
    plan.places[("plan",)] = place("plan")
    if isinstance(head, dict):
        for key, raw in head.items():
            if key == "name":
                put(problems, place("plan"), plan.model["plan"], "name", raw, v.text)
            elif key == "source":
                put(problems, place("plan"), plan.model["plan"], "source", raw, lambda x: v.table(x, v.scalar))
            else:
                problems.warning(place("plan"), f"plan: the key {key} is not known")
    else:
        problems.error(place("plan"), "plan must be a table")
    defaults = data.get("defaults", {})
    plan.places[("defaults",)] = place("defaults")
    if isinstance(defaults, dict):
        read_table(problems, place("defaults"), plan.model["defaults"], defaults, "defaults", "defaults")
    if "coverage" in data:
        coverage = data["coverage"]
        here = plan.places[("coverage",)] = place("coverage")
        if not isinstance(coverage, dict):
            problems.error(here, "coverage must be a table")
        else:
            for key, reader in COVERAGE_FIELDS.items():
                if key in coverage:
                    put(problems, here, plan.model, f"coverage.{key}", coverage[key], reader)
            for key, reader in (("code", code_goal), ("exclude", exclusion)):
                if key in coverage:
                    for row in as_list(coverage[key], problems, here, f"coverage.{key}"):
                        add_rtl_row(plan, key, row, reader, here, problems)
            for key in sorted(coverage.keys() - COVERAGE_FIELDS.keys() - {"code", "exclude"}):
                problems.warning(here, f"coverage: the key {key} is not known")
    if "triage" in data:
        triage = data["triage"]
        here = plan.places[("triage",)] = place("triage")
        if not isinstance(triage, dict):
            problems.error(here, "triage must be a table")
        else:
            if "signature_rules" in triage:
                put(problems, here, plan.model, "triage.signature_rules", triage["signature_rules"], signature_rules)
            for key in sorted(triage.keys() - {"signature_rules"}):
                problems.warning(here, f"triage: the key {key} is not known")
    for i, build in enumerate(as_list(data.get("build", []), problems, place("top"), "build")):
        target = {}
        plan.model["build"].append(target)
        plan.places[("build", i)] = place("build", i)
        read_table(problems, place("build", i), target, build, "build", f"build {i + 1}")
    for i, item in enumerate(as_list(data.get("item", []), problems, place("top"), "item")):
        target = {"test": []}
        plan.model["item"].append(target)
        plan.places[("item", i)] = place("item", i)
        for key, raw in item.items():
            if key == "test":
                continue
            if key == "coverage":
                if isinstance(raw, dict):
                    target["coverage"] = raw
                else:
                    problems.error(place("item", i), "coverage must be a table")
            elif reader_for("item", key) and key != "coverage.goals":
                put(problems, place("item", i), target, key, raw, reader_for("item", key))
            else:
                problems.warning(place("item", i), f"item {i + 1}: the key {key} is not known")
        for j, test in enumerate(as_list(item.get("test", []), problems, place("item", i), "test")):
            found = {}
            target["test"].append(found)
            plan.places[("item", i, "test", j)] = place("test", i, j)
            read_table(problems, place("test", i, j), found, test, "test", f"test {j + 1} of item {i + 1}")


def as_list(value, problems, place, what):
    if not isinstance(value, list) or not all(isinstance(entry, dict) for entry in value):
        problems.error(place, f"{what} must be a list of tables")
        return []
    return value


# Rows: workbooks and CSV -------------------------------------------------------------------------

EMPTY, ERROR = object(), object()


class Cell:
    def __init__(self, value, address, formula=False):
        self.value, self.address, self.formula = value, address, formula


def column_letter(number):
    letters = ""
    while number:
        number, rest = divmod(number - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def cell_value(cell, place, problems, label):
    """The value of a cell by the plan's rules for reading cells, EMPTY, or ERROR after recording why."""
    value = cell.value
    if cell.formula and value is None:
        problems.error(place, f"{label}: the formula has no stored value; open the workbook in Excel and save it")
        return ERROR
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time, datetime.timedelta)):
        problems.error(place, f"{label}: a date or time cell is not read (Excel turns text such as 1-3 into a date)")
        return ERROR
    if isinstance(value, str):
        value = value.strip()
        return value if value else EMPTY
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return EMPTY if value is None else value


def read_pairs(plan, rows, sheet, problems, kind):
    """The Field and Value rows of the sheet defaults or about."""
    if not rows:
        return []
    head = [L.heading_field(cell.value, L.PAIR_HEADINGS, ()) if cell.value is not None else None for cell in rows[0]]
    if "field" not in head or "value" not in head:
        problems.error(Place(plan.path.name, f"{sheet}!A1"), f"the sheet {sheet} needs the headings Field and Value")
        return []
    pairs = []
    for row in rows[1:]:
        cells = dict(zip(head, row))
        if "field" not in cells or cells["field"].value in (None, ""):
            continue
        place = Place(plan.path.name, f"{sheet}!{cells['value'].address}" if "value" in cells else sheet)
        value = cell_value(cells["value"], place, problems, str(cells["field"].value)) if "value" in cells else EMPTY
        pairs.append((str(cells["field"].value).strip(), value, place))
    return pairs


def read_defaults(plan, pairs, problems):
    for key, raw, place in pairs:
        if raw in (EMPTY, ERROR):
            continue
        if key in L.WORKBOOK_DEFAULTS:
            found = {}
            if put(problems, place, found, key, raw, L.WORKBOOK_DEFAULTS[key]) is not None:
                plan.declared["params" if key == "param_columns" else "inputs"] = found[key]
        elif key.startswith("params.") and reader_for("defaults", key):
            put(problems, place, plan.model["defaults"], key, raw, v.cell_scalar)
        elif reader_for("defaults", key):
            put(problems, place, plan.model["defaults"], key, raw, reader_for("defaults", key))
        else:
            problems.warning(place, f"defaults: the field {key} is not known")
    plan.places[("defaults",)] = Place(plan.path.name, "defaults")


def read_about(plan, pairs, problems):
    for key, raw, place in pairs:
        if raw in (EMPTY, ERROR):
            continue
        if key == "name":
            put(problems, place, plan.model["plan"], "name", raw, v.text)
        elif key.startswith("coverage.") and (reader := COVERAGE_FIELDS.get(key.removeprefix("coverage."))):
            plan.places.setdefault(("coverage",), place)
            put(problems, place, plan.model, key, raw, reader)
        elif key == "triage.signature_rules":
            plan.places[("triage",)] = place
            put(problems, place, plan.model, key, raw, signature_rules)
        elif key.startswith("source.") and len(key) > len("source."):
            put(problems, place, plan.model["plan"], key, raw, v.cell_scalar)
        else:
            problems.warning(place, f"about: the field {key} is not known")
    plan.places[("plan",)] = Place(plan.path.name, "about")


def read_builds(plan, rows, sheet, problems):
    if not rows:
        return
    head = [L.heading_field(cell.value, L.BUILD_HEADINGS, L.BUILD_FIELDS) if cell.value is not None else None
            for cell in rows[0]]
    for cell, field in zip(rows[0], head):
        if cell.value not in (None, "") and field is None:
            problems.warning(Place(plan.path.name, f"{sheet}!{cell.address}"),
                             f"the column {cell.value!r} of the sheet {sheet} is not known")
    for row in rows[1:]:
        cells = {field: cell for field, cell in zip(head, row) if field}
        if all(cell.value in (None, "") for cell in cells.values()):
            continue
        target = {}
        index = len(plan.model["build"])
        plan.model["build"].append(target)
        plan.places[("build", index)] = Place(plan.path.name, f"{sheet}!{row[0].address}")
        for field, cell in cells.items():
            place = Place(plan.path.name, f"{sheet}!{cell.address}")
            raw = cell_value(cell, place, problems, field)
            if raw not in (EMPTY, ERROR):
                put(problems, place, target, field, raw, L.BUILD_FIELDS[field])


def add_rtl_row(plan, kind, raw, reader, place, problems):
    try:
        row = reader(raw)
    except ValueError as error:
        problems.error(place, f"coverage.{kind}: {error}")
    else:
        rows = plan.model.setdefault("coverage", {}).setdefault(kind, [])
        plan.places[("coverage", kind, len(rows))] = place
        rows.append(row)


def read_rtl_rows(plan, rows, sheet, kind, reader, fields, headings, problems):
    if not rows:
        return
    head = [L.heading_field(cell.value, headings, fields) if cell.value is not None else None for cell in rows[0]]
    used = set()
    for cell, field in zip(rows[0], head):
        place = Place(plan.path.name, f"{sheet}!{cell.address}")
        if field is None and cell.value not in (None, ""):
            problems.warning(place, f"the column {cell.value!r} of the sheet {sheet} is not known")
        elif field in used:
            problems.error(place, f"duplicate {field} column")
        if field is not None:
            used.add(field)
    for row in rows[1:]:
        if not row or all(cell.value in (None, "") for cell in row):
            continue
        values = {}
        for field, cell in zip(head, row):
            if field is not None:
                raw = cell_value(cell, Place(plan.path.name, f"{sheet}!{cell.address}"), problems, field)
                if raw not in (EMPTY, ERROR):
                    values[field] = raw
        add_rtl_row(plan, kind, values, reader, Place(plan.path.name, f"{sheet}!{row[0].address}"), problems)


def read_plan_rows(plan, rows, sheet, problems, mapping):
    header_row = mapping["header_row"]
    if len(rows) < header_row:
        problems.error(Place(plan.path.name, sheet), f"the sheet {sheet} has no heading row {header_row}")
        return
    by_heading = {" ".join(heading.split()): field for field, heading in mapping["columns"].items()}
    declared = {name: f"params.{name}" for name in plan.declared["params"]}
    declared.update({name: f"inputs.{name}" for name in plan.declared["inputs"]})
    head, seen = [], set()
    for cell in rows[header_row - 1]:
        text = " ".join(str(cell.value).split()) if cell.value not in (None, "") else None
        field = None
        if text is not None:
            field = (by_heading.get(text) or declared.get(text)
                     or L.heading_field(text, L.PLAN_HEADINGS, L.PLAN_SHEET_FIELDS))
            if field is None:
                problems.warning(Place(plan.path.name, f"{sheet}!{cell.address}"),
                                 f"the column {text!r} is not known; it is kept for the report")
            seen.add(text)
        head.append(field)
    for heading in list(by_heading) + list(declared):
        if heading not in seen:
            problems.error(Place(plan.path.name, sheet), f"the sheet {sheet} has no column {heading!r}")
    item = None
    for row in rows[header_row:]:
        cells = {field: cell for field, cell in zip(head, row) if field}
        if all(cell.value in (None, "") for cell in row):
            continue
        address = f"{sheet}!{row[0].address}"
        raw = {}
        for field, cell in cells.items():
            value = cell_value(cell, Place(plan.path.name, f"{sheet}!{cell.address}"), problems, field)
            if value is not EMPTY:
                raw[field] = (value, Place(plan.path.name, f"{sheet}!{cell.address}"))
        if "id" in raw and raw["id"][0] is not ERROR:
            item = {"test": []}
            index = len(plan.model["item"])
            plan.model["item"].append(item)
            plan.places[("item", index)] = raw["id"][1]
            item_values = {}
            for field in L.ITEM_FIELDS:
                if field in raw and raw[field][0] is not ERROR:
                    item_values[field] = put(problems, raw[field][1], item, field, raw[field][0], L.ITEM_FIELDS[field])
            item["_values"] = item_values
        elif item is None:
            problems.error(Place(plan.path.name, address), "the row belongs to no item: the first row needs an ID")
            continue
        else:
            for field in L.ITEM_FIELDS:
                if field == "id" or field not in raw or raw[field][0] is ERROR:
                    continue
                try:
                    value = L.ITEM_FIELDS[field](raw[field][0])
                except ValueError:
                    value = raw[field][0]
                if value != item["_values"].get(field):
                    problems.error(raw[field][1], f"{field}: the item's value differs from that of its first row")
        test_fields = {f: raw[f] for f in raw if f not in L.ITEM_FIELDS}
        if "name" not in test_fields:
            if test_fields:
                problems.error(Place(plan.path.name, address), "the row has values of a test but no test name")
            continue
        test = {}
        index = len(item["test"])
        item["test"].append(test)
        plan.places[("item", len(plan.model["item"]) - 1, "test", index)] = test_fields["name"][1]
        for field, (value, place) in test_fields.items():
            if value is ERROR:
                continue
            reader = v.cell_scalar if field.startswith("params.") else reader_for("test", field)
            put(problems, place, test, field, value, reader)
    for item in plan.model["item"]:
        item.pop("_values", None)
        goals = item.pop("coverage", {}).get("goals") if "coverage" in item else None
        if goals is not None:
            item["coverage"] = {"goals": goals}


def read_rows(plan, sheets, problems, mapping):
    """A plan from its sheets: about, defaults (with the declared columns), builds, then plan."""
    names = {"builds": "builds", "defaults": "defaults", "about": "about", "coverage": "coverage", "exclusions": "exclusions"}
    names.update(mapping["sheets"])
    for sheet in list(mapping["sheets"].values()) + [mapping["sheet"]]:
        if sheet not in sheets:
            problems.error(Place(plan.path.name), f"the mapping names the sheet {sheet!r}, which is not there"
                           if mapping.get("given") else f"the workbook has no sheet {sheet!r}")
    read_about(plan, read_pairs(plan, sheets.get(names["about"], []), names["about"], problems, "about"), problems)
    read_defaults(plan, read_pairs(plan, sheets.get(names["defaults"], []), names["defaults"], problems, "defaults"),
                  problems)
    read_builds(plan, sheets.get(names["builds"], []), names["builds"], problems)
    for name, kind, reader, fields, headings in (("coverage", "code", code_goal, CODE_FIELDS, L.CODE_HEADINGS),
                                                 ("exclusions", "exclude", exclusion, EXCLUSION_FIELDS, L.EXCLUSION_HEADINGS)):
        sheet = names[name]
        read_rtl_rows(plan, sheets.get(sheet, []), sheet, kind, reader, fields, headings, problems)
    if mapping["sheet"] in sheets:
        read_plan_rows(plan, sheets[mapping["sheet"]], mapping["sheet"], problems, mapping)


def workbook_sheets(path, content, problems):
    try:
        import openpyxl
    except ImportError:
        problems.error(Place(path.name), "reading a workbook needs openpyxl; install kirimasim-regress with pip")
        return None
    try:
        stored = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
        written = openpyxl.load_workbook(io.BytesIO(content), data_only=False)
    except Exception as error:  # openpyxl raises many kinds of errors for a damaged file
        problems.error(Place(path.name), f"the workbook cannot be read: {error}")
        return None
    sheets = {}
    for sheet in stored.worksheets:
        formulas = written[sheet.title]
        sheets[sheet.title] = [[Cell(cell.value, cell.coordinate, formulas[cell.coordinate].data_type == "f")
                                for cell in row] for row in sheet.iter_rows()]
    return sheets


def csv_sheets(path, content, problems, encoding):
    sheets = {}
    for sheet, name in (("plan", path.name), ("builds", "builds.csv"), ("defaults", "defaults.csv"),
                        ("about", "about.csv"), ("coverage", "coverage.csv"), ("exclusions", "exclusions.csv")):
        file = path if sheet == "plan" else path.with_name(name)
        if not file.exists():
            continue
        try:
            text = (content if sheet == "plan" else file.read_bytes()).decode(encoding or "utf-8-sig")
        except UnicodeDecodeError:
            problems.error(Place(file.name), f"the file cannot be read as {encoding or 'UTF-8'}; give its encoding "
                                             "with --encoding, such as --encoding cp932 for Excel's plain CSV")
            continue
        except LookupError:
            problems.error(Place(file.name), f"the encoding {encoding!r} is not known")
            return None
        rows = list(csv.reader(io.StringIO(text, newline="")))
        sheets[sheet] = [[Cell(value if value.strip() else None, f"{column_letter(c)}{r}")
                          for c, value in enumerate(row, 1)] for r, row in enumerate(rows, 1)]
    return sheets


def read_plan(path, problems, mapping_path=None, encoding=None, *, content=None):
    """Read the plan at path; record each problem; return the Plan, whose model may be partial."""
    path = Path(path)
    plan = Plan(path)
    suffix = path.suffix.lower()
    if suffix not in FORMATS:
        problems.error(Place(path.name), f"a plan is a file ending in {', '.join(FORMATS)}")
        return plan
    if content is None:
        if not path.is_file():
            problems.error(Place(path.name), "the plan does not exist")
            return plan
        content = path.read_bytes()
    plan.file_sha256 = hashlib.sha256(content).hexdigest()
    if suffix in (".toml", ".json"):
        try:
            text = content.decode("utf-8")
            data = tomllib.loads(text) if suffix == ".toml" else json.loads(text)
        except (tomllib.TOMLDecodeError, json.JSONDecodeError, UnicodeDecodeError) as error:
            problems.error(Place(path.name), f"the file cannot be read: {error}")
            return plan
        read_document(plan, data, problems, suffix[1:], text)
        return plan
    sheets = workbook_sheets(path, content, problems) if suffix == ".xlsx" else csv_sheets(path, content, problems, encoding)
    if sheets is None:
        return plan
    mapping = {"sheet": "plan", "header_row": 1, "columns": {}, "sheets": {}}
    try:
        if mapping_path is not None:
            mapping_bytes = Path(mapping_path).read_bytes()
            mapping = L.read_mapping(tomllib.loads(mapping_bytes.decode("utf-8")))
            plan.mapping_sha256 = hashlib.sha256(mapping_bytes).hexdigest()
            mapping["given"] = True
        elif "mapping" in sheets:
            rows = [(cells[0].value, cells[1].value) for cells in sheets["mapping"][1:]
                    if len(cells) > 1 and cells[0].value not in (None, "")]
            mapping = L.read_mapping(L.mapping_from_rows(rows))
            mapping["given"] = True
    except (ValueError, OSError, tomllib.TOMLDecodeError) as error:
        problems.error(Place(Path(mapping_path).name if mapping_path else f"{path.name}:mapping"),
                       f"the mapping cannot be read: {error}")
        return plan
    if suffix == ".csv":
        mapping["sheet"] = "plan"
        mapping["sheets"] = {}
    else:
        plan.worksheet = (mapping["sheet"], mapping["header_row"])
    read_rows(plan, sheets, problems, mapping)
    return plan
