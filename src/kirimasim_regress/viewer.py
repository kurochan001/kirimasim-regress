# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Open a saved regression waveform in a local WCP viewer."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
import socket
import time

from kirimasim_regress.plan.log_goals import relative_path
from kirimasim_regress.plan.model import effective, tests
from kirimasim_regress.report import load_plan, read_results
from kirimasim_regress.run.log_coverage import file_inside
from kirimasim_regress.wave_artifacts import attempt_path, available
from kirimasim_regress.waveforms import Trace, UNIT_FS

PORT = 54321
COMMAND_TIMEOUT = 5
LOAD_TIMEOUT = 45
FRAME_LIMIT = 1024 * 1024
READY = "waveforms_loaded"
LOG_TIME = re.compile(r"\s*Time:\s*([0-9]+)\s+Scope:\s*(\S+)\s*")


class WcpError(RuntimeError):
    """The viewer was unable to carry out a WCP request."""


class Wcp:
    def __init__(self, stream):
        self.stream = stream
        self.buffer = bytearray()
        self.loaded = None
        self.ready = False
        self.commands = set()

    def send(self, message):
        data = json.dumps(message, ensure_ascii=False).encode("utf-8")
        self.stream.settimeout(COMMAND_TIMEOUT)
        self.stream.sendall(data + b"\0")

    def receive(self, deadline):
        while True:
            end = self.buffer.find(b"\0")
            if end >= 0:
                message = bytes(self.buffer[:end])
                del self.buffer[:end + 1]
                try:
                    response = json.loads(message)
                except (UnicodeError, ValueError):
                    raise WcpError("the viewer returned an invalid WCP message") from None
                if not isinstance(response, dict):
                    raise WcpError("the viewer returned an invalid WCP message")
                return response
            if len(self.buffer) >= FRAME_LIMIT:
                raise WcpError("the viewer returned an oversized WCP message")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("the viewer did not answer in time")
            self.stream.settimeout(remaining)
            chunk = self.stream.recv(min(65536, FRAME_LIMIT - len(self.buffer)))
            if not chunk:
                raise WcpError("the viewer closed its WCP connection")
            self.buffer.extend(chunk)

    def reply(self, expected, wait=COMMAND_TIMEOUT):
        deadline = time.monotonic() + wait
        while True:
            response = self.receive(deadline)
            if response.get("type") == "event":
                if response.get("event") == READY and response.get("source") in (None, self.loaded):
                    self.ready = True
            elif response.get("type") == "error":
                raise WcpError(str(response.get("message") or response.get("error") or "the viewer rejected a request"))
            elif response.get("type") == expected:
                return response
            else:
                raise WcpError(f"expected a WCP {expected} message")

    def greet(self):
        self.send({"type": "greeting", "version": "0", "commands": [READY]})
        reply = self.reply("greeting")
        commands = reply.get("commands")
        if reply.get("version") != "0" or not isinstance(commands, list) or any(not isinstance(c, str) for c in commands):
            raise WcpError("the viewer did not advertise WCP version 0 and its commands")
        self.commands = set(commands)

    def command(self, name, **fields):
        self.send({"type": "command", "command": name, **fields})
        return self.reply("response")

    def load(self, path):
        if "load" not in self.commands:
            raise WcpError("the viewer does not support loading files through WCP")
        self.loaded, self.ready = str(path), False
        self.command("load", source=self.loaded)
        deadline = time.monotonic() + LOAD_TIMEOUT
        while not self.ready:
            response = self.receive(deadline)
            if response.get("type") != "event":
                raise WcpError("the viewer did not confirm that the waveform was loaded")
            if response.get("event") == READY and response.get("source") in (None, self.loaded):
                self.ready = True

    def display(self, signals, scope):
        if signals and "add_variables" in self.commands:
            self.command("add_variables", variables=signals)
        elif (signals or scope) and "add_items" in self.commands:
            self.command("add_items", items=signals or [scope], recursive=False)
        elif scope and "add_scope" in self.commands:
            self.command("add_scope", scope=scope, recursive=False)
        elif signals or scope:
            raise WcpError("the viewer cannot add the requested signals")

    def position(self, ticks, name):
        legacy = "cursor_set" in self.commands and "set_cursor" not in self.commands
        if "add_markers" not in self.commands or "set_viewport_to" not in self.commands or not (
            legacy or "set_cursor" in self.commands
        ):
            raise WcpError("the viewer does not support the cursor, marker and viewport operations")
        self.command("set_cursor", timestamp=ticks)
        marker = {"name": name, "move_focus": True}
        if legacy:
            self.command("add_markers", markers=[{**marker, "time": ticks}])
        else:
            self.command("add_markers", items=[{**marker, "timestamp": ticks}])
        self.command("set_viewport_to", timestamp=ticks)


@dataclass
class SavedWave:
    path: Path
    signals: list[str]
    scope: str | None
    time_fs: int | None
    scale: int | None


