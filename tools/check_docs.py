#!/usr/bin/env python3
# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Check the documents and the figures of the repository.

Every document is written in English, X.md, with a Japanese version beside it,
X.ja.md; every figure is X.svg with X.ja.svg. This script checks what was
checked by hand before each push (the M0 proposal, "The checks of the
documents"):

1. every X.md has X.ja.md, and every figure X.svg has X.ja.svg;
2. the two versions of a document have the same headings, in number and level,
   and in each section the same numbers of bullets, numbered items and table rows;
3. every row of a table has as many cells as its header;
4. their code blocks are the same, and every TOML block is read by tomllib;
5. every see "..." and 「...」を参照 names a heading that exists;
6. every relative link and image points to a file that exists, and an anchor
   to a heading or an <a id> of that file;
7. every figure is well-formed XML, with a title and a description, and its
   language is that of its name.

It prints each problem as "path:line: message" and exits with 1 if there is
one; otherwise it prints how many pairs and figures it read, and exits with 0.

    python3 tools/check_docs.py [--root DIRECTORY]
"""

import argparse
import re
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "build", "dist", "__pycache__", "node_modules"}
FENCE = re.compile(r"^ {0,3}```")
HEADING = re.compile(r"^(#{1,6}) +(.*?) *#*$")
BULLET = re.compile(r"^\s*[-*+] ")
NUMBERED = re.compile(r"^\s*\d+[.)] ")
LINK = re.compile(r"!?\[(?:[^\]\\]|\\.)*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
ANCHOR_ID = re.compile(r"<a\s+id=\"([^\"]+)\"")
SEE = {"en": re.compile(r"\bsee \"([^\"]+)\""), "ja": re.compile(r"「([^」]+)」を参照")}
SVG = "{http://www.w3.org/2000/svg}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def files(root, suffix):
    """The files of the repository with that suffix: tracked or not ignored by git, or all without git."""
    if (root / ".git").exists():
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others",
                              "--exclude-standard", "--", f"*{suffix}"],
                             capture_output=True, check=True).stdout.decode("utf-8")
        return sorted({root / name for name in out.split("\0") if name and (root / name).is_file()})
    return sorted(path for path in root.rglob(f"*{suffix}")
                  if not any(part in SKIP_DIRS or part.endswith(".egg-info")
                             for part in path.relative_to(root).parts[:-1]))


def language(path):
    return "ja" if path.name.endswith((".ja.md", ".ja.svg")) else "en"


def counterpart(path):
    name = path.name
    for suffix in (".md", ".svg"):
        if name.endswith(".ja" + suffix):
            return path.with_name(name[:-len(".ja" + suffix)] + suffix)
        if name.endswith(suffix):
            return path.with_name(name[:-len(suffix)] + ".ja" + suffix)
    raise ValueError(path)


def slug(text):
    """The anchor that GitHub gives a heading: lower case, without punctuation, spaces as hyphens."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"[^\w\- ]", "", text.strip().lower(), flags=re.UNICODE).replace(" ", "-")


def cells(row):
    """The number of cells of a table row: the pipes that no backslash escapes, less one."""
    return len(re.findall(r"(?<!\\)\|", row)) - 1


class Document:
    """The parts of a Markdown document that the checks compare, outside code blocks."""

    def __init__(self, path):
        self.path = path
        self.lines = path.read_text(encoding="utf-8").splitlines()
        self.headings = []      # (line, level, text)
        self.sections = [[0, 0, 0]]  # bullets, numbered items and table rows of each section
        self.blocks = []        # (line, info, text) of each code block
        self.tables = []        # (line, rows) of each table
        self.links = []         # (line, target)
        self.sees = []          # (line, title)
        self.anchors = set()
        fence, table = None, None
        for number, line in enumerate(self.lines, 1):
            if fence is not None:
                if FENCE.match(line):
                    self.blocks.append((fence[0], fence[1], "\n".join(fence[2])))
                    fence = None
                else:
                    fence[2].append(line)
                continue
            if FENCE.match(line):
                fence = (number, line.strip()[3:].strip(), [])
                table = None
                continue
            if line.startswith("|"):
                if table is None:
                    table = (number, [])
                    self.tables.append(table)
                table[1].append((number, line))
                self.sections[-1][2] += 1
            else:
                table = None
            heading = HEADING.match(line)
            if heading:
                self.headings.append((number, len(heading.group(1)), heading.group(2)))
                self.sections.append([0, 0, 0])
                continue
            if BULLET.match(line) and not line.startswith("|"):
                self.sections[-1][0] += 1
            elif NUMBERED.match(line) and not line.startswith("|"):
                self.sections[-1][1] += 1
            text = re.sub(r"`[^`]*`", "", line)  # inline code is an example, not a reference
            self.links += [(number, target) for target in LINK.findall(text)]
            self.anchors.update(ANCHOR_ID.findall(line))
            self.sees += [(number, title) for title in SEE[language(self.path)].findall(text)]
        if fence is not None:
            self.blocks.append((fence[0], fence[1], "\n".join(fence[2])))
        seen = {}
        for _, _, text in self.headings:
            base = slug(text)
            count = seen.get(base, 0)
            seen[base] = count + 1
            self.anchors.add(base if count == 0 else f"{base}-{count}")


def check_pair(english, japanese, problems):
    """Checks 2 and 4 between the two versions of one document."""
    def say(document, line, message):
        problems.append(f"{document.path}:{line}: {message}")

    levels = [level for _, level, _ in english.headings], [level for _, level, _ in japanese.headings]
    if levels[0] != levels[1]:
        say(japanese, 1, f"headings differ from {english.path.name}: {len(levels[0])} in English "
                         f"and {len(levels[1])} in Japanese, or their levels differ")
    else:
        starts = [1] + [line for line, _, _ in japanese.headings]
        for index, (a, b) in enumerate(zip(english.sections, japanese.sections)):
            for kind, x, y in zip(("bullets", "numbered items", "table rows"), a, b):
                if x != y:
                    say(japanese, starts[index], f"{kind} of this section differ from {english.path.name}: "
                                                 f"{x} in English and {y} in Japanese")
    if len(english.blocks) != len(japanese.blocks):
        say(japanese, 1, f"code blocks differ from {english.path.name}: "
                         f"{len(english.blocks)} in English and {len(japanese.blocks)} in Japanese")
    else:
        for (_, info_en, text_en), (line, info_ja, text_ja) in zip(english.blocks, japanese.blocks):
            if (info_en, text_en) != (info_ja, text_ja):
                say(japanese, line, f"this code block differs from that of {english.path.name}")


def check_document(document, headings, problems):
    """Checks 3, 4 (TOML), 5 and 6 within one document."""
    def say(line, message):
        problems.append(f"{document.path}:{line}: {message}")

    for _, rows in document.tables:
        width = cells(rows[0][1])
        for line, row in rows[1:]:
            if cells(row) != width:
                say(line, f"this table row has {cells(row)} cells, and its header {width}")
    for line, info, text in document.blocks:
        if info == "toml":
            try:
                tomllib.loads(text)
            except tomllib.TOMLDecodeError as error:
                say(line, f"this TOML block cannot be read: {error}")
    for line, title in document.sees:
        if title not in headings[language(document.path)]:
            say(line, f"no heading is named \"{title}\"")
    for line, target in document.links:
        if re.match(r"^[a-z][a-z0-9+.-]*:", target):
            continue
        name, _, anchor = target.partition("#")
        path = (document.path.parent / name).resolve() if name else document.path
        if not path.exists():
            say(line, f"the link target {target} does not exist")
        elif anchor and path.suffix == ".md":
            if anchor not in documents_by_path(path).anchors and slug(anchor) not in documents_by_path(path).anchors:
                say(line, f"the anchor #{anchor} is not in {path.name}")


_DOCUMENTS = {}


def documents_by_path(path):
    path = path.resolve()
    if path not in _DOCUMENTS:
        _DOCUMENTS[path] = Document(path)
    return _DOCUMENTS[path]


def check_figure(path, problems):
    """Check 7 for one figure."""
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        problems.append(f"{path}:{error.position[0]}: the figure is not well-formed XML: {error}")
        return
    if root.find(f"{SVG}title") is None or root.find(f"{SVG}desc") is None:
        problems.append(f"{path}:1: the figure has no title or no description")
    if root.get(XML_LANG) != language(path):
        problems.append(f"{path}:1: the figure's xml:lang is {root.get(XML_LANG)!r}, and its name says "
                        f"{language(path)!r}")


def check(root):
    """All the problems of the documents and figures under root, and the numbers of pairs and figures."""
    root = Path(root).resolve()
    _DOCUMENTS.clear()
    problems = []
    markdown, figures = files(root, ".md"), files(root, ".svg")
    for path in markdown + figures:
        if not counterpart(path).exists():
            problems.append(f"{path}:1: {counterpart(path).name} is missing")
    documents = [documents_by_path(path) for path in markdown]
    headings = {"en": set(), "ja": set()}
    for document in documents:
        headings[language(document.path)].update(text for _, _, text in document.headings)
    pairs = 0
    for document in documents:
        check_document(document, headings, problems)
        if language(document.path) == "en" and counterpart(document.path).exists():
            check_pair(document, documents_by_path(counterpart(document.path)), problems)
            pairs += 1
    for path in figures:
        check_figure(path, problems)
    return problems, pairs, len(figures)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1],
                   help="the root of the repository (default: the parent of tools/)")
    a = p.parse_args(argv)
    problems, pairs, figures = check(a.root)
    prefix = str(a.root.resolve()) + "/"
    for problem in problems:
        print(problem[len(prefix):] if problem.startswith(prefix) else problem)
    if problems:
        print(f"{len(problems)} problems in the documents", file=sys.stderr)
        return 1
    print(f"documents: {pairs} pairs, {figures} figures")
    return 0


if __name__ == "__main__":
    sys.exit(main())
