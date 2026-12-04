# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Locate the first observed settled-value difference in VCD or decoded FST."""

from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
import re
import subprocess
from tempfile import TemporaryFile

SCHEMA = "kirimasim-regress.wave-diff/1"
UNIT_FS = {"fs": 1, "ps": 10**3, "ns": 10**6, "us": 10**9, "ms": 10**12, "s": 10**15}
DIGITAL = {"bit", "integer", "logic", "parameter", "reg", "supply0", "supply1", "time", "tri", "tri0",
           "tri1", "triand", "trior", "trireg", "wand", "wire", "wor"}
BITS = re.compile(r"[01xz]+", re.IGNORECASE)
RANGE = re.compile(r"\[-?[0-9]+(?::-?[0-9]+)?\]")
METADATA = {"$comment", "$date", "$version"}
DUMPS = {"$dumpvars", "$dumpall", "$dumpon", "$dumpoff"}


@dataclass(frozen=True)
class Signal:
    code: str
    width: int
    kind: str
    selection: str


@dataclass
class Slot:
    time_fs: int
    updates: dict[str, str]
    reset: bool


class Trace:
    def __init__(self, path, stream):
        self.path = path
        self.tokens = (token for line in stream for token in line.split())
        self.signals = {}
        self.codes = {}
        self.scale = None
        self.header()

    def error(self, detail):
        return ValueError(f"{self.path.name}: {detail}")

    def declaration(self):
        fields = []
        for token in self.tokens:
            if token == "$end":
                return fields
            fields.append(token)
        raise self.error("a VCD directive has no $end")

    def variable(self, fields, scope):
        if len(fields) < 4 or not re.fullmatch(r"[1-9][0-9]*", fields[1]):
            raise self.error("an invalid $var does not declare a positive width")
        kind, width, code, reference, *tail = fields
        selection = "".join(tail)
        if selection and not RANGE.fullmatch(selection):
            raise self.error(f"invalid range for signal {reference!r}")
        if selection and ":" not in selection:
            reference += selection if not reference.endswith(selection) else ""
            selection = ""
        name = ".".join((*scope, reference))
        if name in self.signals:
            raise self.error(f"signal {name!r} is declared more than once")
        signal = Signal(code, int(width), "bits" if kind in DIGITAL else kind, selection)
        earlier = self.codes.setdefault(code, signal)
        if (earlier.width, earlier.kind) != (signal.width, signal.kind):
            raise self.error(f"incompatible declarations for identifier {code!r}")
        self.signals[name] = signal

    def header(self):
        scope = []
        for directive in self.tokens:
            if directive not in METADATA | {"$scope", "$upscope", "$timescale", "$var", "$enddefinitions"}:
                raise self.error(f"unknown VCD header directive {directive!r}")
            fields = self.declaration()
            if directive in METADATA:
                continue
            if directive == "$scope" and len(fields) == 2:
                scope.append(fields[1])
            elif directive == "$upscope" and not fields and scope:
                scope.pop()
            elif directive == "$timescale" and self.scale is None:
                matched = re.fullmatch(r"(1|10|100)(fs|ps|ns|us|ms|s)", "".join(fields))
                if not matched:
                    raise self.error("invalid VCD timescale")
                self.scale = int(matched[1]) * UNIT_FS[matched[2]]
            elif directive == "$var":
                self.variable(fields, scope)
            elif directive == "$enddefinitions" and not fields:
                if self.scale is None or scope:
                    raise self.error("the VCD header needs a timescale and closed scopes")
                return
            else:
                raise self.error(f"invalid VCD header directive {directive!r}")
        raise self.error("the VCD header has no $enddefinitions")

    def changes(self, token):
        prefix = token[0].lower()
        if prefix in "01xz":
            value, code = prefix, token[1:]
        elif prefix in "brs":
            value, code = token[1:], next(self.tokens, None)
        else:
            raise self.error(f"unknown VCD value token {token!r}")
        if code not in self.codes or not value:
            raise self.error(f"invalid value change for identifier {code!r}")
        return prefix, code, value

    def slots(self, codes):
        tick = 0
        present, reset, enabled = False, False, True
        updates = {}
        dump = None
        for token in self.tokens:
            if token.startswith("#"):
                if dump or not re.fullmatch(r"#[0-9]+", token):
                    raise self.error(f"invalid VCD timestamp {token!r}")
                moment = int(token[1:]) * self.scale
                if moment < tick:
                    raise self.error("VCD timestamps go backwards")
                if moment != tick:
                    if present:
                        yield Slot(tick, updates, reset)
                    tick, updates, reset = moment, {}, False
                present = True
            elif token == "$comment":
                self.declaration()
            elif token in DUMPS and dump is None:
                dump = token
                if token == "$dumpoff":
                    enabled, reset, present = False, True, True
                    updates.clear()
                elif token == "$dumpon":
                    enabled, present = True, True
            elif token == "$end" and dump is not None:
                dump = None
            else:
                prefix, code, value = self.changes(token)
                present = True
                if enabled and code in codes:
                    width = self.codes[code].width
                    if prefix in "rs" or not BITS.fullmatch(value) or len(value) > width or (prefix != "b" and width != 1):
                        raise self.error(f"invalid digital value {value!r} for identifier {code!r}")
                    value = value.lower()
                    padding = value[0] if value[0] in "xz" else "0"
                    updates[code] = value.rjust(width, padding)
        if dump is not None:
            raise self.error(f"unterminated {dump}")
        if present:
            yield Slot(tick, updates, reset)


