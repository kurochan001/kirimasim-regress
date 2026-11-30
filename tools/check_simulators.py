#!/usr/bin/env python3
# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Run small designs on the real simulators and print how the adapters class each run (M1c).

The unit tests use stand-ins of the simulators, so that CI needs none. This
script checks the adapters against the real ones that it is given or finds in
PATH: Icarus Verilog (iverilog and vvp) and kirimasim. Its output goes into the
record of M1c (docs/notes/m1c-proposal.md, "Exit criteria").

    python3 tools/check_simulators.py [--iverilog PATH] [--kirimasim PATH]
"""

import argparse
import io
import json
import shutil
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kirimasim_regress import cli  # noqa: E402

DESIGNS = {
    "finish": "module tb; initial $finish; endmodule\n",
    "fatal": 'module tb; initial $fatal(1, "bad"); endmodule\n',
    "error": 'module tb; initial begin $error("oops"); $finish; end endmodule\n',
    "broken": "module tb; initial begin x = 1; end endmodule\n",
}


def check(simulator, command, directory):
    root = Path(directory) / simulator
    (root / ".git").mkdir(parents=True)
    (root / "kirimasim-regress.toml").write_text(f'[simulator.{simulator}]\ncommand = "{command}"\n',
                                                 encoding="utf-8")
    lines = ['[plan]', f'name = "{simulator}"', "", "[defaults]", 'timeout = "60s"', ""]
    for name, text in DESIGNS.items():
        (root / f"{name}.sv").write_text(text, encoding="utf-8")
        lines += ["[[build]]", f'name = "{name}_tb"', f'simulator = "{simulator}"', f'files = ["{name}.sv"]',
                  'top = "tb"', ""]
    for name in DESIGNS:
        lines += ["[[item]]", f'id = "{name.upper()}"', "", "  [[item.test]]", f'  name = "{name}"',
                  f'  build = "{name}_tb"', ""]
    (root / "plan.toml").write_text("\n".join(lines), encoding="utf-8")
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        cli.main(["run", str(root / "plan.toml"), "--out", str(root / "out"), "--config",
                  str(root / "kirimasim-regress.toml")])
    record = json.loads((root / "out/regression.json").read_text(encoding="utf-8"))
    print(f"{simulator}: {record['simulators'].get(simulator, '')}")
    for line in (root / "out/results.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["kind"] == "test":
            print(f"  {row['test']:7} exit {row['exit_code']!s:4} {row['class']:8} {row['reason']:22} "
                  f"{row['first_error']}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--iverilog", default=shutil.which("iverilog"), help="the iverilog command (default: PATH)")
    p.add_argument("--kirimasim", default=shutil.which("kirimasim"), help="the kirimasim command (default: PATH)")
    a = p.parse_args(argv)
    with tempfile.TemporaryDirectory() as directory:
        for simulator, command in (("icarus", a.iverilog), ("kirimasim", a.kirimasim)):
            if command:
                check(simulator, str(Path(command).resolve()), directory)
            else:
                print(f"{simulator}: not found, not run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
