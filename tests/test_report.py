# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""M2 regression reporting, OOXML preservation and CI publication."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.dom import minidom
from zipfile import ZIP_DEFLATED, ZipFile
import zlib

from openpyxl import load_workbook
from openpyxl.chart import BarChart, Reference

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kirimasim_regress import cli  # noqa: E402
from kirimasim_regress.plan.export import to_xlsx  # noqa: E402
from kirimasim_regress.plan.model import digest, to_json  # noqa: E402
from kirimasim_regress.report import create_report  # noqa: E402
from kirimasim_regress.report_publish import publish_report  # noqa: E402
from kirimasim_regress.report_workbook import FAILURE, REFERENCES, SUMMARY, TEST_FIELDS, excel_text  # noqa: E402

SAMPLE = ROOT / "examples/report-template"
COMMIT = "a8" * 20
START = "2026-12-03T00:00:00Z"
DIAGNOSTIC = "=1+1 " + "🏷" * 17000
NAMES = ("pass", "failure", "known", "expired", "stopped", "skipped", "error", "unselected")
XR = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def fixture_image():
    def chunk(kind, contents):
        data = kind + contents
        return struct.pack(">I", len(contents)) + data + struct.pack(">I", zlib.crc32(data))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes.fromhex("00c84521415a7300415a73c84521")))
            + chunk(b"IEND", b""))


def add_drawings(original):
    """Add a shape and image next to the valid chart that openpyxl wrote."""
    anchor = f'<oneCellAnchor xmlns="{XR}" xmlns:a="{A}" xmlns:r="{R}">'
    pictures = (anchor + '<from><col>11</col><colOff>0</colOff><row>3</row><rowOff>0</rowOff></from>'
                '<ext cx="800000" cy="400000"/><pic><nvPicPr><cNvPr id="2" name="Image"/>'
                '<cNvPicPr/></nvPicPr><blipFill><a:blip r:embed="rId2"/>'
                '<a:stretch><a:fillRect/></a:stretch></blipFill><spPr>'
                '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></spPr></pic><clientData/></oneCellAnchor>')
    shapes = (anchor + '<from><col>11</col><colOff>0</colOff><row>7</row><rowOff>0</rowOff></from>'
              '<ext cx="1300000" cy="400000"/><sp><nvSpPr><cNvPr id="3" name="Label"/><cNvSpPr/>'
              '</nvSpPr><spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill>'
              '<a:srgbClr val="415A73"/></a:solidFill></spPr><txBody><a:bodyPr/><a:lstStyle/>'
              '<a:p><a:r><a:t>Review label</a:t></a:r></a:p></txBody></sp><clientData/></oneCellAnchor>')
    scratch = io.BytesIO()
    with ZipFile(original) as source, ZipFile(scratch, "w", compression=ZIP_DEFLATED) as output:
        for name in source.namelist():
            data = source.read(name)
            if name == "xl/drawings/drawing1.xml":
                doc = minidom.parseString(data)
                for markup in (pictures, shapes):
                    doc.documentElement.appendChild(doc.importNode(minidom.parseString(markup).documentElement, True))
                data = doc.toxml(encoding="UTF-8")
            elif name == "xl/drawings/_rels/drawing1.xml.rels":
                data = data.replace(b"</Relationships>", (
                    f'<Relationship Type="{R}/image" Target="../media/image1.png" Id="rId2"/></Relationships>'
                ).encode())
            elif name == "[Content_Types].xml":
                data = data.replace(b"<Override", b'<Default Extension="png" ContentType="image/png"/><Override', 1)
            elif name == "xl/worksheets/sheet1.xml":
                data = data.replace(b"<worksheet ", (
                    '<worksheet xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
                    'xmlns:test="urn:test" mc:Ignorable="test" '
                ).encode(), 1)
            output.writestr(name, data)
        output.writestr("xl/media/image1.png", fixture_image())
    original.write_bytes(scratch.getvalue())


class ReportTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.runs = self.root / "saved"
        self.runs.mkdir()
        selections = [{"name": name, "script": "fixture.py", "tags": ["ci"]} for name in NAMES]
        selections[1]["seeds"] = [1, 2]
        selections[2]["known_issue"] = "issue #47"
        selections[5]["skip"] = "fixture disabled"
        del selections[-1]["tags"]
        self.model = {
            "schema": "kirimasim-regress.plan/1", "plan": {"name": "Report test"}, "defaults": {},
            "build": [{"name": "check", "simulator": "icarus", "files": ["fixture.sv"]}],
            "item": [{"id": "FIFO", "priority": 1, "refs": ["FIFO-1", "FIFO-2"], "test": selections[:2]},
                     {"id": "Other", "priority": 2, "test": selections[2:]}],
        }
        self.records = [
            self.result("pass"), self.result("failure", seed=1),
            self.result("failure", "fail", seed=2, first_error=DIAGNOSTIC),
            self.result("failure", seed=2, attempt=2, wave=True, waveform="tests/failure/2/attempt-2/wave.vcd"),
            self.result("known", "fail", known=True, known_issue="issue #47"),
            self.result("expired", "timeout", reason="time limit"),
            self.result("stopped", "not run", reason="interrupted"),
            self.result("skipped", "not run", reason="skipped: fixture disabled"),
            self.result("error", "error", reason="invalid input"),
            self.result("check", "fail", kind="build", item="build", reason="build failed"),
        ]
        self.snapshot = self.runs / "plan.json"
        self.snapshot.write_text(to_json(self.model), encoding="utf-8")
        self.source = self.snapshot
        self.metadata = {
            "schema": "kirimasim-regress.regression/1", "start": START, "end": "2026-12-03T01:00:00Z",
            "finished": True, "interrupted": False,
            "selection": {"items": [], "tests": [], "tags": ["ci"], "priority": None, "not_selected": 1,
                          "random_seeds": False},
            "provenance": {"commit": COMMIT, "ci_run": "pipeline-1"},
        }
        self.save()

    def result(self, name, klass="pass", **fields):
        return {"schema": "kirimasim-regress.results/1", "item": "FIFO" if name in NAMES[:2] else "Other",
                "test": name, "seed": None, "class": klass, "kind": "test", "attempt": 1,
                "known": False, "wave": False, "first_error": "", "reason": "",
                "command": ["fixture.py", "a b"], "directory": f"tests/{name}/attempt-1", **fields}

    def save(self):
        self.metadata["plan"] = {"file": str(self.source), "sha256": sha256(self.source.read_bytes()).hexdigest(),
                                 "digest": digest(self.model), **self.metadata.get("plan", {})}
        (self.runs / "regression.json").write_text(json.dumps(self.metadata), encoding="utf-8")
        (self.runs / "results.jsonl").write_text("".join(json.dumps(row) + "\n" for row in self.records),
                                               encoding="utf-8")

    def invoke(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = cli.main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()

    def book(self, path):
        book = load_workbook(path)
        self.addCleanup(book.close)
        return book

    def test_report_from_real_run_after_removing_source(self):
        script = self.root / "works.py"
        script.write_text("print('done')\n", encoding="utf-8")
        source = self.root / "run.toml"
        source.write_text('[plan]\nname = "Smoke"\n[[item]]\nid = "One"\n'
                          '[[item.test]]\nname = "test"\nscript = "works.py"\n',
                          encoding="utf-8")
        config = self.root / "config.toml"
        config.touch()
        output = self.root / "real"
        code, expected, err = self.invoke("plan", "export", source, "--config", config, "--json")
        self.assertEqual(code, 0, err)
        args = ("run", source, "--config", config, "--ci-commit", COMMIT, "--out", output)
        self.assertEqual(self.invoke(*args)[0], 2)
        code, progress, err = self.invoke(*args, "--ci-run", "job-9")
        self.assertEqual(code, 0, progress + err)
        self.assertEqual((output / "plan.json").read_bytes(), expected.encode())
        metadata = json.loads((output / "regression.json").read_bytes())
        self.assertEqual(metadata["plan"]["sha256"], sha256(source.read_bytes()).hexdigest())
        self.assertEqual(metadata["provenance"], {"commit": COMMIT, "ci_run": "job-9"})
        script.unlink()
        source.unlink()
        code, _, err = self.invoke("report", output)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.book(output / "report.xlsx")["Tests"]["C2"].value, "pass")

    def test_counts_and_evidence_keep_primary_failure(self):
        book = self.book(create_report(self.runs))
        self.assertEqual(book[SUMMARY]["B3"].value, COMMIT)
        self.assertTrue(book[SUMMARY]["B7"].value)
        summary = list(book[SUMMARY].values)
        counts = {(row[0], row[1]): row[2:] for row in summary if row[1] in ("Runs", "Tests", "Items")}
        self.assertEqual(counts["All", "Runs"], (2, 1, 1, 1, 1, 1, 1, 0))
        self.assertEqual(counts["All", "Tests"], (1, 1, 1, 1, 1, 1, 1, 1))
        self.assertEqual(counts[1, "Items"], (0, 1, 0, 0, 0, 0, 0, 0))
        row = book["Tests"][3]
        self.assertEqual(tuple(c.value for c in row[2:5]), ("fail", "1", "2"))
        self.assertEqual((row[5].data_type, row[5].value), ("s", excel_text(DIAGNOSTIC)))
        self.assertTrue(row[5].value.endswith(" [truncated]"))
        self.assertEqual(row[7].value, "tests/failure/2/attempt-2/wave.vcd")
        details = list(book[FAILURE].values)[1:]
        attempts = [(r[4], r[5]) for r in details if r[2] == "failure"]
        self.assertEqual(attempts, [(1, "fail"), (2, "pass")])
        self.assertIn(("fixture.py 'a b'", "tests/failure/attempt-1/output.log"), [r[8:10] for r in details])
        self.assertIn("issue #47", [r[10] for r in details])
        self.assertEqual({r[0] for r in details}, {"test", "build"})
        self.assertEqual([r[0] for r in list(book[REFERENCES].values)[1:]], ["FIFO-1", "FIFO-2", None])

    def test_legacy_partial_and_invalid_evidence(self):
        plan = self.root / "plan.json"
        plan.write_bytes(self.snapshot.read_bytes())
        self.snapshot.unlink()
        self.source = plan
        del self.metadata["provenance"]
        self.metadata["finished"] = False
        self.metadata["interrupted"] = True
        self.records = self.records[:1]
        self.save()
        code, _, err = self.invoke("report", self.runs)
        self.assertEqual(code, 2, err)
        code, _, err = self.invoke("report", self.runs, "--plan", plan)
        self.assertEqual(code, 0, err)
        book = self.book(self.runs / "report.xlsx")
        values = dict(row[:2] for row in list(book[SUMMARY].values)[1:14])
        self.assertEqual(values["commit"], "unknown")
        self.assertTrue(values["interrupted"])
        self.assertEqual(book["Tests"]["C3"].value, "not run")
        self.assertEqual(book["Tests"]["C9"].value, "not selected")
        self.assertEqual(self.invoke("report", self.runs, "--plan", plan)[0], 2)
        result = self.root / "trying.xlsx"
        self.records[0]["schema"] = "unknown"
        self.save()
        self.assertEqual(self.invoke("report", self.runs, "--plan", plan, "--out", result)[0], 2)
        self.assertFalse(result.exists())
        plan.write_text(to_json({**self.model, "plan": {"name": "wrong plan"}}), encoding="utf-8")
        code, _, err = self.invoke("report", self.runs, "--plan", plan, "--out", result)
        self.assertEqual(code, 2, err)
        self.assertIn("digest", err)

    def test_mapped_template_checks_targets_and_preserves_style(self):
        template = SAMPLE / "template.xlsx"
        path = SAMPLE / "report-map.toml"
        report = self.book(create_report(self.runs, template=template, report_map=path))
        original = self.book(template)
        self.assertEqual(report["Overview"]["B3"].value, COMMIT)
        self.assertEqual(report["Overview"]["B3"].style_id, original["Overview"]["B3"].style_id)
        self.assertEqual(report["Test results"]["E5"].value, excel_text(DIAGNOSTIC))
        self.assertEqual(report["Test results"]["E5"].data_type, "s")
        map_text = path.read_text(encoding="utf-8")
        for old, new, message in [
            ("25000", "2", "exceed capacity"), ('cell = "B2"', 'cell = "A2"', "already has content"),
            ('cell = "B2"', 'cell = "A1"', "merged"), ('cell = "B2"', 'cell = "B3"', "overlapping"),
            ('cell = "B2"', 'cell = "XFE1"', "outside"), ('sheet = "Overview"', 'sheet = "Away"', "missing"),
            ('test = "C"', 'test = "B"', "overlapping"), ('test = "C"', 'other = "C"', "unknown"),
        ]:
            with self.subTest(message=message):
                mapping = self.root / "map.toml"
                mapping.write_text(map_text.replace(old, new), encoding="utf-8")
                out = self.root / "bad.xlsx"
                with self.assertRaisesRegex(ValueError, message):
                    create_report(self.runs, out, template=template, report_map=mapping)
                self.assertFalse(out.exists())

    def test_source_workbook_and_drawing_parts_stay_intact(self):
        source = self.root / "source.xlsx"
        to_xlsx(self.model, source, "en")
        book = load_workbook(source)
        worksheet = book["plan"]
        worksheet["AZ2"] = "=SUM(1,2)"
        worksheet["AY3"] = 4
        chart = BarChart()
        chart.add_data(Reference(worksheet, min_col=51, min_row=3))
        worksheet.add_chart(chart, "M13")
        book.save(source)
        book.close()
        add_drawings(source)
        recorded = sha256(source.read_bytes()).hexdigest()
        self.source = source
        self.metadata.pop("plan")
        self.save()
        code, _, err = self.invoke("report", self.runs)
        self.assertEqual(code, 2, err)
        report = create_report(self.runs, source=source)
        self.assertEqual(sha256(source.read_bytes()).hexdigest(), recorded)
        with ZipFile(source) as original, ZipFile(report) as copy:
            edits = {part for part in original.namelist() if original.read(part) != copy.read(part)}
            self.assertEqual(edits, {"[Content_Types].xml", "xl/workbook.xml", "xl/_rels/workbook.xml.rels",
                                     "xl/worksheets/sheet1.xml"})
            drawing = minidom.parseString(copy.read("xl/drawings/drawing1.xml"))
            for kind in ("pic", "sp", "graphicFrame"):
                self.assertEqual(len(drawing.getElementsByTagNameNS(XR, kind)), 1)
            sheet = copy.read("xl/worksheets/sheet1.xml")
            root = minidom.parseString(sheet).documentElement
            self.assertEqual(root.getAttribute("xmlns:test"), "urn:test")
            self.assertEqual(root.getAttribute("mc:Ignorable"), "test")
            self.assertIsNone(copy.testzip())
        book = load_workbook(report, read_only=True)
        try:
            sheet_ = book["plan"]
            self.assertEqual(sheet_["AZ2"].value, "=SUM(1,2)")
            self.assertEqual(tuple(c.value for c in list(sheet_[1])[-len(TEST_FIELDS):]),
                             ("Result", "Passed seeds", "Failed seeds", "First error", "Rerun command", "Waveform"))
            self.assertEqual(sheet_["BB3"].value, "1")
        finally:
            book.close()
        changed = self.root / "changed.xlsx"
        with ZipFile(source) as original, ZipFile(changed, "w") as copy:
            for part in original.namelist():
                copy.writestr(part, original.read(part))
            copy.comment = b"same plan, different file"
        with self.assertRaisesRegex(ValueError, "workbook's SHA-256"):
            create_report(self.runs, self.root / "changed-report.xlsx", source=changed)
        self.assertTrue(create_report(self.runs, self.root / "generic.xlsx", generic=True).exists())

    def test_external_input_mapping_hash_from_the_actual_run(self):
        source = self.root / "plan.xlsx"
        test = {"name": "run", "script": "works.py", "timeout": "10s"}
        model = {**self.model, "build": [], "item": [{"id": "One", "test": [test]}]}
        to_xlsx(model, source, "en")
        workbook = load_workbook(source)
        workbook["plan"].title = "Verification"
        workbook["Verification"].insert_rows(1)
        workbook.save(source)
        workbook.close()
        (self.root / "works.py").write_text("print('done')\n", encoding="utf-8")
        config = self.root / "config.toml"
        config.touch()
        mapping = self.root / "input-map.toml"
        mapping.write_text('sheet = "Verification"\nheader_row = 2\n', encoding="utf-8")
        output = self.root / "run"
        code, _, err = self.invoke("run", source, "--map", mapping, "--config", config, "--out", output)
        self.assertEqual(code, 0, err)
        record = json.loads((output / "regression.json").read_bytes())
        self.assertEqual(record["plan"]["mapping_sha256"], sha256(mapping.read_bytes()).hexdigest())
        code, _, err = self.invoke("report", output, "--plan", source)
        self.assertEqual(code, 2, err)
        self.assertIn("external workbook mapping", err)
        options = ("--plan", source, "--map", mapping)
        code, _, err = self.invoke("report", output, *options)
        self.assertEqual(code, 0, err)
        sheet = self.book(output / "report.xlsx")["Verification"]
        self.assertEqual([cell.value for cell in sheet[2]][-6], "Result")
        self.assertEqual([cell.value for cell in sheet[3]][-6], "pass")
        with mapping.open("a", encoding="utf-8") as stream:
            stream.write("# same mapping\n")
        code, _, err = self.invoke("report", output, *options, "--out", self.root / "changed.xlsx")
        self.assertEqual(code, 2, err)
        self.assertIn("mapping's SHA-256", err)

    def test_publication_never_rewinds_and_reuses_same_bytes(self):
        destination = self.root / "shared"
        destination.mkdir()
        older = create_report(self.runs, self.root / "older.xlsx")
        old_metadata = self.metadata.copy()
        self.metadata["start"] = "2026-12-03T00:01:00Z"
        self.metadata["provenance"] = {"commit": "b" * 40, "ci_run": "pipeline-2"}
        self.save()
        self.records = [dict(row, **{"class": "pass", "known": False, "reason": "", "first_error": ""})
                        for row in self.records if not row["wave"] and row["kind"] == "test"]
        self.save()
        newer = create_report(self.runs, self.root / "newer.xlsx")
        path = publish_report(newer, self.runs, destination)
        self.assertEqual(path.name, f"{'b' * 40}-pipeline-2.xlsx")
        self.assertEqual(publish_report(newer, self.runs, destination), path)
        self.metadata = old_metadata
        self.save()
        older_path = publish_report(older, self.runs, destination)
        self.assertEqual(older_path.read_bytes(), older.read_bytes())
        self.assertEqual((destination / "latest.xlsx").read_bytes(), newer.read_bytes())
        changed = self.root / "collision.xlsx"
        with ZipFile(older) as original, ZipFile(changed, "w") as copy:
            for part in original.namelist():
                copy.writestr(part, original.read(part))
            copy.comment = b"different bytes"
        with self.assertRaisesRegex(ValueError, "publication collision"):
            publish_report(changed, self.runs, destination)


if __name__ == "__main__":
    unittest.main()