def selected_signals(traces, names):
    left, right = (trace.signals for trace in traces)
    if names:
        selected = sorted(set(names))
        unsupported = []
    else:
        eligible = [{name for name, signal in side.items() if signal.kind == "bits"} for side in (left, right)]
        if eligible[0] != eligible[1]:
            differing = ", ".join(sorted(eligible[0] ^ eligible[1])[:8])
            raise ValueError(f"digital signal declarations differ ({differing}); use --signal to select a common scope")
        selected = sorted(eligible[0])
        unsupported = sorted((left.keys() | right.keys()) - set(selected))
    for name in selected:
        if name not in left or name not in right:
            raise ValueError(f"signal {name!r} is missing from one trace")
        before, after = left[name], right[name]
        if before.kind != "bits" or after.kind != "bits":
            raise ValueError(f"signal {name!r} has an unsupported value type")
        if (before.width, before.selection) != (after.width, after.selection):
            raise ValueError(f"signal {name!r} has different widths or ranges")
    return selected, unsupported


def compare_slots(traces, signals, unsupported):
    channels = [defaultdict(list), defaultdict(list)]
    for channel, trace in zip(channels, traces):
        for name in signals:
            channel[trace.signals[name].code].append(name)
    streams = [trace.slots(channel.keys()) for trace, channel in zip(traces, channels)]
    upcoming = [next(stream, None) for stream in streams]
    starts = [slot.time_fs if slot else None for slot in upcoming]
    overlap = max(starts) if None not in starts else None
    states = [{}, {}]
    last = [None, None]
    gaps = set()
    through = first = None
    while overlap is not None and any(upcoming):
        moment = min(slot.time_fs for slot in upcoming if slot is not None)
        if any(slot is None and moment > last[index] for index, slot in enumerate(upcoming)):
            break
        changed = set()
        for index, slot in enumerate(upcoming):
            if slot is None or slot.time_fs != moment:
                continue
            if slot.reset:
                states[index].clear()
                changed.update(signals)
            for code, value in slot.updates.items():
                for name in channels[index][code]:
                    states[index][name] = value
                    changed.add(name)
            last[index] = moment
            upcoming[index] = next(streams[index], None)
        if moment < overlap:
            continue
        if through is None:
            changed.update(signals)
        through = moment
        differences = []
        for name in sorted(changed):
            earlier, later = states[0].get(name), states[1].get(name)
            if earlier is None or later is None:
                gaps.add(name)
            elif earlier != later:
                differences.append({"signal": name, "earlier": earlier, "later": later})
        if differences:
            first = {"time_fs": moment, "signals": differences}
            break
    same_extent = starts[0] == starts[1] and last[0] == last[1] and not any(upcoming) if first is None else None
    incomplete = bool(not signals or gaps or unsupported or through is None or starts[0] != starts[1] or same_extent is False)
    status = "different" if first else ("incomplete" if incomplete else "equal")
    return {"status": status, "first_difference": first, "compared_from_fs": overlap if through is not None else None,
            "compared_through_fs": through, "same_extent": same_extent, "incomplete_evidence": incomplete,
            "signals_without_joint_values": sorted(gaps if through is not None else signals)}


@contextmanager
def trace_stream(path, decoder):
    if path.suffix.lower() != ".fst":
        with path.open(encoding="utf-8") as stream:
            yield stream
        return
    with TemporaryFile(mode="w+", encoding="utf-8") as stream:
        try:
            process = subprocess.run([decoder, "-f", str(path.resolve())], stdout=stream, stderr=subprocess.PIPE,
                                     text=True, errors="replace", check=False)
        except FileNotFoundError:
            raise FileNotFoundError(f"{path}: FST decoder {decoder!r} not found; install fst2vcd or use --fst2vcd") from None
        if process.returncode:
            detail = process.stderr.strip()[-1000:]
            raise ValueError(f"{path}: FST conversion failed (exit {process.returncode})" + (f": {detail}" if detail else ""))
        stream.seek(0)
        yield stream


def compare(earlier, later, names=(), decoder="fst2vcd"):
    with trace_stream(earlier, decoder) as left, trace_stream(later, decoder) as right:
        traces = (Trace(earlier, left), Trace(later, right))
        signals, unsupported = selected_signals(traces, names)
        result = compare_slots(traces, signals, unsupported)
    return {"schema": SCHEMA, "earlier": str(earlier), "later": str(later), "signals": signals,
            "timescales_fs": {"earlier": traces[0].scale, "later": traces[1].scale},
            "unsupported_signals": unsupported, **result}


def describe(found):
    first = found["first_difference"]
    if first:
        lines = [f"First observed difference at {first['time_fs']} fs"]
        lines.extend(f"- {row['signal']} — {row['earlier']} → {row['later']}" for row in first["signals"])
    else:
        lines = [f"Waveform comparison: {found['status']}"]
        if found["compared_through_fs"] is not None:
            lines.append(f"Compared through {found['compared_through_fs']} fs")
    if found["incomplete_evidence"]:
        lines.append("The traces have incomplete joint observations or include unsupported signals.")
    return lines
