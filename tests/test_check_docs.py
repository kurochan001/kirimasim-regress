# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""Tests of tools/check_docs.py: each check fails on a pair of documents that breaks it.

    python3 -m unittest discover -s tests
"""

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_docs", ROOT / "tools/check_docs.py")
check_docs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_docs)

ENGLISH = """# Title

[日本語](doc.ja.md) · The rules are in "Part" (see "Part"). `see "Example"` is code.

## Part

- one
- two

1. first

| A | B |
| --- | --- |
| x | y \\| z |

```toml
a = 1
```

![A figure](fig.svg) · [Part](#part) · [Here](#here) <a id="here"></a>
"""

JAPANESE = """# 題

[English](doc.md) · 規則は「部分」にあります（「部分」を参照）。`「例」を参照` はコードです。

## 部分

- 一
- 二

1. 最初

| A | B |
| --- | --- |
| x | y \\| z |

```toml
a = 1
```

![図](fig.ja.svg) · [部分](#部分) · [ここ](#here) <a id="here"></a>
"""

FIGURE = """<svg xmlns="http://www.w3.org/2000/svg" xml:lang="{lang}" viewBox="0 0 10 10">
  <title>{title}</title>
  <desc>{title}</desc>
</svg>
"""


class CheckDocsTests(unittest.TestCase):
    def tree(self, directory, change=None):
        """Write a valid pair of documents and figures, then apply change(name, text) to each file."""
        files = {"doc.md": ENGLISH, "doc.ja.md": JAPANESE,
                 "fig.svg": FIGURE.format(lang="en", title="A figure"),
                 "fig.ja.svg": FIGURE.format(lang="ja", title="図")}
        for name, text in files.items():
            text = change(name, text) if change else text
            if text is not None:
                (directory / name).write_text(text, encoding="utf-8")
        return check_docs.check(directory)

    def assert_problem(self, change, expected):
        with tempfile.TemporaryDirectory() as directory:
            problems, _, _ = self.tree(Path(directory), change)
        self.assertTrue(any(expected in problem for problem in problems), (expected, problems))

    def test_a_valid_pair_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(self.tree(Path(directory)), ([], 1, 2))

    def test_1_each_document_and_figure_has_its_other_version(self):
        self.assert_problem(lambda n, t: None if n == "doc.ja.md" else t, "doc.ja.md is missing")
        self.assert_problem(lambda n, t: None if n == "fig.ja.svg" else t, "fig.ja.svg is missing")

    def test_2_headings_and_the_items_of_each_section_match(self):
        ja = "doc.ja.md"
        self.assert_problem(lambda n, t: t + "\n### 余分\n" if n == ja else t, "headings differ")
        self.assert_problem(lambda n, t: t.replace("- 二\n", "") if n == ja else t, "bullets of this section differ")
        self.assert_problem(lambda n, t: t.replace("1. 最初\n", "") if n == ja else t,
                            "numbered items of this section differ")
        self.assert_problem(lambda n, t: t.replace("| x | y \\| z |\n", "") if n == ja else t,
                            "table rows of this section differ")

    def test_3_each_table_row_has_the_cells_of_its_header(self):
        self.assert_problem(lambda n, t: t.replace("| x | y \\| z |", "| x | y | z |") if n.endswith(".md") else t,
                            "this table row has 3 cells, and its header 2")

    def test_4_code_blocks_match_and_toml_is_read(self):
        self.assert_problem(lambda n, t: t.replace("a = 1", "a = 2") if n == "doc.ja.md" else t,
                            "this code block differs")
        self.assert_problem(lambda n, t: t.replace("a = 1", "a = ") if n.endswith(".md") else t,
                            "this TOML block cannot be read")

    def test_5_each_reference_names_a_heading(self):
        self.assert_problem(lambda n, t: t.replace('(see "Part")', '(see "Nowhere")') if n == "doc.md" else t,
                            'no heading is named "Nowhere"')
        self.assert_problem(lambda n, t: t.replace("（「部分」を参照）", "（「どこにもない」を参照）")
                            if n == "doc.ja.md" else t, 'no heading is named "どこにもない"')

    def test_6_links_point_to_files_and_anchors_that_exist(self):
        self.assert_problem(lambda n, t: t.replace("(fig.svg)", "(missing.svg)") if n == "doc.md" else t,
                            "the link target missing.svg does not exist")
        self.assert_problem(lambda n, t: t.replace("(#part)", "(#nowhere)") if n == "doc.md" else t,
                            "the anchor #nowhere is not in doc.md")

    def test_7_figures_are_well_formed_with_title_description_and_language(self):
        self.assert_problem(lambda n, t: t.replace("</svg>", "") if n == "fig.svg" else t, "not well-formed XML")
        self.assert_problem(lambda n, t: t.replace("  <desc>A figure</desc>\n", "") if n == "fig.svg" else t,
                            "no title or no description")
        self.assert_problem(lambda n, t: t.replace('xml:lang="en"', 'xml:lang="ja"') if n == "fig.svg" else t,
                            "xml:lang is 'ja'")

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.tree(root)
            command = [sys.executable, str(ROOT / "tools/check_docs.py"), "--root", str(root)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual((result.returncode, result.stdout), (0, "documents: 1 pairs, 2 figures\n"))
            (root / "doc.ja.md").unlink()
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("doc.md:1: doc.ja.md is missing", result.stdout)


if __name__ == "__main__":
    unittest.main()
