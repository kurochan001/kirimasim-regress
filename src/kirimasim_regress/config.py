# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The configuration files and the settings in effect (docs/notes/m1a-proposal.md, "The configuration files").

The project's file is kirimasim-regress.toml in the directory of the plan or
its nearest parent, up to the top of the git work tree that holds the plan.
The personal file is the one that KIRIMASIM_REGRESS_CONFIG names, or else
~/.config/kirimasim-regress/config.toml; --config replaces it. An argument
overrides the personal file, which overrides the project's. A relative path
in a file is relative to the directory of that file. Any key that is not known
is an error.
"""

import os
import re
import tomllib
from pathlib import Path

from kirimasim_regress.plan import values as v

PROJECT_FILE = "kirimasim-regress.toml"
ENVIRONMENT = "KIRIMASIM_REGRESS_CONFIG"
PERSONAL_FILE = Path("~/.config/kirimasim-regress/config.toml")


class ConfigError(ValueError):
    pass


def project_file(start):
    """The project's file for a plan in the directory start, or None."""
    directory = Path(start).resolve()
    while True:
        candidate = directory / PROJECT_FILE
        if candidate.is_file():
            return candidate
        if (directory / ".git").exists() or directory.parent == directory:
            return None
        directory = directory.parent


def personal_file(argument=None, environ=None):
    """The personal file: --config, else the file that the environment names, else the one in ~/.config."""
    environ = os.environ if environ is None else environ
    if argument is not None:
        path = Path(argument)
        if not path.is_file():
            raise ConfigError(f"--config: {argument} does not exist")
        return path
    if environ.get(ENVIRONMENT):
        path = Path(environ[ENVIRONMENT])
        if not path.is_file():
            raise ConfigError(f"{ENVIRONMENT}: {path} does not exist")
        return path
    path = PERSONAL_FILE.expanduser()
    return path if path.is_file() else None


def size(value):
    """A size such as 1GiB, in bytes (M1b's log_limit)."""
    found = re.fullmatch(r"([1-9][0-9]*)(KiB|MiB|GiB)", v.text(value).strip())
    if not found:
        raise ValueError(f"{value!r} is not a size: a whole number and KiB, MiB or GiB")
    return int(found.group(1)) * {"KiB": 2**10, "MiB": 2**20, "GiB": 2**30}[found.group(2)]


def name_of_variable(value):
    value = v.text(value)
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ValueError(f"{value!r} is not the name of an environment variable")
    return value


def read_file(path):
    """The settings of one file as {key: value}, with relative paths made relative to its directory."""
    try:
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"{path}: cannot be read: {error}") from None
    base = Path(path).resolve().parent
    settings = {}

    def fail(message):
        raise ConfigError(f"{path}: {message}")

    for section, table in data.items():
        if not isinstance(table, dict):
            fail(f"the key {section} is not known")
        if section == "simulator":
            for simulator, keys in table.items():
                allowed = {"command", "coverage_command"} if simulator == "verilator" else {"command"}
                if not isinstance(keys, dict) or set(keys) - allowed:
                    fail(f"simulator.{simulator}: expected {', '.join(sorted(allowed))}")
                for key, value in keys.items():
                    try:
                        command = v.text(value)
                    except ValueError as error:
                        fail(f"simulator.{simulator}.{key}: {error}")
                    settings[f"simulator.{simulator}.{key}"] = str(base / command) if "/" in command else command
        elif section in ("run", "slurm"):
            if section == "run":
                readers = {"jobs": lambda x: v.whole(x, 1), "grace": v.duration, "log_limit": size,
                           "backend": v.choice("local", "slurm"),
                           "record_env": lambda x: [name_of_variable(n) for n in x] if isinstance(x, list) else
                           [name_of_variable(x)]}
            else:
                readers = {"partition": v.text, "memory_mib": lambda x: v.whole(x, 1), "licenses": v.text,
                           "job_timeout": v.duration, "queue_timeout": v.duration}
            for key, value in table.items():
                field = f"{section}.{key}"
                if key not in readers:
                    fail(f"the key {field} is not known")
                try:
                    settings[field] = readers[key](value)
                except ValueError as error:
                    fail(f"{field}: {error}")
        elif section == "plan":
            for key, value in table.items():
                if key != "mapping":
                    fail(f"the key plan.{key} is not known")
                settings["plan.mapping"] = str(base / v.text(value))
        elif section == "paths":
            for name, value in table.items():
                if not v.BRACE_NAME.fullmatch(name):
                    fail(f"paths.{name}: a name is lower-case letters, digits and _, starting with a letter or _")
                if name in v.RESERVED:
                    fail(f"paths.{name}: {{{name}}} is reserved for the fields of the plan; give the path another name")
                if name in v.PLACES:
                    fail(f"paths.{name}: {{{name}}} is a name of the tool in its summary and report; give the path another name")
                settings[f"paths.{name}"] = str(base / v.text(value))
        else:
            fail(f"the key {section} is not known")
    return settings


class Settings:
    """The settings in effect, each with the place it came from."""

    def __init__(self):
        self.values = {}

    def apply(self, settings, source):
        for key, value in settings.items():
            self.values[key] = (value, source)

    def get(self, key, default=None):
        return self.values.get(key, (default, "default"))[0]

    @property
    def paths(self):
        return {key[len("paths."):]: value for key, (value, _) in self.values.items() if key.startswith("paths.")}

    def lines(self):
        return [f"{key} = {value!r}  ({source})" for key, (value, source) in sorted(self.values.items())]


def load(plan_path, config_argument=None, arguments=None, environ=None):
    """The settings in effect for a plan: the project's file, the personal one, then the arguments."""
    settings = Settings()
    project = project_file(Path(plan_path).resolve().parent)
    if project:
        settings.apply(read_file(project), str(project))
    personal = personal_file(config_argument, environ)
    if personal:
        settings.apply(read_file(personal), str(personal))
    settings.apply(arguments or {}, "argument")
    return settings
