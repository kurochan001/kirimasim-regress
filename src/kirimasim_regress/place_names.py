# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Names in place of absolute paths, for the files that are written for people.

summary.md, junit.xml and the Excel report are shared, and an absolute path can hold a user name. The records of a
regression keep the exact paths (docs/notes/report-paths-proposal.md).
"""

from pathlib import Path
import re

NAMES = {"root": ("{root}", "the root of the plan"), "out": ("{out}", "the directory of this regression"),
         "home": ("~", "the home directory of the person who ran it")}
CONFIGURED = "a path of the configuration"


def places(root, out):
    """The field places of regression.json, from which a later report finds the names again."""
    try:
        home = str(Path.home())
    except RuntimeError:
        home = None
    return {"root": str(root), "out": str(out), "home": home}


class PlaceNames:
    """used has the names that stand in the texts so far."""

    def __init__(self, places, configured):
        """places is the field of regression.json, and configured has the paths of the configuration by their names."""
        if (not isinstance(places, dict) or not NAMES.keys() <= places.keys()
            or any(value is not None and not isinstance(value, str) for value in places.values())):
            raise ValueError("invalid places of the regression")
        self.table, self.used = {}, set()
        for key in ("out", "root"):
            self.add(places[key], *NAMES[key])
        for name, value in configured.items():
            self.add(value, f"{{{name}}}", CONFIGURED)
        self.add(places["home"], *NAMES["home"])

    def add(self, path, name, meaning):
        """Let a name stand for a path, as it was given and without links. The first name of a path stays."""
        if path and Path(path).is_absolute():
            for form in (path.rstrip("/"), str(Path(path).resolve())):
                if form.strip("/"):
                    self.table.setdefault(form, (name, meaning))
        longest = sorted(self.table, key=len, reverse=True)
        # A name ends where a component ends: /home/user/ip2 and /home/user/ip.sv do not lie in /home/user/ip.
        self.pattern = re.compile(f"(?:{'|'.join(map(re.escape, longest))})(?![\\w@+-]|\\.\\w)") if longest else None

    def put(self, text):
        """The text with a name for the longest place that fits each path. Anything but a text stays as it is."""
        if not isinstance(text, str) or "/" not in text or self.pattern is None:
            return text
        parts, end = [], 0
        for match in self.pattern.finditer(text):
            start = match.start()
            while start > end and (text[start - 1].isalnum() or text[start - 1] in "_.+@%~-/"):
                start -= 1
            before = text[start:match.start()]
            if "/" in before and before.strip("/"):
                continue  # the end of a longer path, such as /mnt/home/user
            name, _ = self.table[match.group()]
            self.used.add(name)
            parts += [text[end:match.start()], name]
            end = match.end()
        return "".join((*parts, text[end:])) if parts else text

    def explained(self):
        """Each used name with its meaning, in the order in which the places were added."""
        return [entry for entry in dict.fromkeys(self.table.values()) if entry[0] in self.used]

    def sheets(self, sections):
        return {title: [tuple(map(self.put, row)) for row in rows] for title, rows in sections.items()}


def of_regression(metadata, directory):
    """The names of a saved regression, which can lie in another directory now. A regression that was saved without its
    places has none."""
    if "places" not in metadata:
        return None
    settings = metadata.get("settings", {})
    if not isinstance(settings, dict) or any(not isinstance(entry, dict) for entry in settings.values()):
        raise ValueError("invalid saved settings")
    paths = {key.removeprefix("paths."): entry.get("value") for key, entry in settings.items() if key.startswith("paths.")}
    if any(not isinstance(path, str) for path in paths.values()):
        raise ValueError("invalid saved path of the configuration")
    names = PlaceNames(metadata["places"], paths)
    names.add(str(Path(directory).resolve()), *NAMES["out"])
    return names
