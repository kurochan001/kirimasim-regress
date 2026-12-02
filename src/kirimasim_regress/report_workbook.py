# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Write new report sheets and edit the worksheet parts of copied workbooks."""

from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import posixpath
import re
from shutil import copyfileobj
from xml.dom import Node, minidom
from xml.parsers.expat import ExpatError
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.utils.cell import column_index_from_string, get_column_letter
from openpyxl.styles import Alignment, Font, PatternFill

ROW_LIMIT, COL_LIMIT = 1048576, 16384
SUMMARY, FAILURE, REFERENCES = "Regression summary", "Regression failures", "Regression references"
TEST_FIELDS = ("result", "passed_seeds", "failed_seeds", "first_error", "rerun_command", "waveform")
HEADINGS = {"result": "Result", "passed_seeds": "Passed seeds", "failed_seeds": "Failed seeds",
            "first_error": "First error", "rerun_command": "Rerun command", "waveform": "Waveform"}

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
OFFICE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT = "http://schemas.openxmlformats.org/package/2006/content-types"
XML = "http://www.w3.org/XML/1998/namespace"
XMLNS = "http://www.w3.org/2000/xmlns/"
WORKBOOK = "xl/workbook.xml"
RELATIONSHIPS = "xl/_rels/workbook.xml.rels"
TYPES = "[Content_Types].xml"
INVALID_TEXT = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def excel_text(value):
    value = INVALID_TEXT.sub("\ufffd", value)
    encoded = value.encode("utf-16-le")
    if len(encoded) <= 65534:
        return value
    suffix = " [truncated]"
    return encoded[:65534 - 2 * len(suffix)].decode("utf-16-le", errors="ignore") + suffix


def write_workbook(path, sections, styled=True):
    book = Workbook(write_only=True)
    for name, rows in sections.items():
        sheet = book.create_sheet(name)
        sheet.freeze_panes = "B2"
        for index, heading in enumerate(rows[0], 1):
            width = 70 if heading in ("First error", "Rerun command", "Reason", "Value", "Log path") else 23
            sheet.column_dimensions[get_column_letter(index)].width = width
        if len(rows) > ROW_LIMIT:
            raise ValueError(f"{name}: {len(rows)} rows exceed Excel's limit")
        for index, values in enumerate(rows):
            if len(values) > COL_LIMIT:
                raise ValueError(f"{name}: too many columns")
            row = []
            for value in values:
                cell = WriteOnlyCell(sheet, value=excel_text(value) if isinstance(value, str) else value)
                if isinstance(value, str):
                    cell.data_type = "s"
                if styled and (index == 0 or (name == SUMMARY and values[:2] == ("Priority", "Scope"))):
                    cell.fill = PatternFill("solid", fgColor="214B60")
                    cell.font = Font(color="FFFFFF", bold=True)
                    cell.alignment = Alignment(vertical="center")
                row.append(cell)
            sheet.append(row)
    book.save(path)


def children(parent, namespace, name):
    return (node for node in parent.childNodes if node.namespaceURI == namespace and node.localName == name)


def one(parent, namespace, name):
    found = list(children(parent, namespace, name))
    if len(found) != 1:
        raise ValueError(f"expected one workbook element {name}")
    return found[0]


def xml_bytes(doc):
    return doc.toxml(encoding="UTF-8").replace(b"\r", b"&#13;")


def element(parent, tag, **attributes):
    qualified = f"{parent.prefix}:{tag}" if parent.prefix else tag
    node = parent.ownerDocument.createElementNS(parent.namespaceURI, qualified)
    for key, value in attributes.items():
        node.setAttribute(key, str(value))
    return node


def cell_name(row, column):
    return f"{get_column_letter(column)}{row}"


def coordinate(address):
    match = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6})", address) if isinstance(address, str) else None
    if not match:
        raise ValueError(f"invalid cell address {address!r}")
    row, column = int(match[2]), column_index_from_string(match[1])
    if row > ROW_LIMIT or column > COL_LIMIT:
        raise ValueError(f"cell {address} is outside Excel's limits")
    return row, column


