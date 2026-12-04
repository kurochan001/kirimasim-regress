# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Compare the physical time and settled digital values in saved VCD traces."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402


HEADER = """
$date fixture $end
$timescale {scale} $end
$scope module tb $end
{variables}
$upscope $end
$enddefinitions $end
"""
LEFT = (
    '$var reg 4 ! data [3:0] $end\n$var wire 4 ! alias_data [3:0] $end\n'
    '$var wire 1 # ready $end'
)
RIGHT = (
    '$var wire 1 ? ready $end\n$var reg 4 % alias_data [3:0] $end\n'
    '$var reg 4 % data [3:0] $end'
)


class WaveformTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def trace(self, name, body, scale="1ns", variables=LEFT):
        path = self.root / name
        path.write_text(HEADER.format(scale=scale, variables=variables) + body, encoding="utf-8")
        return path

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = cli.main(["wave-diff", *map(str, args), "--json"])
        return code, out.getvalue(), err.getvalue()

    def comparison(self, *args):
        status, out, error = self.invoke(*args)
        self.assertEqual(status, 0, error)
        return json.loads(out)

    def test_scale_aliases_and_changes_at_the_same_tick(self):
        earlier = self.trace("earlier.vcd", "#0\n$dumpvars bx ! 0# $end\n#3 b11 !\n#5 b10 ! 1#\n#5 b100 !\n#10\n")
        equal = self.trace("equal.vcd", "#0 $dumpvars bXXXX % 0? $end\n#3000 b0011 %\n#5000 b0100 % 1?\n#10000\n",
                           "1 ps", RIGHT)
        saved = self.comparison(earlier, equal)
        self.assertEqual(saved["status"], "equal")
        self.assertEqual(saved["compared_through_fs"], 10_000_000)
        changed = self.trace("changed.vcd", "#0 bx % 0?\n#3000 b11 %\n#5000 b101 % 1?\n#10000\n",
                             "1ps", RIGHT)
        saved = self.comparison(earlier, changed)
        self.assertEqual(saved["status"], "different")
        self.assertEqual(saved["first_difference"]["time_fs"], 5_000_000)
        self.assertEqual([(row["signal"], row["earlier"], row["later"])
                          for row in saved["first_difference"]["signals"]],
                         [("tb.alias_data", "0100", "0101"), ("tb.data", "0100", "0101")])
        self.assertEqual(self.comparison(earlier, changed, "--signal", "tb.ready")["status"], "equal")

    def test_gaps_unequal_extent_and_unsupported_types_are_incomplete(self):
        original = self.trace("original.vcd", "#0 b0 ! 0#\n#5 b110 !\n#7 b100 !\n#10\n")
        gap = self.trace("gap.vcd", "#0 b0 ! 0#\n#4 $dumpoff bx ! x# $end\n#7 $dumpon b100 ! 0# $end\n#10\n")
        saved = self.comparison(original, gap)
        self.assertEqual(saved["status"], "incomplete")
        self.assertIsNone(saved["first_difference"])
        self.assertEqual(saved["signals_without_joint_values"], ["tb.alias_data", "tb.data", "tb.ready"])
        short = self.trace("short.vcd", "#0 b0 ! 0#\n#3\n")
        saved = self.comparison(original, short)
        self.assertEqual(saved["status"], "incomplete")
        self.assertEqual(saved["compared_through_fs"], 3_000_000)
        self.assertFalse(saved["same_extent"])
        with_real = self.trace("with-real.vcd", "#0 b0 ! 0# r1.25 @\n#5 b110 !\n#7 b100 !\n#10\n",
                               variables=LEFT + "\n$var real 1 @ analog $end")
        saved = self.comparison(original, with_real)
        self.assertEqual(saved["status"], "incomplete")
        self.assertEqual(saved["unsupported_signals"], ["tb.analog"])

    def test_missing_or_mismatched_signals_and_malformed_timestamps(self):
        earlier = self.trace("earlier.vcd", "#0 b0 ! 0#\n#10\n")
        narrow = self.trace("narrow.vcd", "#0 1?\n#10\n", variables="$var wire 1 ? data $end")
        status, _, error = self.invoke(earlier, narrow)
        self.assertEqual(status, 2)
        self.assertIn("declarations differ", error)
        status, _, error = self.invoke(earlier, narrow, "--signal", "tb.data")
        self.assertEqual(status, 2)
        self.assertIn("different widths", error)
        status, _, error = self.invoke(earlier, earlier, "--signal", "tb.unknown")
        self.assertEqual(status, 2)
        self.assertIn("missing", error)
        broken = self.trace("broken.vcd", "#0 b0 ! 0#\n#8 b0 !\n#4\n")
        status, _, error = self.invoke(earlier, broken)
        self.assertEqual(status, 2)
        self.assertIn("timestamps go backwards", error)

    def decoder(self):
        command = self.root / "test decoder"
        command.write_text(f"#!{sys.executable}\n" + """
import sys
from pathlib import Path
assert sys.argv[1] == "-f" and len(sys.argv) == 3
data = Path(sys.argv[2]).read_bytes()
assert data.startswith(b"fst-fixture\\x00")
sys.stdout.buffer.write(data.removeprefix(b"fst-fixture\\x00"))
if Path(sys.argv[2]).name == "broken.fst":
    print("decoder could not complete the file", file=sys.stderr)
    sys.exit(9)
""", encoding="utf-8")
        command.chmod(0o755)
        return command

    def test_fst_uses_native_precision_and_preserves_the_input_paths(self):
        earlier = self.trace("earlier.vcd", "#0 b0 ! 0#\n#5 b100 !\n#10\n")
        later = self.trace("later.FST", "#0 b0 ! 0#\n#5000 b101 !\n#10000\n", "1ps")
        later.write_bytes(b"fst-fixture\0" + later.read_bytes())
        saved = self.comparison(earlier, later, "--fst2vcd", self.decoder())
        self.assertEqual((saved["earlier"], saved["later"]), (str(earlier), str(later)))
        self.assertEqual(saved["timescales_fs"], {"earlier": 1_000_000, "later": 1_000})
        self.assertEqual(saved["first_difference"]["time_fs"], 5_000_000)
        self.assertEqual(self.comparison(later, later, "--fst2vcd", self.decoder())["status"], "equal")

    def test_fst_decoder_failure_does_not_use_its_partial_output(self):
        earlier = self.trace("earlier.vcd", "#0 b0 ! 0#\n#10\n")
        broken = self.root / "broken.fst"
        broken.write_bytes(b"fst-fixture\0" + earlier.read_bytes())
        status, out, error = self.invoke(earlier, broken, "--fst2vcd", self.decoder())
        self.assertEqual((status, out), (2, ""))
        self.assertIn("FST conversion failed (exit 9)", error)
        self.assertIn("decoder could not complete the file", error)
        missing = self.root / "missing decoder"
        status, out, error = self.invoke(earlier, broken, "--fst2vcd", missing)
        self.assertEqual((status, out), (1, ""))
        self.assertIn("FST decoder", error)
        self.assertEqual(self.comparison(earlier, earlier, "--fst2vcd", missing)["status"], "equal")


if __name__ == "__main__":
    unittest.main()
