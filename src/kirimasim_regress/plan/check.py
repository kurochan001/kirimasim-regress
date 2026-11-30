# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The problems that the check of a plan finds, each with the place where it was found.

A place is a file and, within it, a cell ("plan!F12"), a line ("42") or a path
in a JSON document ("$.item[2].test[0]") (docs/notes/m1a-proposal.md,
"Checking a plan").
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Place:
    file: str
    where: str = ""

    def __str__(self):
        return f"{self.file}:{self.where}" if self.where else self.file


@dataclass(frozen=True)
class Problem:
    level: str  # "error" or "warning"
    place: Place
    message: str

    def __str__(self):
        return f"{self.place}: {self.level}: {self.message}"


@dataclass
class Problems:
    items: list = field(default_factory=list)

    def error(self, place, message):
        self.items.append(Problem("error", place, message))

    def warning(self, place, message):
        self.items.append(Problem("warning", place, message))

    @property
    def errors(self):
        return [p for p in self.items if p.level == "error"]

    @property
    def warnings(self):
        return [p for p in self.items if p.level == "warning"]

    def __iter__(self):
        return iter(self.items)