class Worksheet:
    def __init__(self, name, doc):
        self.name, self.doc = name, doc
        self.root = doc.documentElement
        if self.root.namespaceURI != MAIN or self.root.localName != "worksheet":
            raise ValueError(f"{name}: unsupported worksheet XML")
        self.data = one(self.root, MAIN, "sheetData")
        self.rows, self.cells, self.nonempty = {}, {}, defaultdict(list)
        self.merged, self.reserved, self.pending = [], defaultdict(list), defaultdict(dict)
        self.last_column = 0
        previous = 0
        for row in children(self.data, MAIN, "row"):
            number = int(row.getAttribute("r"))
            if not previous < number <= ROW_LIMIT:
                raise ValueError(f"{name}: invalid or unsorted worksheet rows")
            previous = number
            self.rows[number] = row
            last = 0
            for cell in children(row, MAIN, "c"):
                actual, column = self.coordinate(cell.getAttribute("r"))
                if actual != number or column <= last:
                    raise ValueError(f"{name}: invalid or unsorted worksheet cells")
                last = column
                self.cells[number, column] = cell
                if any(child.namespaceURI == MAIN and child.localName in ("v", "f", "is")
                       for child in cell.childNodes):
                    self.nonempty[column].append(number)
            self.last_column = max(self.last_column, last)
        for merges in children(self.root, MAIN, "mergeCells"):
            for merge in children(merges, MAIN, "mergeCell"):
                addresses = merge.getAttribute("ref").split(":")
                top, left = self.coordinate(addresses[0])
                bottom, right = self.coordinate(addresses[-1])
                self.merged.append((top, left, bottom, right))
                self.last_column = max(self.last_column, right)
        # An auto filter can span blank cells.
        for filter_ in children(self.root, MAIN, "autoFilter"):
            self.last_column = max(self.last_column, self.coordinate(filter_.getAttribute("ref").split(":")[-1])[1])

    def coordinate(self, address):
        try:
            return coordinate(address)
        except ValueError as error:
            raise ValueError(f"{self.name}: {error}") from None

    def column(self, letter):
        if not isinstance(letter, str):
            raise ValueError(f"{self.name}: invalid column {letter!r}")
        return self.coordinate(f"{letter}1")[1]

    def reserve(self, column, start, end):
        for first, last in self.reserved[column]:
            if first <= end and last >= start:
                raise ValueError(f"{self.name}!{cell_name(max(start, first), column)}: overlapping report targets")
        for top, left, bottom, right in self.merged:
            if left <= column <= right and top <= end and bottom >= start:
                raise ValueError(f"{self.name}!{cell_name(max(start, top), column)}: target is merged")
        for row in self.nonempty[column]:
            if start <= row <= end:
                raise ValueError(f"{self.name}!{cell_name(row, column)}: target already has content")
        self.reserved[column].append((start, end))

    def write(self, row, column, value):
        if not 1 <= row <= ROW_LIMIT or not 1 <= column <= COL_LIMIT:
            raise ValueError(f"{self.name}: report cell at row {row}, column {column} is outside Excel's limits")
        if value is not None:
            self.pending[row][column] = value

    def fill_cell(self, cell, value):
        if isinstance(value, str):
            cell.setAttribute("t", "inlineStr")
            inline = cell.appendChild(element(cell, "is"))
            value_node = inline.appendChild(element(inline, "t"))
            value_node.setAttributeNS(XML, "xml:space", "preserve")
            value = excel_text(value)
        else:
            cell.setAttribute("t", "b" if isinstance(value, bool) else "n")
            value_node = cell.appendChild(element(cell, "v"))
            value = str(int(value)) if isinstance(value, bool) else str(value)
        value_node.appendChild(self.doc.createTextNode(value))

    def render(self):
        old_rows = iter(self.rows.items())
        next_row, anchor = next(old_rows, (ROW_LIMIT + 1, None))
        if anchor is None:
            anchor = next((node for node in self.data.childNodes if node.nodeType == Node.ELEMENT_NODE), None)
        for row_number, additions in sorted(self.pending.items()):
            while next_row < row_number:
                end_anchor = anchor.nextSibling
                next_row, anchor = next(old_rows, (ROW_LIMIT + 1, end_anchor))
            row = self.rows.get(row_number)
            if row is None:
                row = element(self.data, "row", r=row_number)
                self.data.insertBefore(row, anchor)
            if row.hasAttribute("spans"):
                row.removeAttribute("spans")  # Optional optimization, invalidated by new cells.
            old_cells = iter(list(children(row, MAIN, "c")))
            cell = next(old_cells, None)
            after_cells = next((node for node in row.childNodes
                                if node.nodeType == Node.ELEMENT_NODE and node.localName != "c"), None)
            for column, value in sorted(additions.items()):
                old = self.cells.get((row_number, column))
                if old is not None:
                    self.fill_cell(old, value)
                    continue
                while cell is not None and self.coordinate(cell.getAttribute("r"))[1] < column:
                    cell = next(old_cells, None)
                address = cell_name(row_number, column)
                new = element(row, "c", r=address)
                self.fill_cell(new, value)
                row.insertBefore(new, cell if cell is not None else after_cells)
        dimension = next(children(self.root, MAIN, "dimension"), None)
        if dimension is not None and self.pending:
            addresses = dimension.getAttribute("ref").split(":")
            top, left = self.coordinate(addresses[0])
            bottom, right = self.coordinate(addresses[-1])
            top = min(top, min(self.pending))
            bottom = max(bottom, max(self.pending))
            left = min(left, min(min(row) for row in self.pending.values()))
            right = max(right, max(max(row) for row in self.pending.values()))
            dimension.setAttribute("ref", f"{cell_name(top, left)}:{cell_name(bottom, right)}")
        return xml_bytes(self.doc)


