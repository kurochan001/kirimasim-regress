# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The coverage files of kirimasim: reading, adding, goals, and the saved evidence through the CLI.

The files are written here by hand after kirimasim's ASSERTION_COVERAGE_SPEC. No simulator runs.
"""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook

TESTS = Path(__file__).resolve().parent
sys.path[:0] = [str(TESTS.parent / "src"), str(TESTS)]
from kirimasim_files import bins, cover, document, instance, save  # noqa: E402
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.run import kirimasim_coverage as kc  # noqa: E402
from kirimasim_regress.run.functional_coverage import FILE  # noqa: E402

PLAN = """
[plan]
name = "kirimasim coverage fixture"
[defaults]
seeds = [1, 2]
seed_arg = "--seed={seed}"
out_arg = "--out"
timeout = "20s"
[[item]]
id = "item"
refs = ["requirement"]
coverage = { goals = [
    {group = "top.watch::seen", percent = 100},
    {group = "top.watch::seen", percent = 100, over = "run"},
    {cover = "top.ready", hits = 2},
    {cover = "top.never"},
] }
[[item.test]]
name = "sample"
script = "runner.py"
args = ["--problem", "PROBLEM"]
functional_coverage = { manifest = "cases.json" }
"""

RUNNER = f'''
import sys
sys.path.insert(0, {str(TESTS)!r})
''' + '''
import argparse
import json
from pathlib import Path

from kirimasim_files import bins, cover, document, instance, save

parser = argparse.ArgumentParser()
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--seed", type=int, required=True)
parser.add_argument("--problem", default="none")
args = parser.parse_args()
args.out.mkdir()
second = args.seed == 2
cases = []
for configuration, case, kind in (("small", "run", "functional"), ("small", "fault", "diagnostic")):
    hits = [1, 1] if kind == "diagnostic" else [int(not second), int(second)]
    instances, points = [instance(0)], bins(0, hits, default=3)
    if args.problem.startswith("names"):
        if args.problem == "names-twice":
            instances = [instance(0, name="read"), instance(1, name="write")]
            points += bins(1, hits)
        for row in points:
            if args.problem == "names-bad" and row["bin"] == 0:
                row["name"] = 42
            elif args.problem == "names-blank" and row["bin"] == 1:
                row["name"] = " "
            elif args.problem == "names-markup":
                row["name"] = "<read,write>"
            elif kind == "diagnostic":
                row["name"] = "ignore"
            elif args.problem == "names-mixed" and second:
                continue
            elif args.problem == "names-disagree" and second and row["bin"] == 1:
                row["name"] = "busy"
            elif args.problem == "names-same":
                row["name"] = "shared"
            elif args.problem == "names-text":
                row["name"] = "=top|signal"
            else:
                row["name"] = ("empty", "full", "other")[row["bin"]]
    if args.problem == "instances":
        instances.append(instance(1))
        points += bins(1, hits)
        if second:
            instances.append(instance(2))
            points += bins(2, hits)
    data = document(instances, points, [cover("top.never", 0), cover("top.ready", 1)],
                    design="b" if args.problem == "design" and second else "a")
    result = save(args.out, data, f"{case}.json", version="0.7.2" if args.problem == "version" and second else "0.7.1")
    if args.problem == "changed" and second:
        (args.out / f"{case}.json").write_text(json.dumps(data) + " ")
    cases.append(dict(configuration=configuration, case=case, kind=kind, result="pass", run=result))
if not (args.problem == "manifest" and second):
    (args.out / "cases.json").write_text(json.dumps(dict(schema="kirimasim-regress.kirimasim-cases/1", cases=cases)))
raise SystemExit(int(args.problem == "failure" and second))
'''


class ReaderTests(unittest.TestCase):
    def points(self, *args, **extra):
        return kc.functional_points(kc.document(json.dumps(document(*args, **extra))))

    def test_a_goal_counts_the_bins_of_the_language(self):
        rows = [*bins(0, [1, 2, 5], at_least=2, default=9), *bins(0, [0, 0], label="helper", point=1, weight=0)]
        points, counts = self.points([instance(0, items=2)], rows,
                                     [cover("top.ready", 3), cover("top.pair", 4, "cover-sequence")])
        goal = ("group", "top.watch::seen", 100)
        self.assertEqual(kc.evaluate(points, counts, *goal), ("not reached", 2, 3))
        self.assertEqual(kc.evaluate(points, [2 * count for count in counts], *goal), ("reached", 3, 3))
        self.assertEqual(kc.evaluate(points, counts, "cover", "top.ready", 3), ("reached", 3, None))
        self.assertEqual(kc.evaluate(points, counts, "cover", "top.pair", 5), ("not reached", 4, None))
        for selector, name in (("group", "top.watch"), ("cover", "ready")):
            self.assertEqual(kc.evaluate(points, counts, selector, name, 1), ("not measured", None, None))
        self.assertEqual([point["hierarchy"] for point in points][:4], [f"top.watch::seen.value[{n}]" for n in range(4)])
        self.assertEqual({point["source"] for point in points}, {"source 1", "top.sv"})

    def test_several_instances_need_names_to_be_told_apart(self):
        rows = [*bins(0, [1, 0]), *bins(1, [0, 1])]
        plain, _ = self.points([instance(0), instance(1)], rows)
        named, counts = self.points([instance(0, name="read"), instance(1, name="write")], rows)
        twice, _ = self.points([instance(0, name="read"), instance(1, name="read")], rows)
        self.assertEqual(len(kc.notes(plain, {"top.watch::seen"})), 1)
        self.assertEqual(len(kc.notes(twice, {"top.watch::seen"})), 1)
        self.assertEqual(kc.notes(named, {"top.watch::seen"}) + kc.notes(plain, {"other"}), [])
        self.assertEqual([point["hierarchy"] for point in plain][::2], ["top.watch::seen#1.value[0]", "top.watch::seen#2.value[0]"])
        self.assertEqual([point["hierarchy"] for point in named][::2], ["top.watch::seen#read.value[0]", "top.watch::seen#write.value[0]"])
        self.assertEqual(kc.evaluate(named, counts, "group", "top.watch::seen", 100), ("not reached", 2, 4))

    def test_incomplete_or_unknown_files_are_refused(self):
        good = bins(0, [1, 0])
        largest = [dict(good[0], hits=2**64), good[1]]
        for message, data in {
            "expected a kirimasim.coverage/1 file": document([instance(0)], good, schema="kirimasim.coverage/2"),
            "unknown coverage definitions 'functional-2'": document([instance(0)], good, definitions="functional-2"),
            "invalid design identity": document([instance(0)], good, design="x"),
            "lacks some of its bins": document([instance(0)], good[:1]),
            "lacks some of its items": document([instance(0, items=2)], good),
            "a bin is listed twice": document([instance(0)], good + good[:1]),
            "instance is listed twice": document([instance(0), instance(0)], good),
            "invalid bin": document([instance(0)], largest),
            "statement is invalid or listed twice": document([], [], [cover("top.a", 1)] * 2),
            "no functional coverage points": document([], []),
        }.items():
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                kc.functional_points(kc.document(json.dumps(data)))
        empty = dict(good[0], point=1, bins=0, reason="no-bins")
        points, _ = self.points([instance(0, items=2)], good, unmeasured=[empty])
        self.assertEqual(len(points), 2)

    def test_the_coverage_file_is_the_one_that_kirimasim_wrote(self):
        with TemporaryDirectory() as directory:
            out = Path(directory).resolve() / "out"
            (out / "inner").mkdir(parents=True)
            data = document([instance(0)], bins(0, [1]))
            result = out / "inner" / save(out / "inner", data)
            version, name, checksum = kc.read_result(result)
            self.assertEqual((version, name), ("kirimasim 0.7.1 (commit e7a1e0c8ec14)", "elsewhere/coverage.json"))
            path, found = kc.find_coverage(out, result, name, checksum)
            self.assertEqual((path, sha256(found).hexdigest()), (out / "inner/coverage.json", checksum))
            path.write_bytes(found + b" ")
            with self.assertRaisesRegex(ValueError, "has changed"):
                kc.find_coverage(out, result, name, checksum)
            path.rename(out.parent / "coverage.json")
            for name in ("coverage.json", str(out.parent / "coverage.json"), "../../coverage.json"):
                with self.assertRaisesRegex(ValueError, "missing file or path outside"):
                    kc.find_coverage(out, result, name, checksum)
            saved = json.loads(result.read_text())
            for message, files in (("found 2", dict(coverage=["a", "b"])), ("found 0", dict(coverage=[])),
                                   ("no SHA-256", dict(coverage=["a"]))):
                result.write_text(json.dumps(dict(saved, files=files)))
                with self.assertRaisesRegex(ValueError, message):
                    kc.read_result(result)


class RegressionTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.config = self.root / "config.toml"
        self.config.touch()
        (self.root / "runner.py").write_text(RUNNER, encoding="utf-8")

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = cli.main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()

    def regress(self, name, problem="none", jobs=2, plan=PLAN):
        source, directory = self.root / f"{name}.toml", self.root / name
        source.write_text(plan.replace("PROBLEM", problem), encoding="utf-8")
        code, _, error = self.invoke("run", source, "--root", self.root, "--config", self.config, "--out", directory,
                                     "-j", jobs, "--coverage")
        self.assertEqual(error, "")
        return directory, code, json.loads((directory / FILE).read_bytes())

    def goals(self, evidence):
        return {(row["selector"], row["goal"], row["seed"]): (row["status"], row["counted"], row["total"]) for row in evidence["goals"]}

    def test_the_passing_runs_are_added_and_every_report_uses_the_saved_file(self):
        directory, code, evidence = self.regress("night")
        self.assertEqual(code, 1)
        self.assertEqual((evidence["schema"], len(evidence["point_sets"])), ("kirimasim-regress.functional-coverage/2", 1))
        self.assertEqual(self.goals(evidence), {
            ("group", "top.watch::seen", None): ("reached", 2, 2), ("group", "top.watch::seen", 1): ("not reached", 1, 2),
            ("group", "top.watch::seen", 2): ("not reached", 1, 2), ("cover", "top.ready", None): ("reached", 2, None),
            ("cover", "top.never", None): ("not reached", 0, None)})
        self.assertEqual({row["version"] for row in evidence["goals"]}, {"kirimasim 0.7.1 (commit e7a1e0c8ec14)"})
        self.assertEqual({case["kind"]: case["eligible"] for row in evidence["observations"] for case in row["cases"]},
                         {"functional": True, "diagnostic": False})
        summary = (directory / "summary.md").read_text(encoding="utf-8")
        self.assertIn("- item / small / top.never — 0 hits", summary)
        self.assertNotIn("value[2]", summary)
        self.assertEqual((self.regress("one-job", jobs=1)[0] / FILE).read_bytes(), (directory / FILE).read_bytes())

        for path in directory.rglob("out/*.json"):
            path.unlink()
        code, _, error = self.invoke("report", directory)
        self.assertEqual(code, 0, error)
        book = load_workbook(directory / "report.xlsx", read_only=True)
        self.addCleanup(book.close)
        rows = list(book["Functional coverage"].values)
        self.assertEqual(rows[1][:4], (5, 2, 3, 0))
        misses = rows[next(index for index, row in enumerate(rows) if "Unreached point" in row) + 1:]
        self.assertEqual([row[3] for row in misses], ["top.never", "top.watch::seen.value[1]", "top.watch::seen.value[0]"])

    def test_seeds_and_diff_read_the_counts(self):
        plan = PLAN.replace('    {group = "top.watch::seen", percent = 100, over = "run"},\n', "").replace('    {cover = "top.never"},\n', "")
        first, code, evidence = self.regress("first", plan=plan.replace("[1, 2]", "[1, 2, 3]"))
        self.assertEqual((code, {row["status"] for row in evidence["goals"]}), (0, {"reached"}))
        code, output, error = self.invoke("seeds", first, "--json")
        self.assertEqual(code, 0, error)
        advice = json.loads(output)
        self.assertEqual(advice["notes"], [])
        self.assertEqual({row["seed"]: row["unique_units"] for row in advice["ranked"]}, {1: 0, 2: 1, 3: 0})
        self.assertEqual(len(advice["candidate"]), 3)  # the seeds are fixed in the plan
        labels = {entry["label"] for row in advice["ranked"] for entry in row["unique"]}
        self.assertEqual(labels, {"top.watch::seen.value[1] (source 1:4:5)"})
        second, _, _ = self.regress("second", plan=plan.replace("[1, 2]", "[1, 3]"))
        for later, comparison, status in ((first, "same", "reached"), (second, "same", "not reached"),
                                          (self.regress("design", "design", plan=plan)[0], "unverified", "not measured")):
            code, output, error = self.invoke("diff", first, later, "--json")
            self.assertEqual(code, 0, error)
            group = next(row for row in json.loads(output)["coverage"] if row["selector"] == "group")
            self.assertEqual((group["comparison"], group["later"]["status"]), (comparison, status), group)

    def test_evidence_that_does_not_fit_together_is_not_added(self):
        for problem, message in {
            "changed": "run: run.json: the file has changed since kirimasim wrote it",
            "design": "different designs or measuring options in the scope",
            "instances": "the runs list different covergroup instances",
        }.items():
            with self.subTest(problem=problem):
                directory, code, evidence = self.regress(problem, problem)
                self.assertEqual(code, 1)
                self.assertEqual(self.goals(evidence)["group", "top.watch::seen", None], ("not measured", None, None))
                self.assertIn(message, (directory / "summary.md").read_text(encoding="utf-8"))
        _, _, evidence = self.regress("version", "version")
        self.assertEqual({(row["version"], row["status"]) for row in evidence["goals"] if row["over"] == "item" and row["selector"] == "group"},
                         {(f"kirimasim {number} (commit e7a1e0c8ec14)", "not reached") for number in ("0.7.1", "0.7.2")})
        _, _, evidence = self.regress("failure", "failure")
        self.assertEqual(self.goals(evidence)["group", "top.watch::seen", None], ("not reached", 1, 2))
        _, _, evidence = self.regress("manifest", "manifest")
        self.assertIn(("unknown", "not measured"), {(row["simulator"], row["status"]) for row in evidence["goals"]})

    def test_a_goal_of_unnamed_instances_carries_a_note(self):
        plan = PLAN.replace("seeds = [1, 2]", "seeds = [1]")
        directory, _, evidence = self.regress("unnamed", "instances", plan=plan)
        note = "top.watch::seen: only the order of construction tells its 2 instances apart. Give each an option.name"
        self.assertEqual({tuple(row["notes"]) for row in evidence["measurements"]}, {(note,)})
        self.assertIn(note, (directory / "summary.md").read_text(encoding="utf-8"))

    def test_names_identify_the_missed_bin_without_changing_the_counts(self):
        plain, status, old = self.regress("plain")
        self.assertNotIn("bin_name_sets", old)
        run, code, data = self.regress("new", "names")
        self.assertEqual((status, old["goals"], old["point_sets"]), (code, data["goals"], data["point_sets"]))
        self.assertEqual(data["bin_name_sets"], [["empty", "full", "other", None, None]])
        self.assertEqual([m["bin_names"] for m in data["measurements"]], [0, 0, 0])
        first = data["measurements"][0]
        self.assertEqual(first["counts"][:3], [1, 1, 6])
        self.assertFalse(data["point_sets"][first["point_set"]][2]["counted"])
        self.assertEqual((data["goals"][0]["counted"], data["goals"][0]["total"]), (2, 2))
        contents = (run / "summary.md").read_text()
        for index, label in enumerate(("empty", "full")):
            self.assertIn(f"top.watch::seen.value[{index}] ({label})", contents)
        self.assertNotIn("(other)", contents)
        for file in run.rglob("out/*.json"):
            file.unlink()
        result, _, error = self.invoke("report", run)
        self.assertEqual(result, 0, error)
        book = load_workbook(run / "report.xlsx", read_only=True)
        self.addCleanup(book.close)
        rows = list(book["Functional coverage"].values)
        start = next(i for i, line in enumerate(rows) if "Unreached point" in line)
        self.assertEqual(rows[start][8], "Bin name")
        self.assertEqual([(row[3], row[8] if len(row) > 8 else None) for row in rows[start + 1:] if row and row[0]],
                         [("top.never", None), ("top.watch::seen.value[1]", "full"), ("top.watch::seen.value[0]", "empty")])
        self.assertEqual(self.invoke("report", plain)[0], 0)

    def test_names_are_local_to_a_scope_and_never_select_a_point(self):
        mixed, _, data = self.regress("mixed", "names-mixed")
        aggregate, one, two = data["measurements"]
        names = data["bin_name_sets"]
        self.assertEqual(names[aggregate["bin_names"]], names[one["bin_names"]])
        self.assertNotIn("bin_names", two)
        self.assertNotIn("ignore", (mixed / FILE).read_text())
        changed, _, data = self.regress("conflict", "names-disagree")
        aggregate, one, two = data["measurements"]
        names = data["bin_name_sets"]
        self.assertEqual(names[aggregate["bin_names"]][:2], ["empty", None])
        self.assertEqual([names[m["bin_names"]][1] for m in (one, two)], ["full", "busy"])
        self.assertEqual(len(data["point_sets"]), 1)
        self.assertEqual(self.goals(data)[("group", "top.watch::seen", None)], ("reached", 2, 2))
        for entry in ("value[0] (empty)", "value[1] (full)", "top.never"):
            self.assertIn(entry, (changed / "summary.md").read_text())

    def test_the_ordinal_and_the_instance_survive_repeated_names(self):
        run, _, data = self.regress("twice", "names-twice")
        md = (run / "summary.md").read_text()
        for label in ("read", "write"):
            self.assertIn(f"top.watch::seen#{label}.value[1] (full)", md)
        self.assertEqual(self.goals(data)[("group", "top.watch::seen", None)], ("reached", 4, 4))
        run, _, _ = self.regress("same", "names-same")
        for ordinal in (0, 1):
            self.assertIn(f"top.watch::seen.value[{ordinal}] (shared)", (run / "summary.md").read_text())

    def test_a_bin_name_cannot_change_a_comparison_or_seed_advice(self):
        plan = "\n".join(line for line in PLAN.splitlines() if 'over = "run"' not in line and "top.never" not in line)
        first, _, _ = self.regress("plain", plan=plan)
        later, _, _ = self.regress("pretty", "names", plan=plan)

        def read(*args):
            code, out, error = self.invoke(*args, "--json")
            self.assertEqual(code, 0, error)
            return json.loads(out)

        self.assertEqual(read("diff", first, first)["coverage"], read("diff", first, later)["coverage"])
        advice, renamed = read("seeds", first), read("seeds", later)
        for key in ("ranked", "candidate"):
            self.assertEqual(advice[key], renamed[key])

    def test_non_text_or_blank_names_change_only_their_own_position(self):
        for problem, names in (("names-bad", [None, "full"]), ("names-blank", ["empty", None])):
            with self.subTest(problem=problem):
                _, _, data = self.regress(problem, problem)
                self.assertEqual(data["bin_name_sets"][0][:2], names)
                self.assertEqual(self.goals(data)["group", "top.watch::seen", None], ("reached", 2, 2))

    def test_missed_cross_names_are_literal_text_in_markdown(self):
        run, _, _ = self.regress("html", "names-markup")
        md = (run / "summary.md").read_text()
        self.assertIn("value[1] (&lt;read,write&gt;)", md)
        self.assertNotIn("<read,write>", md)

    def test_a_bin_name_is_text_in_the_saved_workbook(self):
        run, _, _ = self.regress("literal", "names-text")
        code, _, error = self.invoke("report", run)
        self.assertEqual(code, 0, error)
        book = load_workbook(run / "report.xlsx", read_only=True)
        self.addCleanup(book.close)
        found = [row[8] for row in book["Functional coverage"].rows if len(row) > 8 and row[8].value == "=top|signal"]
        self.assertEqual([cell.data_type for cell in found], ["s", "s"])

    def test_invalid_saved_bin_name_references_are_refused(self):
        directory, _, original = self.regress("broken", "names")
        for invalid in (True, -1, 3, None, "0"):
            with self.subTest(invalid=invalid):
                data = json.loads(json.dumps(original))
                data["measurements"][0]["bin_names"] = invalid
                (directory / FILE).write_text(json.dumps(data))
                self.assertIn(FILE, self.invoke("report", directory)[2])
        for invalid in ([], [None], [["too short"]], [[1] * 5], ["label"], [["bad\nname"] * 5]):
            with self.subTest(table=invalid):
                (directory / FILE).write_text(json.dumps(dict(original, bin_name_sets=invalid)))
                self.assertIn(FILE, self.invoke("report", directory)[2])

    def test_damaged_counts_are_refused(self):
        directory, _, evidence = self.regress("damaged")
        for change in (lambda data: data["measurements"][0]["counts"].pop(), lambda data: data["point_sets"].clear(),
                       lambda data: data.update(schema="kirimasim-regress.functional-coverage/1")):
            damaged = json.loads(json.dumps(evidence))
            change(damaged)
            (directory / FILE).write_text(json.dumps(damaged), encoding="utf-8")
            code, _, error = self.invoke("report", directory)
            self.assertNotEqual(code, 0)
            self.assertIn(FILE, error)


if __name__ == "__main__":
    unittest.main()
