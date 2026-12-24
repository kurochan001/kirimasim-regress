# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of tools/kirimasim_shims.py with small stand-ins for the script of the corpus."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import kirimasim_shims  # noqa: E402

CORPUS = '''
import hashlib, json
from pathlib import Path

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write(path, value):
    Path(path).write_text(json.dumps(value))

def write_shim(path, mode):
    Path(path).write_text("adapter " + mode)
'''
NEWER = '''
def binary_config(binary):
    Path(binary).chmod(0o555)
    return dict(binary=str(binary), binary_sha256=digest(binary), binary_identity=[Path(binary).stat().st_size])
'''


class ShimTests(unittest.TestCase):
    def test_the_settings_follow_the_script_of_the_corpus(self):
        for name, script, extra in (("pinned", CORPUS, set()), ("newer", CORPUS + NEWER, {"binary_identity"})):
            with self.subTest(corpus=name), TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                (root / "tools").mkdir()
                (root / "tools/run_kirimasim_examples.py").write_text(script, encoding="utf-8")
                simulator = root / "kirimasim"
                simulator.write_text(f"#!{sys.executable}\nprint('kirimasim stand-in')\n", encoding="utf-8")
                simulator.chmod(0o755)
                commands, settings, version = kirimasim_shims.write(root, simulator, root / "out", 60)
                config = json.loads(settings.read_text(encoding="utf-8"))
                self.assertEqual(set(config), {"binary", "binary_sha256", "version", "events", "timeout"} | extra)
                self.assertEqual((config["binary"], config["version"], config["timeout"]),
                                 (str(commands / "kirimasim"), "kirimasim stand-in", 60))
                self.assertTrue(Path(config["events"]).is_dir())
                self.assertEqual({path.name for path in commands.iterdir()}, {"iverilog", "kirimasim", "vvp"})


if __name__ == "__main__":
    unittest.main()
