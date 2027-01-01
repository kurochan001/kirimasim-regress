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
from unittest.mock import patch

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.viewer import SavedWave, first_error_moment, open_wave, time_text, uvm_time  # noqa: E402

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

    def test_merged_wave_stays_next_to_its_original_failure(self):
        plan, config = self.root / "plan.toml", self.root / "config.toml"
        config.touch()
        plan.write_text(PLAN, encoding="utf-8")
        (self.root / "runner.py").write_text(RUNNER, encoding="utf-8")
        parts = [self.root / "one", self.root / "two"]
        for index, out in enumerate(parts, 1):
            status, _, error = self.invoke("run", plan, "--config", config, "--out", out, "--wave-rerun", "--shard", f"{index}/2")
            self.assertEqual(status, int(index == 1), error)
        saved = self.root / "whole"
        status, _, error = self.invoke("merge", *parts, "--out", saved)
        self.assertEqual(status, 1, error)
        self.assertEqual(self.invoke("report", saved)[0], 0)
        with socket.create_server(("127.0.0.1", 0)) as listener, ThreadPoolExecutor(max_workers=1) as pool:
            listener.settimeout(5)
            commands = ["load", "add_variables", "cursor_set", "add_markers", "set_viewport_to"]
            future = pool.submit(fake_viewer, listener, 5, commands)
            code, output, error = self.invoke("view", saved, "first/21", "--port", listener.getsockname()[1])
            self.assertEqual(code, 0, error)
            self.assertIn("5000000 fs", output)
            self.assertEqual(len(future.result(timeout=6)[1]), 5)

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

    def compare_in_viewers(self, earlier, later, counts, *options):
        with (socket.create_server(("127.0.0.1", 0)) as left, socket.create_server(("127.0.0.1", 0)) as right,
              ThreadPoolExecutor(max_workers=2) as pool):
            ports = [listener.getsockname()[1] for listener in (left, right)]
            commands = ["load", "add_variables", "cursor_set", "add_markers", "set_viewport_to"]
            calls = []
            for listener, count in zip((left, right), counts):
                listener.settimeout(5)
                calls.append(pool.submit(fake_viewer, listener, count, commands))
            result = self.invoke("wave-diff", earlier, later, "--view", *ports, "--json", *options)
            return result, [call.result(timeout=6)[1] for call in calls]

    def test_wave_diff_shows_the_first_difference_in_each_viewer(self):
        earlier, later = self.root / "earlier.vcd", self.root / "later.vcd"
        earlier.write_text(TRACE.replace("1ps", "1ns").replace("#5000 1!", "#5 0!") + "#10\n", encoding="utf-8")
        later.write_text(TRACE + "#10000\n", encoding="utf-8")
        (code, out, err), requests = self.compare_in_viewers(earlier, later, (5, 5))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["first_difference"]["time_fs"], 5_000_000)
        for path, ticks, side in zip((earlier, later), (5, 5000), requests):
            self.assertEqual([frame["command"] for frame in side],
                             ["load", "add_variables", "set_cursor", "add_markers", "set_viewport_to"])
            self.assertEqual(side[0]["source"], str(path))
            self.assertEqual(side[1]["variables"], ["tb.a"])
            self.assertEqual(side[2]["timestamp"], ticks)
            self.assertEqual(side[3]["markers"][0],
                             {"name": "First observed difference", "move_focus": True, "time": ticks})
            self.assertEqual(side[4]["timestamp"], ticks)

    def test_wave_diff_opens_views_when_position_is_unavailable(self):
        earlier, later = self.root / "earlier.vcd", self.root / "later.vcd"
        earlier.write_text(TRACE.replace("1ps", "1ns").replace("#5000", "#6") + "#10\n", encoding="utf-8")
        later.write_text(TRACE.replace("#5000", "#5500") + "#10000\n", encoding="utf-8")
        (code, out, err), (left, right) = self.compare_in_viewers(earlier, later, (2, 5))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["first_difference"]["time_fs"], 5_500_000)
        self.assertIn("Earlier waveform at 5500000 fs", err)
        self.assertEqual([frame["command"] for frame in left], ["load", "add_variables"])
        self.assertEqual(right[2]["timestamp"], 5500)

        (code, out, err), requests = self.compare_in_viewers(earlier, earlier, (2, 2), "--signal", "tb.b")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["status"], "equal")
        self.assertTrue(all(side[1]["variables"] == ["tb.b"] for side in requests))

    def test_wave_diff_retains_the_report_and_tries_both_viewers_after_an_error(self):
        path = self.root / "sample.vcd"
        path.write_text(TRACE, encoding="utf-8")
        with socket.create_server(("127.0.0.1", 0)) as available, ThreadPoolExecutor(max_workers=1) as pool:
            available.settimeout(5)
            first, second = 1, available.getsockname()[1]
            code, _, err = self.invoke("wave-diff", path, path, "--view", first, first)
            self.assertEqual(code, 2)
            self.assertIn("two distinct local ports", err)
            call = pool.submit(fake_viewer, available, 1, ["load"])
            connect = socket.create_connection

            def connect_one(endpoint, **options):
                if endpoint == ("127.0.0.1", first):
                    raise ConnectionRefusedError("test viewer unavailable")
                return connect(endpoint, **options)

            with patch("kirimasim_regress.viewer.socket.create_connection", side_effect=connect_one):
                code, out, err = self.invoke("wave-diff", path, path, "--view", first, second, "--json")
            self.assertEqual(code, 1, err)
            self.assertEqual(json.loads(out)["status"], "equal")
            self.assertIn("error: Earlier waveform", err)
            self.assertIn("Later waveform opened", err)
            self.assertEqual(call.result(timeout=6)[1][0]["source"], str(path))

    def test_kirimasim_position_uses_steps_and_precision(self):
        path = self.root / "recorded.fst"
        result = {"schema": "kirimasim.result/1", "first_error": {"scope": "tb.u_fifo",
                  "time": {"steps": "5000", "precision": "1ps", "text": "display text"}},
                  "files": {"waveforms": ["previous/recorded.fst"]}}
        (self.root / "result.json").write_text(json.dumps(result), encoding="utf-8")
        moment = first_error_moment(self.root, path, None, "")
        self.assertEqual((moment.time_fs, moment.scale, moment.scope), (5_000_000, 1000, "tb.u_fifo"))
        moment = first_error_moment(self.root, self.root / "different.ghw", None, "")
        self.assertEqual((moment.time_fs, moment.scale, moment.scope), (5_000_000, None, "tb.u_fifo"))

    def test_the_time_of_a_uvm_message(self):
        # The error is at 12.5 ns, and at 13 ns where the precision is 1 ns, as kirimasim 0.7.1 printed it.
        for precision, text, expected in (
            (1_000_000, "13", 13_000_000), (1_000_000, "13.000 ns", 13_000_000), (1_000_000, "0.013000us", 13_000_000),
            (1_000, "12500", 12_500_000), (1_000, "12.500 ns", 12_500_000), (1_000, "0.012500us", 12_500_000),
            (10_000, "1250", 12_500_000), (10_000, "12.500 ns", 12_500_000), (10_000, "0.012500us", 12_500_000),
            (None, "12.500 ns", 12_500_000), (None, "12500", None), (1_000, "12.5", None),
        ):
            with self.subTest(precision=precision, text=text):
                message = f"t seed 1: 1 message(s), the first: UVM_ERROR tb.sv(11) @ {text}: uvm_test_top [CHECK] wrong"
                self.assertEqual(uvm_time(message, precision), expected)
        self.assertEqual(uvm_time("UVM_FATAL @ 20 ns: reporter [NOCOMP] none", None), 20_000_000)
        self.assertIsNone(uvm_time("UVM_ERROR :    1", 1000))
        self.assertEqual([time_text(value) for value in (595_000_000, 12_500_000, 8_000_000_000, 7, 0)],
                         ["595 ns", "12500 ps", "8 us", "7 fs", "0 fs"])

    def test_view_opens_the_error_of_a_uvm_runner_at_its_time(self):
        asserted = {"message": "Assertion failed", "scope": "tb.dut.u_wr",
                    "time": {"steps": "8435000", "precision": "1ps", "text": "8435 ns"}}
        uvm = "1 message(s), the first: UVM_ERROR tb.sv(9) @ 595000: env.board [WORD] wrong"
        cases = {  # the JUnit message, the simulator's exit code and first error, the directory below out/
            "asserts": ("the exit code is 1", 1, asserted, "."),
            "reports": (uvm, 0, None, "."),
            "several": (uvm, 0, None, "t_one"),
        }
        (self.root / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
        (self.root / "runner.py").write_text("""
import json, pathlib, sys
message, code, first, below = json.loads(pathlib.Path("cases.json").read_text())[sys.argv[1]]
out = pathlib.Path(sys.argv[sys.argv.index("--out") + 1])
(out / below).mkdir(parents=True)
(out / "junit.xml").write_text(f'<testsuite><testcase name="c"><failure message="{message}"/></testcase></testsuite>')
waves = [str(out / below / "waves.fst")] if "--waves" in sys.argv else []
for name in waves:
    pathlib.Path(name).write_bytes(b"not read by the test")
(out / below / "result.json").write_text(json.dumps({"schema": "kirimasim.result/1", "exit_code": code,
    "first_error": first, "files": {"waveforms": waves},
    "end": {"reason": "finish", "time": {"steps": "900000000", "precision": "1ps"}}}))
sys.exit(1)
""", encoding="utf-8")
        tests = "".join(f'[[item.test]]\nname = "{name}"\nscript = "runner.py"\nargs = ["{name}"]\n' for name in cases)
        (self.root / "plan.toml").write_text('[plan]\nname = "uvm"\n[defaults]\nout_arg = "--out"\njunit = "junit.xml"\n'
                                             'wave_arg = ["--waves"]\ntimeout = "20s"\n[[item]]\nid = "i"\n' + tests,
                                             encoding="utf-8")
        saved = self.root / "saved"
        code, _, error = self.invoke("run", self.root / "plan.toml", "--out", saved, "--wave-rerun")
        self.assertEqual(code, 1, error)
        commands = ["load", "add_scope", "set_cursor", "add_markers", "set_viewport_to"]
        for name, ticks, scope, line in (
            ("asserts", 8_435_000, "tb.dut.u_wr", "First error at 8435 ns, from the simulator"),
            ("reports", 595_000, None, "First error at 595 ns, from the UVM message"),
            ("several", 595_000, None, "First error at 595 ns, from the UVM message"),
        ):
            with self.subTest(test=name), socket.create_server(("127.0.0.1", 0)) as listener, \
                    ThreadPoolExecutor(max_workers=1) as pool:
                listener.settimeout(5)
                future = pool.submit(fake_viewer, listener, 5 if scope else 4, commands)
                code, out, error = self.invoke("view", saved, f"{name}/unseeded", "--port", listener.getsockname()[1])
                self.assertEqual(code, 0, error)
                requests = future.result(timeout=6)[1]
                self.assertIn(line + "\n", out)
                self.assertEqual([r["scope"] for r in requests if r["command"] == "add_scope"], [scope] if scope else [])
                self.assertEqual(requests[-1], {"type": "command", "command": "set_viewport_to", "timestamp": ticks})
        with socket.create_server(("127.0.0.1", 0)) as listener, ThreadPoolExecutor(max_workers=1) as pool:
            listener.settimeout(5)
            future = pool.submit(fake_viewer, listener, 4, commands)
            code, out, error = self.invoke("view", saved, "reports/unseeded", "--time-fs", 7_000_000, "--port",
                                           listener.getsockname()[1])
            self.assertEqual((code, future.result(timeout=6)[1][-1]["timestamp"]), (0, 7000), error)
            self.assertNotIn("First error", out)


if __name__ == "__main__":
    unittest.main()
