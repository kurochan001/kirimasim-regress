#!/usr/bin/env python3
# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Write the corpus's commands that run kirimasim in place of Icarus Verilog (M1e).

lsi-verification-handbook runs its pure-Icarus examples on kirimasim through two
commands named iverilog and vvp, which its tools/run_kirimasim_examples.py
writes before it starts tools/run_regression.py. This script writes the same
commands and their settings file by calling that script's own functions, so
that kirimasim-regress can run the same runners with them first in PATH
(docs/notes/m1e-proposal.md, "kirimasim through the corpus's commands").

    python3 tools/kirimasim_shims.py --lsi <corpus> --kirimasim <binary> --out <directory>

It prints the two named paths for the configuration file:
kirimasim_shims (the directory of the commands) and kirimasim_adapter (their
settings, which the plan gives as KIRIMASIM_ADAPTER_CONFIG).
"""

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path


def corpus_script(root):
    path = Path(root).resolve() / "tools/run_kirimasim_examples.py"
    spec = importlib.util.spec_from_file_location("run_kirimasim_examples", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write(root, kirimasim, out, command_timeout):
    """The commands and their settings, as run_kirimasim_examples.run writes them before its regression."""
    corpus = corpus_script(root)
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    binary = out / "bin/kirimasim"
    binary.parent.mkdir()
    shutil.copy2(kirimasim, binary)
    events = out / "events"
    events.mkdir()
    version = subprocess.check_output([binary, "--version"], text=True, timeout=30, cwd=out).strip()
    # Since 025dfa7 the corpus also compares the identity of the binary, and its binary_config records it.
    # The pinned 2a9aa2f has no such function and reads the path and the SHA-256 alone.
    if hasattr(corpus, "binary_config"):
        config = corpus.binary_config(binary)
    else:
        config = dict(binary=str(binary), binary_sha256=corpus.digest(binary))
    config.update(version=version, events=str(events), timeout=command_timeout)
    corpus.write(out / "adapter.json", config)
    for name, mode in (("iverilog", "compile"), ("vvp", "run")):
        corpus.write_shim(binary.parent / name, mode)
    return binary.parent, out / "adapter.json", version


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--lsi", type=Path, required=True, help="a checkout of lsi-verification-handbook")
    p.add_argument("--kirimasim", type=Path, required=True, help="the kirimasim binary")
    p.add_argument("--out", type=Path, required=True, help="a new directory for the commands")
    p.add_argument("--command-timeout", type=float, default=60,
                   help="the commands' own limit in seconds, as run_kirimasim_examples.py's (default: 60)")
    a = p.parse_args(argv)
    if a.out.exists():
        p.error(f"{a.out} exists")
    shims, adapter, version = write(a.lsi, a.kirimasim, a.out, a.command_timeout)
    print(json.dumps({"version": version, "paths": {"kirimasim_shims": str(shims),
                                                    "kirimasim_adapter": str(adapter)}}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
