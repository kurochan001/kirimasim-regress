# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Open a saved diagnostic waveform through the WCP stream protocol."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.viewer import SavedWave, open_wave, simulator_error  # noqa: E402

PLAN = """
[plan]
name = "Viewer fixture"
[defaults]
out_arg = "--out"
wave_arg = ["--wave"]
timeout = "10s"
[[item]]
id = "i"
[[item.test]]
name = "first"
script = "runner.py"
seeds = [21]
wave_signals = ["tb.a", "tb.b"]
"""
TRACE = """
$timescale 1ps $end
$scope module tb $end
$var wire 1 ! a $end
$var wire 1 ? b $end
$upscope $end
$enddefinitions $end
#0 0! 0?
#5000 1!
"""
RUNNER = f"""
import argparse
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument("--out", type=Path)
parser.add_argument("--wave", action="store_true")
args = parser.parse_args()
if args.wave:
    args.out.mkdir()
    (args.out / "sample.vcd").write_text({TRACE!r}, encoding="utf-8")
    raise SystemExit(0)
print("FATAL: example symptom")
print("    Time: 5000  Scope: tb")
raise SystemExit(1)
"""


def packed(message):
    return json.dumps(message).encode("utf-8") + b"\0"


def fake_viewer(listener, request_count, commands):
    stream, _ = listener.accept()
    with stream:
        stream.settimeout(5)
        reader = stream.makefile("rb")

        def receive():
            frame = bytearray()
            while (char := reader.read(1)) != b"\0":
                if not char:
                    raise EOFError("test client closed the WCP stream")
                frame.extend(char)
            return json.loads(frame)

        greeting = receive()
        response = packed({"type": "greeting", "version": "0", "commands": commands})
        stream.sendall(response[:9])
        stream.sendall(response[9:])
        requests = []
        for _ in range(request_count):
            request = receive()
            requests.append(request)
            frames = packed({"type": "response", "command": "ack"})
            if request["command"] == "load":
                frames = packed({"type": "event", "event": "waveforms_loaded", "source": request["source"]}) + frames
            stream.sendall(frames)
    return greeting, requests


class ViewerTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            status = cli.main(list(map(str, args)))
        return status, out.getvalue(), err.getvalue()

    def test_view_uses_failed_time_in_saved_diagnostic_and_report_links_the_attempt(self):
        plan = self.root / "plan.toml"
        plan.write_text(PLAN, encoding="utf-8")
        (self.root / "runner.py").write_text(RUNNER, encoding="utf-8")
        config = self.root / "config.toml"
        config.touch()
        workbook = self.root / "plan.xlsx"
        self.assertEqual(self.invoke("plan", "export", plan, "--xlsx", workbook)[0], 0)
        self.assertEqual(self.invoke("plan", "export", plan, "--json")[1],
                         self.invoke("plan", "export", workbook, "--json")[1])
        saved = self.root / "saved"
        code, _, error = self.invoke("run", plan, "--config", config, "--out", saved, "--wave-rerun", "-j", 1)
        self.assertEqual(code, 1, error)
        with socket.create_server(("127.0.0.1", 0)) as listener, ThreadPoolExecutor(max_workers=1) as pool:
            listener.settimeout(5)
            port = listener.getsockname()[1]
            commands = ["load", "add_variables", "cursor_set", "add_markers", "set_viewport_to"]
            future = pool.submit(fake_viewer, listener, 5, commands)
            code, out, error = self.invoke("view", saved, "first/21", "--port", port)
            self.assertEqual(code, 0, error)
            self.assertIn("Cursor and marker at 5000000 fs", out)
            greeting, requests = future.result(timeout=6)
        self.assertIn("waveforms_loaded", greeting["commands"])
        self.assertEqual([request["command"] for request in requests],
                         ["load", "add_variables", "set_cursor", "add_markers", "set_viewport_to"])
        self.assertTrue(requests[0]["source"].endswith("/first/21/attempt-2/out/sample.vcd"))
        self.assertEqual(requests[1]["variables"], ["tb.a", "tb.b"])
        self.assertEqual(requests[2]["timestamp"], 5000)
        self.assertEqual(requests[3]["markers"][0]["time"], 5000)
        self.assertEqual(requests[4]["timestamp"], 5000)
        code, _, error = self.invoke("report", saved)
        self.assertEqual(code, 0, error)
        book = load_workbook(saved / "report.xlsx", read_only=True)
        try:
            self.assertIn("first/21/attempt-2 --waveform out/sample.vcd", book["Tests"]["H2"].value)
        finally:
            book.close()
        code, _, error = self.invoke("view", saved, "first/21", "--waveform", "../sample.vcd")
        self.assertEqual(code, 2)
        self.assertIn("relative file path", error)

    def test_view_with_no_error_time_loads_without_positioning(self):
        path = self.root / "unseeded.vcd"
        path.write_text(TRACE, encoding="utf-8")
        with socket.create_server(("127.0.0.1", 0)) as listener, ThreadPoolExecutor(max_workers=1) as pool:
            listener.settimeout(5)
            future = pool.submit(fake_viewer, listener, 1, ["load"])
            self.assertIsNone(open_wave(SavedWave(path, [], None, None, 1000), listener.getsockname()[1]))
            _, requests = future.result(timeout=6)
        self.assertEqual(requests, [{"type": "command", "command": "load", "source": str(path)}])

    def test_kirimasim_position_uses_steps_and_precision(self):
        path = self.root / "recorded.fst"
        result = {"schema": "kirimasim.result/1", "first_error": {"scope": "tb.u_fifo",
                  "time": {"steps": "5000", "precision": "1ps", "text": "display text"}},
                  "files": {"waveforms": ["previous/recorded.fst"]}}
        (self.root / "result.json").write_text(json.dumps(result), encoding="utf-8")
        self.assertEqual(simulator_error(self.root, path, None, ""), (5_000_000, 1000, "tb.u_fifo"))
        other = self.root / "different.ghw"
        self.assertEqual(simulator_error(self.root, other, None, ""), (5_000_000, None, "tb.u_fifo"))


if __name__ == "__main__":
    unittest.main()
