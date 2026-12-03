# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Original functional counter fixtures for the two tested Verilator releases."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress.run.verilator_coverage import Point, VerilatorMerge, functional_points  # noqa: E402

OLD = "Verilator 5.052 2026-09-05 rev local"
NEW = "Verilator 5.054 2026-11-01 rev local"


def record(hits, **fields):
    metadata = "".join(f"\x01{key}\x02{value}" for key, value in fields.items())
    return f"C '{metadata}' {hits}"


def database(path, *rows):
    path.write_text("\n".join(("# SystemC::Coverage-3", *rows, "")), encoding="utf-8")
    return path


def covergroup(bin_key, hits=0, group="sim.checks", label="high"):
    return record(hits, t="covergroup", page="v_covergroup/checks", f="sample.sv", l=12, n=8,
                  h=f"{group}.state.{label}", **{bin_key: label})


class VerilatorCoverageTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_version_specific_keys_keep_instances_zeroes_and_user_points(self):
        cover = record(2, t="user", h="sim.ready", o="ready", f="sample.sv", l=21, n=3)
        line = record(5, t="line", h="sim.dut", f="sample.sv", l=14)
        results = []
        for version, key in ((OLD, "bin"), (NEW, "B")):
            path = database(self.root / "input.dat", covergroup(key), covergroup(key, 4, "sim.other"), cover, line)
            results.append(functional_points(path, version))
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0], {
            Point("covergroup", "sim.checks.state.high", "high", "sample.sv", 12, 8, "sim.checks"): 0,
            Point("covergroup", "sim.other.state.high", "high", "sample.sv", 12, 8, "sim.other"): 4,
            Point("user", "sim.ready", "ready", "sample.sv", 21, 3): 2,
        })

    def test_bad_records_are_rejected(self):
        row = covergroup("B")
        bad_rows = {
            "duplicate functional point": (row, row),
            "incomplete functional point": (covergroup("bin"),),
            "no functional coverage points": (record(3, t="line", h="sim.dut", f="sample.sv", l=14),),
            "invalid native coverage record": (row[:-1] + "-2",),
            "invalid or duplicate metadata field": (row.replace("\x01n\x028", "\x01l\x028"),),
        }
        for reason, rows in bad_rows.items():
            with self.subTest(reason=reason):
                path = database(self.root / "bad.dat", *rows)
                with self.assertRaisesRegex(ValueError, reason):
                    functional_points(path, NEW)
        with self.assertRaisesRegex(ValueError, "unsupported Verilator version"):
            functional_points(self.root / "bad.dat", "Verilator 5.053 devel")

    def test_native_merge_checks_version_point_set_and_exact_counters(self):
        first = database(self.root / "first.dat", covergroup("B"), covergroup("B", 2, label="low"))
        second = database(self.root / "second.dat", covergroup("B", 3), covergroup("B", label="low"))
        wrong = database(self.root / "different.dat", covergroup("B", 3))
        sources = {path: functional_points(path, NEW) for path in (first, second)}
        merge = VerilatorMerge()
        self.assertEqual(merge.merge({first: sources[first]}, NEW), sources[first])
        with self.assertRaisesRegex(ValueError, "different functional point sets"):
            merge.merge({first: sources[first], wrong: functional_points(wrong, NEW)}, NEW)
        with patch.object(merge, "invoke", return_value=OLD):
            with self.assertRaisesRegex(ValueError, "does not match database release"):
                merge.merge(sources, NEW)

        def run_merge(args):
            if args == ["--version"]:
                return NEW
            self.assertEqual(args[0], "--write")
            self.assertEqual(args[2:], [str(first), str(second)])
            database(Path(args[1]), covergroup("B", 3), covergroup("B", 2, label="low"))

        merge = VerilatorMerge()
        with patch.object(merge, "invoke", side_effect=run_merge):
            result = merge.merge(sources, NEW)
        self.assertEqual({point.label: count for point, count in result.items()}, {"high": 3, "low": 2})

        with patch.object(merge, "invoke", side_effect=lambda args: database(Path(args[1]), covergroup("B", 3))):
            with self.assertRaisesRegex(ValueError, "differs from the sum"):
                merge.merge(sources, NEW)
        self.assertTrue(first.is_file() and second.is_file())


if __name__ == "__main__":
    unittest.main()
