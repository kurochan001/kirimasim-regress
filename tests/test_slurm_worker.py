# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Slurm workers distinguish a child verdict from missing or changed evidence."""

import hashlib
import json
import os
import signal
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress.run.slurm_worker import CANCEL, SCHEMA, STARTED, STATUS, write_json  # noqa: E402


class SlurmWorkerTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.batch = self.root / "slurm" / "batch"
        self.batch.mkdir(parents=True)
        self.directory = self.root / "runs" / "attempt"
        self.directory.mkdir(parents=True)
        self.input = self.root / "settings.txt"
        self.input.write_text("reviewed", encoding="utf-8")
        self.request = {"directory": str(self.directory), "cwd": str(self.directory),
                        "command": [sys.executable, "-c", "from pathlib import Path; "
                                    "print(Path('copied.txt').read_text()); raise SystemExit(7)"],
                        "mark": f"fixture.{self.root.name}", "seconds": 10, "timeout_reason": "time limit 10s",
                        "env": {}, "path": [], "grace": 1, "log_limit": 10000,
                        "inputs": [{"kind": "settings", "file": str(self.input), "copy": "copied.txt",
                                    "sha256": hashlib.sha256(b"reviewed").hexdigest()}]}

    def invoke(self):
        manifest = self.batch / "manifest.json"
        write_json(manifest, {"schema": SCHEMA, "jobs": [self.request]})
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"),
                   SLURM_ARRAY_JOB_ID="145", SLURM_ARRAY_TASK_ID="0")
        process = subprocess.run([sys.executable, "-m", "kirimasim_regress.run.slurm_worker", str(manifest)],
                                 env=env, capture_output=True, timeout=20, text=True, check=False)
        self.assertEqual(process.returncode, 0, process.stderr)
        saved = json.loads((self.directory / STATUS).read_bytes())
        self.assertEqual((saved["schema"], saved["job"], saved["index"]), (SCHEMA, 145, 0))
        return saved

    def test_nonzero_child_returns_a_normal_worker_receipt(self):
        outcome = self.invoke()
        self.assertIsNone(outcome["class"])
        self.assertEqual(outcome["exit_code"], 7)
        self.assertTrue(outcome["cleanup"])
        self.assertTrue((self.directory / STARTED).is_file())
        self.assertEqual((self.directory / "output.log").read_text(encoding="utf-8"), "reviewed\n")

    def test_a_new_session_with_redirected_logs_affects_the_cleanup_receipt(self):
        self.request["command"] = [sys.executable, "-c", """
from pathlib import Path
import subprocess, sys
assert sys.stdin.buffer.read(1) == b""
child = subprocess.Popen(["/bin/sleep", "25"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         env={} if sys.platform == "darwin" else None)
Path("detached.pid").write_text(str(child.pid))
"""]
        pid_file = self.directory / "detached.pid"
        try:
            saved = self.invoke()
            self.assertEqual(saved["exit_code"], 0)
            self.assertEqual(saved["cleanup"], sys.platform != "darwin")
        finally:
            if pid_file.is_file() and sys.platform == "darwin":
                try:
                    os.kill(int(pid_file.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_worker_does_not_start_after_changed_settings_or_a_cancellation_marker(self):
        self.input.write_text("changed", encoding="utf-8")
        outcome = self.invoke()
        self.assertEqual(outcome["class"], "error")
        self.assertIn("settings changed before execution", outcome["reason"])
        self.assertFalse((self.directory / STARTED).exists())
        (self.batch / CANCEL).touch()
        outcome = self.invoke()
        self.assertEqual((outcome["class"], outcome["reason"]), ("not run", "interrupted"))
        self.assertFalse((self.directory / "output.log").exists())


if __name__ == "__main__":
    unittest.main()
