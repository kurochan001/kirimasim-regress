# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""RTL point identity, scopes, native merge and reviewed exclusions."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress.run.rtl_counters import (code_points, matching_exclusions, merge_code, reviewed_exclusions,
                                                score)  # noqa: E402
from kirimasim_regress.run.verilator_coverage import VerilatorMerge  # noqa: E402
from test_verilator_coverage import database, record  # noqa: E402

VERSION = "Verilator 5.052"


def line(hits, source="/design/unit.sv", scope="TOP.unit", number=4, label="block"):
    return record(hits, t="line", f=source, h=scope, l=number, n=2, o=label, S=str(number))


class RtlCounterTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_relocated_sources_share_id_but_native_fields_preserve_identity(self):
        first = database(self.root / "first.dat", line(1), line(0, number=6))
        second = database(self.root / "second.dat", line(1, "/checkout/unit.sv"), line(0, "/checkout/unit.sv", number=6))
        points = code_points(first, VERSION, "/design")
        self.assertEqual(points, code_points(second, VERSION, "/checkout"))
        self.assertEqual({p.source for p in points}, {"unit.sv"})
        self.assertEqual(len({p.id for p in points}), 2)
        with self.assertRaisesRegex(ValueError, "outside the declared source root"):
            code_points(first, VERSION, "/elsewhere")
        with self.assertRaisesRegex(ValueError, "unsupported RTL coverage version"):
            code_points(first, "Verilator 5.054", "/design")
        duplicate = database(self.root / "duplicate.dat", line(1), line(0))
        with self.assertRaisesRegex(ValueError, "duplicate RTL point"):
            code_points(duplicate, VERSION, "/design")

    def test_scopes_and_reviewed_exclusions_keep_both_denominators(self):
        arc = record(0, t="fsm_arc", f="/design/unit.sv", h="TOP.unit", l=8, n=1, o="state::default->IDLE")
        path = database(self.root / "code.dat", line(1), line(0, number=6), line(1, scope="TOP.unit2"), arc)
        points = code_points(path, VERSION, "/design")
        excluded = next(point for point in points if point.line == 6)
        entry = {"kind": "line", "point": excluded.id, "reason": "defensive", "evidence": "review", "approved_by": "owner"}
        exclusions = matching_exclusions(points, [entry])
        raw = score(points, "TOP.unit", "line", 100, {})
        self.assertEqual((raw["status"], raw["counted"], raw["total"]), ("not reached", 1, 2))
        reviewed = score(points, "TOP.unit", "line", 100, exclusions)
        self.assertEqual((reviewed["status"], reviewed["raw_counted"], reviewed["raw_total"], reviewed["total"]),
                         ("reached", 1, 2, 1))
        self.assertEqual(reviewed["excluded"], [excluded.id])
        self.assertEqual(score(points, "TOP.unit", "toggle", 100, exclusions)["status"], "not measured")
        with self.assertRaisesRegex(ValueError, "unknown branch exclusion"):
            matching_exclusions(points, [dict(entry, kind="branch")])
        with self.assertRaisesRegex(ValueError, "duplicate exclusion"):
            matching_exclusions(points, [entry, entry])

    def test_merge_checks_rtl_counters_through_native_writer(self):
        first = database(self.root / "first.dat", line(1), line(0, number=6))
        second = database(self.root / "second.dat", line(2), line(4, number=6))
        sources = {path: code_points(path, VERSION, "/design") for path in (first, second)}

        def native(args):
            if args == ["--version"]:
                return VERSION
            self.assertEqual(args[0], "--write")
            database(Path(args[1]), line(3), line(4, number=6))

        merger = VerilatorMerge()
        with patch.object(merger, "invoke", side_effect=native):
            merged = merge_code(merger, sources, VERSION, "/design")
        self.assertEqual({point.line: hits for point, hits in merged.items()}, {4: 3, 6: 4})

    def test_reviewed_exclusions_require_pending_evidence(self):
        path = database(self.root / "review.dat", line(0))
        points = code_points(path, VERSION, "/design")
        point = next(iter(points))
        entry = {"build": "width8", "kind": "line", "point": point.id,
                 "reason": "unreachable", "evidence": "review-candidates.json", "approved_by": "owner"}
        with self.assertRaisesRegex(ValueError, "evidence is missing"):
            reviewed_exclusions(points, [entry], self.root)
        (self.root / "review-candidates.json").write_text(
            '{"schema":"kirimasim-unr.review/1","candidates":[{"review":"PENDING",'
            '"exclude_draft":{"build":"width8","kind":"line","point":"' + point.id + '"}}]}')
        self.assertEqual(reviewed_exclusions(points, [entry], self.root)[point.id], entry)
        (self.root / "review-candidates.json").write_text(
            '{"schema":"kirimasim-unr.review/1","candidates":[]}')
        with self.assertRaisesRegex(ValueError, "no matching PENDING"):
            reviewed_exclusions(points, [entry], self.root)

    def test_reviewed_exclusion_is_suspended_when_point_is_hit(self):
        path = database(self.root / "hit.dat", line(1))
        points = code_points(path, VERSION, "/design")
        point = next(iter(points))
        entry = {"build": "width8", "kind": "line", "point": point.id,
                 "reason": "unreachable", "evidence": "review.md", "approved_by": "owner"}
        (self.root / "review.md").write_text("approved review")
        with self.assertRaisesRegex(ValueError, "has a hit and is suspended"):
            reviewed_exclusions(points, [entry], self.root)


if __name__ == "__main__":
    unittest.main()