def parse_selector(text):
    match = re.fullmatch(r"([^/]+)/(unseeded|[0-9]+)(?:/attempt-([1-9][0-9]*))?", text)
    if not match:
        raise ValueError("select a waveform as <test>/<seed>[/attempt-<n>], using unseeded for no seed")
    name, seed, attempt = match.groups()
    return name, None if seed == "unseeded" else int(seed), int(attempt) if attempt else None


def pick_wave(directory, rows, requested):
    name = relative_path(requested) if requested is not None else None
    for row in sorted(rows, key=lambda record: (record["wave"], record["attempt"])):
        attempt = attempt_path(directory, row)
        paths = available(attempt)
        if name is not None:
            paths = [path for path in paths if path.as_posix() == name.as_posix()]
        if len(paths) > 1:
            raise ValueError("the attempt has several waveforms; select one with --waveform: "
                             + ", ".join(path.as_posix() for path in paths))
        if paths:
            return row, attempt / paths[0]
    raise ValueError("no matching waveform is available in the selected attempt")


def vcd_scale(path):
    if path.suffix.lower() == ".vcd":
        try:
            with path.open(encoding="utf-8") as stream:
                return Trace(path, stream).scale
        except (OSError, ValueError):
            pass
    return None


def simulator_error(attempt, path, scale, first_message):
    if attempt is None:
        return None, scale, None
    try:
        result = json.loads(file_inside(attempt, "result.json").read_text(encoding="utf-8"))
        if result.get("schema") == "kirimasim.result/1":
            first = result.get("first_error") or {}
            scope = first.get("scope") if isinstance(first.get("scope"), str) else None
            timing = first.get("time") or {}
            precision = re.fullmatch(r"(1|10|100)(fs|ps|ns|us|ms|s)", str(timing.get("precision")))
            steps = re.fullmatch(r"[0-9]+", str(timing.get("steps")))
            if precision and steps:
                native = int(precision[1]) * UNIT_FS[precision[2]]
                files = result.get("files", {}).get("waveforms", [])
                if scale is None and any(isinstance(name, str) and Path(name).name == path.name for name in files):
                    scale = native
                return int(steps[0]) * native, scale, scope
            return None, scale, scope
    except (AttributeError, OSError, TypeError, ValueError):
        pass
    if first_message and scale is not None and path.suffix.lower() == ".vcd":
        try:
            with file_inside(attempt, "output.log").open(encoding="utf-8", errors="replace") as stream:
                for line in stream:
                    if line.strip() == first_message.strip():
                        found = LOG_TIME.fullmatch(line) or LOG_TIME.fullmatch(next(stream, ""))
                        if found:
                            return int(found[1]) * scale, scale, found[2]
                        break
        except (OSError, ValueError):
            pass
    return None, scale, None


def prepare(directory, selector, waveform=None, signals=None, time_fs=None):
    name, seed, attempt = parse_selector(selector)
    metadata = json.loads((directory / "regression.json").read_text(encoding="utf-8"))
    if (not isinstance(metadata, dict) or metadata.get("schema") != "kirimasim-regress.regression/1"
        or type(metadata.get("finished")) is not bool):
        raise ValueError("invalid saved regression metadata")
    original, _ = load_plan(directory, metadata["plan"], None, None, True, None)
    matching = [row for row in read_results(directory / "results.jsonl", metadata["finished"])
                if row["kind"] == "test" and row["test"].casefold() == name.casefold() and row["seed"] == seed]
    selected, path = pick_wave(directory, (row for row in matching if attempt is None or row["attempt"] == attempt), waveform)
    model = original.model
    spec = next((effective(test, model["defaults"]) for _, _, item, test in tests(model)
                 if item["id"] == selected["item"] and test["name"] == selected["test"]), {})
    configured = list(dict.fromkeys(signals or spec.get("wave_signals", [])))
    scale = vcd_scale(path)
    recorded, scale, scope = simulator_error(attempt_path(directory, selected), path, scale, selected["first_error"])
    if recorded is None and selected["wave"]:
        primary = next((row for row in matching if row["item"] == selected["item"] and not row["wave"]), None)
        if primary and (prior := attempt_path(directory, primary)):
            recorded, scale, scope = simulator_error(prior, path, scale, primary["first_error"])
    return SavedWave(path, configured, scope, time_fs if time_fs is not None else recorded, scale)


def open_wave(wave, port, marker_name="First error"):
    with socket.create_connection(("127.0.0.1", port), timeout=COMMAND_TIMEOUT) as stream:
        client = Wcp(stream)
        client.greet()
        client.load(wave.path)
        client.display(wave.signals, wave.scope)
        if wave.time_fs is None:
            return None
        if not wave.scale or wave.time_fs % wave.scale:
            return "The waveform precision is unavailable or cannot represent the requested position."
        client.position(wave.time_fs // wave.scale, marker_name)
    return None