class Copy:
    """Keep all source parts except the edited worksheets and sheet directory entries."""

    def __init__(self, path, expected_sha=None):
        self.path, self.expected_sha = path, expected_sha

    def __enter__(self):
        if self.path.suffix.lower() != ".xlsx":
            raise ValueError("the source or template must be an .xlsx workbook")
        content = self.path.read_bytes()
        if self.expected_sha and sha256(content).hexdigest() != self.expected_sha:
            raise ValueError("the source workbook changed while generating the report")
        try:
            self.source = ZipFile(BytesIO(content))
        except BadZipFile as error:
            raise ValueError(f"{self.path.name}: {error}") from None
        try:
            self.load()
        except BaseException:
            self.source.close()
            raise
        return self

    def __exit__(self, *_):
        self.source.close()

    def part(self, path, ns, root):
        try:
            data = self.source.read(path)
            doc = minidom.parseString(data)
        except (KeyError, BadZipFile, ExpatError) as error:
            raise ValueError(f"{path}: invalid workbook XML ({error})") from None
        if doc.doctype is not None or doc.documentElement.namespaceURI != ns or doc.documentElement.localName != root:
            raise ValueError(f"{path}: unsupported workbook XML")
        return doc

    def load(self):
        members = self.source.namelist()
        self.parts = set(members)
        if len(self.parts) != len(members) or any(path.lower().startswith("_xmlsignatures/") for path in members):
            raise ValueError("signed workbooks and duplicate package parts are unsupported")
        self.workbook = self.part(WORKBOOK, MAIN, "workbook")
        self.rels = self.part(RELATIONSHIPS, PACKAGE_REL, "Relationships")
        self.types = self.part(TYPES, CONTENT, "Types")
        self.sheet_list = one(self.workbook.documentElement, MAIN, "sheets")
        self.ids = {rel.getAttribute("Id"): rel for rel in children(self.rels.documentElement, PACKAGE_REL, "Relationship")}
        self.entries = {sheet.getAttribute("name"): sheet for sheet in children(self.sheet_list, MAIN, "sheet")}
        self.edits = {}

    def sheet(self, name):
        if not isinstance(name, str) or name not in self.entries:
            raise ValueError(f"missing report worksheet {name!r}")
        relation = self.ids[self.entries[name].getAttributeNS(OFFICE_REL, "id")]
        if relation.getAttribute("Type") != f"{OFFICE_REL}/worksheet" or relation.getAttribute("TargetMode") == "External":
            raise ValueError(f"{name}: target is not a worksheet")
        target = relation.getAttribute("Target")
        part = posixpath.normpath(target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target))
        if part not in self.edits:
            self.edits[part] = Worksheet(name, self.part(part, MAIN, "worksheet"))
        return self.edits[part]

    def save(self, path, sections):
        names = {name.casefold() for name in self.entries}
        for name in sections:
            if name.casefold() in names:
                raise ValueError(f"{name}: standard report sheet already exists")
        scratch = BytesIO()
        write_workbook(scratch, sections, styled=False)
        additions = {}
        sheet_id = max(int(sheet.getAttribute("sheetId")) for sheet in self.entries.values())
        part_number = relation_number = 0
        with ZipFile(scratch) as generated:
            for index, name in enumerate(sections, 1):
                sheet_id += 1
                part_number += 1
                part = f"xl/worksheets/sheet{part_number}.xml"
                while part in self.parts:
                    part_number += 1
                    part = f"xl/worksheets/sheet{part_number}.xml"
                relation_number += 1
                while f"rId{relation_number}" in self.ids:
                    relation_number += 1
                rid = f"rId{relation_number}"
                sheet = element(self.sheet_list, "sheet", name=name, sheetId=sheet_id)
                sheet.setAttributeNS(XMLNS, "xmlns:r", OFFICE_REL)
                sheet.setAttributeNS(OFFICE_REL, "r:id", rid)
                self.sheet_list.appendChild(sheet)
                root = self.rels.documentElement
                root.appendChild(element(root, "Relationship", Id=rid, Type=f"{OFFICE_REL}/worksheet",
                                         Target=f"/{part}"))
                root = self.types.documentElement
                root.appendChild(element(root, "Override", PartName=f"/{part}",
                                         ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"))
                additions[part] = generated.read(f"xl/worksheets/sheet{index}.xml")

        changes = {name: sheet.render() for name, sheet in self.edits.items() if sheet.pending}
        changes.update({part: xml_bytes(doc) for part, doc in
                        ((WORKBOOK, self.workbook), (RELATIONSHIPS, self.rels), (TYPES, self.types))})
        with ZipFile(path, "w", compression=ZIP_DEFLATED) as output:
            output.comment = self.source.comment
            for member in self.source.infolist():
                if member.filename in changes:
                    output.writestr(member, changes[member.filename])
                else:
                    # Open the original before its ZipInfo is updated by the destination.
                    with self.source.open(member) as original, output.open(member, "w") as destination:
                        copyfileobj(original, destination)
            for part, data in additions.items():
                output.writestr(part, data)
