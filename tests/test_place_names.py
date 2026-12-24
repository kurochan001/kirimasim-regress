# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Names in place of absolute paths in the summary, the JUnit file and the Excel report. The records stay exact."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.place_names import PlaceNames, of_regression, places  # noqa: E402

PLAN = """
[plan]
name = "Names"
[defaults]
timeout = "20s"
out_arg = "--out"
seed_arg = "--seed={seed}"
wave_arg = "--wave"
[[item]]
id = "FIFO"
refs = ["spec"]
[[item.test]]
name = "broken"
script = "runner.py"
args = ["-I{lib}/inc"]
seeds = [1]
[[item.test]]
name = "good"
script = "runner.py"
args = ["good"]
"""

RUNNER = """
import pathlib, sys
out = pathlib.Path(sys.argv[sys.argv.index("--out") + 1])
out.mkdir()
if "--wave" in sys.argv:
    (out / "wave.vcd").touch()
if "good" not in sys.argv:
    here = pathlib.Path(__file__).resolve()
    print("ERROR: cannot open", here.parent / "data/x.hex", "or", here.parents[1] / "models/y.hex")
    raise SystemExit(1)
"""


class PlaceNamesTests(unittest.TestCase):
    def names(self, configured=None, **changes):
        return PlaceNames({"root": "/home/user/ip", "out": "/home/user/ip/out/n1", "home": "/home/user", **changes},
                          configured or {"lib": "/home/user/lib", "uvm_home": "/home/user/lib/uvm"})

    def test_a_name_stands_for_the_longest_place_of_a_path(self):
        names = self.names()
        for text, expected in {
            "/home/user/ip/tb.sv": "{root}/tb.sv",
            "/home/user/ip": "{root}",
            "--result=/home/user/ip/out/n1/runs/a": "--result={out}/runs/a",
            "-I/home/user/lib/inc +incdir+/home/user/lib/uvm/src": "-I{lib}/inc +incdir+{uvm_home}/src",
            "'/home/user/ip/a b.sv'": "'{root}/a b.sv'",
            "/home/user/ip2/a": "~/ip2/a",
            "/home/user/ip.sv:3: error": "~/ip.sv:3: error",
            "cannot open /home/user/ip.": "cannot open {root}.",
            "/home/username/a": "/home/username/a",
            "/mnt/home/user/ip/a": "/mnt/home/user/ip/a",
            "file:///home/user/ip/a": "file://{root}/a",
            "see /opt/a\n/home/user/ip/b": "see /opt/a\n{root}/b",
            "/home/user/ip/a:/home/user/ip/b": "{root}/a:{root}/b",
            "/opt/tools/bin/vvp": "/opt/tools/bin/vvp",
        }.items():
            with self.subTest(text=text):
                self.assertEqual(names.put(text), expected)
                self.assertEqual(names.put(expected), expected)
        self.assertEqual([names.put(value) for value in (None, 3, True, "")], [None, 3, True, ""])
        self.assertEqual([name for name, _ in names.explained()], ["{out}", "{root}", "{lib}", "{uvm_home}", "~"])

    def test_places_that_name_nothing_are_left_out(self):
        self.assertEqual(self.names(root="/", home="/").put("/a /home/user/ip/b"), "/a /home/user/ip/b")
        self.assertEqual(self.names({"tool": "vvp"}, home=None).put("/home/user/a vvp"), "/home/user/a vvp")
        self.assertEqual(self.names({"same": "/home/user/ip"}).put("/home/user/ip/a"), "{root}/a")
        with patch.object(Path, "home", side_effect=RuntimeError):
            self.assertIsNone(places("/a", "/b")["home"])

    def test_a_link_has_the_name_of_its_place(self):
        with TemporaryDirectory() as directory:
            real, link = Path(directory).resolve() / "real", Path(directory).resolve() / "link"
            real.mkdir()
            link.symlink_to(real)
            names = self.names({"lib": str(link)}, home=None)
            self.assertEqual(names.put(f"{link}/a {real}/a"), "{lib}/a {lib}/a")

    def test_a_regression_without_places_or_with_damaged_ones(self):
        self.assertIsNone(of_regression({}, "/saved"))
        whole = {"root": "/a", "out": "/b", "home": None}
        for metadata in ({"places": None}, {"places": {"root": "/a"}}, {"places": {**whole, "root": 3}},
                         {"places": whole, "settings": []}, {"places": whole, "settings": {"paths.x": {}}}):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                of_regression(metadata, "/saved")


class RegressionTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve() / "home/someone"
        self.root = self.home / "ip"
        self.root.mkdir(parents=True)
        (self.root / "runner.py").write_text(RUNNER, encoding="utf-8")
        self.plan = self.root / "plan.toml"
        self.plan.write_text(PLAN, encoding="utf-8")
        (self.root / "kirimasim-regress.toml").write_text('[paths]\nlib = "../lib"\n', encoding="utf-8")
        environment = patch.dict(os.environ, {"HOME": str(self.home)})
        environment.start()
        self.addCleanup(environment.stop)
        self.out = self.root / "out/n1"
        self.out.parent.mkdir()

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            status = cli.main([str(arg) for arg in args])
        return status, out.getvalue(), err.getvalue()

    def regress(self, *options):
        status, _, error = self.invoke("run", self.plan, "--out", self.out, "--wave-rerun", *options)
        self.assertEqual((status, error), (1, ""))

    def cells(self, path):
        book = load_workbook(path, read_only=True)
        self.addCleanup(book.close)
        return {sheet.title: [tuple(row) for row in sheet.values] for sheet in book}

    def test_the_files_for_people_have_names_and_the_records_the_paths(self):
        self.regress()
        self.assertEqual(self.invoke("report", self.out)[0], 0)
        summary, junit = ((self.out / name).read_text(encoding="utf-8") for name in ("summary.md", "junit.xml"))
        sheets = self.cells(self.out / "report.xlsx")
        for text in (summary, junit, str(sheets)):
            self.assertNotIn("someone", text)
        message = "ERROR: cannot open {root}/data/x.hex or ~/models/y.hex"
        self.assertIn(f">{message}</failure>", junit)
        lines = summary.splitlines()
        self.assertIn(f"- fail broken/1/attempt-1 (FIFO): {message}", lines)
        self.assertIn(" {root}/runner.py -I{lib}/inc --out {out}/runs/broken/1/attempt-1/out --seed=1`", summary)
        self.assertIn("`kirimasim-regress run --rerun {out} --root {root} --out <new directory>`", summary)
        self.assertEqual(sum(line.startswith("Names of paths: `{out}` is the directory of this regression, `{root}` is")
                             for line in lines), 1)
        test = dict(zip(sheets["Tests"][0], sheets["Tests"][1]))
        self.assertEqual((test["First error"], test["Waveform"]),
                         (message, "kirimasim-regress view {out} broken/1/attempt-2 --waveform out/wave.vcd"))
        first = [row[0] for row in sheets["Regression summary"] if row]
        start = first.index("{out}")
        self.assertEqual([name for name in first[start:start + 5] if name], ["{out}", "{root}", "{lib}", "~", "Priority"])

        records = [json.loads(line) for line in (self.out / "results.jsonl").read_text(encoding="utf-8").splitlines()]
        broken = next(row for row in records if row["test"] == "broken")
        self.assertIn(str(self.root / "runner.py"), broken["command"])
        self.assertIn(str(self.root / "data/x.hex"), broken["first_error"])
        self.assertEqual(json.loads((self.out / "regression.json").read_bytes())["places"],
                         {"root": str(self.root), "out": str(self.out), "home": str(self.home)})
        for command in ("triage", "seeds"):
            self.assertIn(str(self.root), self.invoke(command, self.out, "--json")[1])
        self.assertIn(str(self.root), self.invoke("run", self.plan, "--list")[1])

    def test_a_moved_regression_has_the_same_report(self):
        self.regress()
        moved = self.home / "archive"
        self.invoke("report", self.out)
        before = self.cells(self.out / "report.xlsx")
        (self.out / "report.xlsx").unlink()
        shutil.move(self.out, moved)
        self.assertEqual(self.invoke("report", moved)[0], 0)
        self.assertEqual(self.cells(moved / "report.xlsx"), before)

    def test_a_regression_of_an_older_state_keeps_its_paths(self):
        self.regress()
        file = self.out / "regression.json"
        metadata = json.loads(file.read_bytes())
        del metadata["places"]
        file.write_text(json.dumps(metadata), encoding="utf-8")
        self.assertEqual(self.invoke("report", self.out)[0], 0)
        sheets = self.cells(self.out / "report.xlsx")
        self.assertIn(str(self.root / "runner.py"), str(sheets["Tests"]))
        self.assertNotIn("{root}", str(sheets))

    def test_the_command_of_the_summary_repeats_the_failure_elsewhere(self):
        self.regress()
        saved = {path: sha256(path.read_bytes()).hexdigest() for path in self.out.rglob("*") if path.is_file()}
        status, _, error = self.invoke("run", "--rerun", self.out, "--root", self.root, "--test", "broken",
                                       "--out", self.root / "out/again")
        self.assertEqual((status, error), (1, ""))
        self.assertEqual(saved, {path: sha256(path.read_bytes()).hexdigest() for path in self.out.rglob("*") if path.is_file()})

    def test_a_summary_without_failures_explains_nothing(self):
        self.plan.write_text(PLAN.replace('args = ["-I{lib}/inc"]', 'args = ["good"]'), encoding="utf-8")
        self.assertEqual(self.invoke("run", self.plan, "--out", self.out)[0], 0)
        self.assertNotIn("Names of paths", (self.out / "summary.md").read_text(encoding="utf-8"))

    def test_a_copy_of_the_plan_and_a_template_get_the_names(self):
        workbook = self.root / "nightly.xlsx"
        self.assertEqual(self.invoke("plan", "export", self.plan, "--xlsx", workbook)[0], 0)
        self.plan = workbook
        self.regress()
        repository = Path(__file__).resolve().parents[1] / "examples/report-template"
        for options in (("--plan", workbook), ("--template", repository / "template.xlsx", "--report-map", repository / "report-map.toml")):
            with self.subTest(options=options[0]):
                report = self.root / f"{options[0].strip('-')}.xlsx"
                status, _, error = self.invoke("report", self.out, "--out", report, *options)
                self.assertEqual((status, error), (0, ""))
                text = str(self.cells(report))
                self.assertNotIn("someone", text)
                self.assertIn("{root}/runner.py -I{lib}/inc", text)


if __name__ == "__main__":
    unittest.main()
