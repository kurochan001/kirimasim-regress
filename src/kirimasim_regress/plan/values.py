# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The readers of the values of a plan (docs/notes/m1a-proposal.md).

Each reader takes a value as TOML or JSON gives it, or as a cell gives it (text,
a number, or true or false), and returns the value of the model or raises
ValueError with a message that says what is wrong.
"""

import re
import shlex

NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
TAG = re.compile(r"[A-Za-z0-9_.-]+")
BRACE_NAME = re.compile(r"[a-z_][a-z0-9_]*")
DURATION = re.compile(r"([1-9][0-9]*)([smh])")
RESERVED = ("name", "value", "path", "seed")
PLACES = ("root", "out")  # what these names stand for in the summary and the report
MAX_SEED = 2**32 - 1
# Full-width digits, the separators of a cell and of a list, and the ideographic space.
FULL_WIDTH = re.compile("[０-９；［］，．－　]")


def check_full_width(text):
    found = FULL_WIDTH.search(text)
    if found:
        raise ValueError(f"the full-width character {found.group()!r} is not read as its half-width form")


def text(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError(f"{value!r} is not text")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)


def name(value):
    value = text(value)
    check_full_width(value)
    if not NAME.fullmatch(value):
        raise ValueError(f"{value!r} is not a name: letters, digits, _, - and . only, not starting with . or -,"
                         " at most 100 characters")
    return value


def tag(value):
    value = text(value)
    check_full_width(value)
    if not TAG.fullmatch(value):
        raise ValueError(f"{value!r} is not a tag: letters, digits, _, - and . only")
    return value


def item_id(value):
    value = text(value)
    if "\n" in value or not value or len(value) > 100:
        raise ValueError(f"{value!r} is not an item ID: one line of at most 100 characters")
    return value


def whole(value, minimum, maximum=None):
    if isinstance(value, bool):
        raise ValueError(f"{value!r} is not a whole number")
    if isinstance(value, float):
        if not value.is_integer():
            raise ValueError(f"{value!r} is not a whole number")
        value = int(value)
    if isinstance(value, str):
        check_full_width(value)
        if not re.fullmatch(r"-?[0-9]+", value.strip()):
            raise ValueError(f"{value!r} is not a whole number")
        value = int(value)
    if not isinstance(value, int):
        raise ValueError(f"{value!r} is not a whole number")
    if value < minimum or (maximum is not None and value > maximum):
        top = f" to {maximum}" if maximum is not None else " or more"
        raise ValueError(f"{value} is out of its range: {minimum}{top}")
    return value


def duration(value):
    value = text(value).strip()
    check_full_width(value)
    if not DURATION.fullmatch(value):
        raise ValueError(f"{value!r} is not a time limit: a whole number greater than 0 and s, m or h")
    return value


def seconds(value):
    number, unit = DURATION.fullmatch(value).groups()
    return int(number) * {"s": 1, "m": 60, "h": 3600}[unit]


def split_cell(value):
    """The values of a cell, separated by ; that no backslash escapes, or by line breaks."""
    parts = re.split(r"(?<!\\);|\n", text(value))
    return [part.strip() for part in parts if part.strip()]


def text_list(value, item=text):
    if isinstance(value, list):
        return [item(v) for v in value]
    if isinstance(value, str):
        return [item(v) for v in split_cell(value)]
    return [item(value)]


def words(value):
    """Arguments: a list in TOML and JSON, or a cell split with the quoting of a POSIX shell."""
    if isinstance(value, list):
        return [text(v) for v in value]
    try:
        return shlex.split(text(value))
    except ValueError as error:
        raise ValueError(f"{value!r} cannot be split into arguments: {error}") from None


def exit_codes(value):
    return [whole(v, 0, 255) for v in (value if isinstance(value, list) else split_cell(text(value)))]


def patterns(value):
    found = text_list(value)
    for pattern in found:
        try:
            re.compile(pattern)
        except re.error as error:
            raise ValueError(f"{pattern!r} is not a regular expression: {error}") from None
    return found


def seeds(value):
    """A count of seeds, or a list of seeds in brackets (docs/notes/m1a-proposal.md, "Seeds")."""
    if isinstance(value, list):
        found = [whole(v, 0, MAX_SEED) for v in value]
    elif isinstance(value, str) and value.strip().startswith(("[", "［")):
        body = value.strip()
        check_full_width(body)
        if not body.endswith("]"):
            raise ValueError(f"{value!r} is not a list of seeds: it has no closing bracket")
        found = [whole(v, 0, MAX_SEED) for v in split_cell(body[1:-1])]
    elif isinstance(value, str) and len(split_cell(value)) > 1:
        raise ValueError(f"{value!r} needs brackets for a list: [{'; '.join(split_cell(value))}]")
    else:
        return whole(value, 1)
    if not found:
        raise ValueError("a list of seeds may not be empty")
    twice = sorted({seed for seed in found if found.count(seed) > 1})
    if twice:
        raise ValueError(f"{', '.join(map(str, twice))} is written twice")
    return found


def scalar(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError(f"{value!r} is not text, a number, or true or false")


def cell_scalar(value):
    """A parameter from a cell: text that is written as a number, or as TRUE or FALSE, is read as that value.

    A CSV file holds only text, and a workbook may hold a number as text; this reads
    both as TOML and JSON give them. Text with a leading zero, such as 007, stays text.
    """
    if isinstance(value, str):
        if re.fullmatch(r"-?(0|[1-9][0-9]*)", value):
            return int(value)
        if re.fullmatch(r"-?(0|[1-9][0-9]*)\.[0-9]+", value):
            return float(value)
        if value.upper() in ("TRUE", "FALSE"):
            return value.upper() == "TRUE"
    return scalar(value)


def table(value, item=text):
    if not isinstance(value, dict):
        raise ValueError(f"{value!r} is not a table")
    return {text(k): item(v) for k, v in value.items()}


def boolean(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    raise ValueError(f"{value!r} is not true or false")


def pattern(value):
    return patterns(text(value))[0] if text(value) else patterns(text(value))


def choice(*allowed):
    def read(value):
        value = text(value)
        if value not in allowed:
            raise ValueError(f"{value!r} is not one of {', '.join(allowed)}")
        return value
    return read


def brace_names(value):
    """The names in braces of a text: {name}; {{ and }} are braces themselves; any other brace is an error."""
    names, i = [], 0
    while i < len(value):
        if value.startswith(("{{", "}}"), i):
            i += 2
        elif value[i] == "{":
            end = value.find("}", i)
            found = value[i + 1:end] if end > i else ""
            if end < 0 or not BRACE_NAME.fullmatch(found):
                raise ValueError(f"{value!r} has a brace that does not make a name; write {{{{ and }}}} for braces")
            names.append(found)
            i = end + 1
        elif value[i] == "}":
            raise ValueError(f"{value!r} has a closing brace without an opening one; write }}}} for a brace")
        else:
            i += 1
    return names


def fill(value, names):
    """The text with each {name} replaced by its value, and {{ and }} by braces."""
    out, i = [], 0
    while i < len(value):
        if value.startswith(("{{", "}}"), i):
            out.append(value[i])
            i += 2
        elif value[i] == "{":
            end = value.find("}", i)
            out.append(str(names[value[i + 1:end]]))
            i = end + 1
        else:
            out.append(value[i])
            i += 1
    return "".join(out)
