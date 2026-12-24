# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The adapters of Icarus Verilog and kirimasim (M1c; docs/notes/m1c-proposal.md).

An adapter says how to build and run a test with one simulator and how to read
its outputs. Only documented outputs are read: exit codes, logs, and kirimasim's
result file (principle 1 of docs/PLAN.md).
"""

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from kirimasim_regress.first_errors import from_root
from kirimasim_regress.run.judge import judge, read_log
from kirimasim_regress.run.kirimasim_coverage import PLAN_KINDS


def absolute(words, root):
    """Words of files and options, with each one that is not an option made absolute against the root."""
    out = []
    for word in words:
        if word.startswith(("-", "+")) or Path(word).is_absolute():
            out.append(word)
        else:
            out.append(str(Path(root) / word))
    return out


def first_line(lines, pattern):
    expression = re.compile(pattern)
    return next((line for line in lines if expression.search(line)), "")


class Icarus:
    """iverilog builds once for each build; vvp -n runs each attempt."""

    name = "icarus"
    needs_build = True

    def __init__(self, command="iverilog"):
        self.iverilog = command
        beside = Path(shutil.which(command) or command).with_name("vvp")
        self.vvp = str(beside) if beside.is_file() else "vvp"

    def version(self):
        try:
            with tempfile.TemporaryDirectory() as directory:
                result = subprocess.run([self.iverilog, "-V"], capture_output=True, text=True, errors="replace",
                                        cwd=directory)
        except OSError as error:
            return f"not found: {error}"
        return (result.stdout or result.stderr).splitlines()[0] if (result.stdout or result.stderr) else ""

    def build_command(self, build, directory, root, fill):
        command = [self.iverilog, "-g2012", "-o", str(directory / "sim.vvp")]
        if build.get("top"):
            command += ["-s", build["top"]]
        return command + absolute([fill(w) for w in build.get("options", [])], root) + \
            absolute([fill(w) for w in build.get("files", [])], root)

    def run_command(self, run, build, build_directory, root, fill, code_goals=None):
        return [self.vvp, "-n", str(build_directory / "sim.vvp")] + [fill(a) for a in run.spec.get("args", [])]

    def classify_build(self, exit_code, log):
        if exit_code == 0:
            return "pass", "", ""
        lines = read_log(log) if Path(log).is_file() else []
        return "fail", "build failed", first_line(lines, r"error") or (lines[-1] if lines else "")

    def classify(self, run, log, deadline_reached):
        if run.exit_code is not None and run.exit_code < 0:
            return "error", f"signal {-run.exit_code}", ""
        lines = read_log(log) if Path(log).is_file() else []
        message = first_line(lines, r"^(ERROR|FATAL):")
        klass, reason, first = judge(run.exit_code, log, run.spec.get("pass", {}))
        if klass == "fail" and reason.startswith("exit code") and message:
            return klass, reason, message
        if klass == "pass" and message:
            return "fail", "error message", message
        return klass, reason, first


class Kirimasim:
    """kirimasim compiles in each run; its result file of P10 M1 gives the stage and the first error."""

    name = "kirimasim"
    needs_build = False

    def __init__(self, command="kirimasim", root=None):
        self.command, self.root = command, root

    def version(self):
        try:
            with tempfile.TemporaryDirectory() as directory:  # a build may write files where it runs
                result = subprocess.run([self.command, "--version"], capture_output=True, text=True,
                                        errors="replace", cwd=directory)
        except OSError as error:
            return f"not found: {error}"
        return result.stdout.splitlines()[0] if result.stdout else result.stderr.strip()

    def has_p10_m1(self):
        """True when kirimasim accepts --result and --fail-on-error (CLI.md 2: unknown options give 2);
        None when the command cannot be started."""
        with tempfile.TemporaryDirectory() as directory:
            probe = Path(directory) / "probe.sv"
            probe.write_text("module probe; endmodule\n", encoding="utf-8")
            result_file = Path(directory) / "probe.json"
            try:
                result = subprocess.run([self.command, "--fail-on-error", f"--result={result_file}", "parse",
                                         str(probe)], capture_output=True, text=True, errors="replace",
                                        cwd=directory)
            except OSError:
                return None
            return result.returncode == 0 and result_file.is_file()

    def coverage_options(self, directory, root, code_goals, given):
        """The options that make a run write its coverage, less those that the plan already gives."""
        options = [f"--coverage={directory / 'coverage.json'}", f"--coverage-root={root}"]
        if code_goals:
            kinds = [name for name, fields in PLAN_KINDS.items() if any(field in goal for goal in code_goals for field in fields)]
            options.append(f"--code-coverage={','.join(kinds)}")
            options += [f"--coverage-scope={scope}" for scope in dict.fromkeys(goal["scope"] for goal in code_goals)]
        names = {word.partition("=")[0] for word in given[:given.index("--run-args") if "--run-args" in given else None]}
        return [option for option in options if option.partition("=")[0] not in names]

    def run_command(self, run, build, build_directory, root, fill, code_goals=None):
        """The command of a run. It writes its coverage when code_goals is a list, which can be empty."""
        command = [self.command]
        if build.get("top"):
            command.append(f"--top={build['top']}")
        command.append(f"--result={run.directory / 'result.json'}")
        if build.get("fail_on_error", True):
            command.append("--fail-on-error")
        if run.seed is not None:
            command.append(f"--seed={run.seed}")
        if run.timeout is not None:
            command.append(f"--max-wall-time={run.timeout}")
        if run.wave:
            command.append(f"--wave={run.directory / 'wave.vcd'}")
        options, args = [fill(w) for w in build.get("options", [])], [fill(a) for a in run.spec.get("args", [])]
        if code_goals is not None:
            command += self.coverage_options(run.directory, root, code_goals, options + args)
        return command + absolute(options, root) + absolute([fill(w) for w in build.get("files", [])], root) + args

    def classify(self, run, log, deadline_reached):
        """The class of a run by the refined table of the M1c proposal."""
        try:
            result = json.loads((run.directory / "result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            result = None
        code = run.exit_code
        if result is None:
            if deadline_reached:
                return "timeout", "time limit", ""
            return "error", "no result file" if code is not None and code >= 0 else f"signal {-code}", ""
        first = dict(result.get("first_error") or {})
        if first.get("file") and self.root is not None:
            # kirimasim names the file relative to the directory it ran in, the attempt's; show it from the root.
            first["file"] = from_root(first["file"], run.directory, self.root)
        where = ":".join(str(first[k]) for k in ("file", "line") if first.get(k))
        time = (first.get("time") or {}).get("text") if isinstance(first.get("time"), dict) else None
        message = " ".join(part for part in (where + ":" if where else "", first.get("message", ""),
                                             f"[{time}]" if time else "") if part)
        stage, kind = result.get("stage"), first.get("kind")
        if code == 0:
            klass, reason, found = judge(0, log, run.spec.get("pass", {}))
            return klass, reason, found or message
        if code == 1:
            return "fail", kind or (result.get("end") or {}).get("reason") or "fail", message
        if code == 2:
            if stage == "elaboration":
                return "fail", "limit" if kind == "limit" else "build", message
            if stage == "lowering":
                return ("fail", "unsupported", message) if kind == "unsupported" else ("error", "lowering", message)
            if stage == "simulation":
                return "fail", "run-time error", message
            return "error", stage or "exit code 2", message
        if code == 3:
            return "error", "internal", message
        if code in (4, 5):
            return "timeout", (result.get("end") or {}).get("reason") or "time limit", message
        if code == 6:
            return "fail", "resource limit", message
        if code == 130:
            return ("timeout", "time limit", message) if deadline_reached else ("not run", "interrupted", message)
        return "error", f"exit code {code}", message


def adapter_for(simulator, settings, root=None):
    command = settings.get(f"simulator.{simulator}.command")
    if simulator == "icarus":
        return Icarus(command or "iverilog")
    if simulator == "kirimasim":
        return Kirimasim(command or "kirimasim", root)
    return None
