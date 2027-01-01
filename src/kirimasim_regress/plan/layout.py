# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""The fields of a plan, the generic layout of a workbook and its headings, and mappings.

The headings are the column names of the two tables of docs/PLAN.md and
docs/PLAN.ja.md ("Excel layout"); a field's own name, such as out_arg, is a
heading too. A mapping names the sheet, the heading row and the columns of a
team's own layout (docs/notes/m1a-proposal.md, "A workbook in a team's own layout").
"""

from kirimasim_regress.plan import values as v
from kirimasim_regress.plan.formal_rules import source as formal_source
from kirimasim_regress.plan.log_goals import functional_source, goal_cell, log_source, relative_path
from kirimasim_regress.plan.measurement_rules import source as measurement_source
from kirimasim_regress.plan.rtl_goals import CODE_FIELDS, EXCLUSION_FIELDS, code_source

# The fields of a test, with the reader of each. A dotted field "params.X" is one
# entry of a table field; pass.* are the pass rules.
TEST_FIELDS = {
    "name": v.name,
    "build": v.name,
    "script": v.text,
    "args": v.words,
    "inputs": lambda x: v.table(x, v.text),
    "params": lambda x: v.table(x, v.scalar),
    "seeds": v.seeds,
    "timeout": v.duration,
    "command_timeout": v.duration,
    "pass.exit_codes": v.exit_codes,
    "pass.require": v.patterns,
    "pass.forbid": v.patterns,
    "tags": lambda x: v.text_list(x, v.tag),
    "cpus": lambda x: v.whole(x, 1),
    "skip": v.text,
    "known_issue": v.text,
    "known_error": v.pattern,
    "first_error_pattern": v.pattern,
    "error_exit_codes": v.exit_codes,
    "build_exit_codes": v.exit_codes,
    "out_arg": v.text,
    "timeout_arg": v.text,
    "junit": v.text,
    "junit_skipped": v.choice("fail", "allow"),
    "seed_arg": v.text,
    "input_arg": v.text,
    "input_copy": lambda x: v.table(x, v.text),
    "param_arg": v.text,
    "wave_arg": v.words,
    "wave_signals": v.text_list,
    "env": lambda x: v.table(x, v.text),
    "path": v.text_list,
    "cwd": v.text,
    "interpreter": v.text,
    "log_coverage": log_source,
    "functional_coverage": functional_source,
    "code_coverage": code_source,
    "measurements": measurement_source,
    "formal": formal_source,
    "experiment": lambda value: relative_path(v.text(value)).as_posix(),
}
TABLE_FIELDS = {"inputs": v.text, "params": v.scalar, "input_copy": v.text, "env": v.text}
EXPLORATION_FIELDS = {
    "explore_rounds": lambda value: v.whole(value, 1),
    "explore_seeds": lambda value: v.whole(value, 1, v.MAX_SEED + 1),
    "explore_time": v.duration,
}
ITEM_FIELDS = {
    "id": v.item_id,
    "title": v.text,
    "priority": lambda x: v.whole(x, 1),
    "refs": v.text_list,
    "uses": lambda value: v.text_list(value, v.name),
    "owner": v.text,
    "notes": v.text,
    "coverage.goals": goal_cell,
}
BUILD_FIELDS = {"name": v.name, "simulator": v.text, "files": v.words, "top": v.text, "options": v.words,
                "fail_on_error": v.boolean, "design_inputs": v.words}
DEFAULT_FIELDS = {key: read for key, read in TEST_FIELDS.items()
                  if key not in ("name", "build", "script", "log_coverage", "functional_coverage", "code_coverage",
                                 "measurements", "formal", "experiment")}
DEFAULT_FIELDS["first_seed"] = lambda x: v.whole(x, 0)
WORKBOOK_DEFAULTS = {"param_columns": v.text_list, "input_columns": v.text_list}

# The order of keys in the model and in the JSON of a plan.
PLAN_ORDER = ["name", "source"]
BUILD_ORDER = list(BUILD_FIELDS)
ITEM_ORDER = ["id", "title", "priority", "refs", "uses", "owner", "notes", "coverage", "test"]
TEST_ORDER = ["name", "build", "script", "args", "inputs", "params", "seeds", "timeout", "command_timeout", "pass",
              "tags", "cpus", "skip", "known_issue", "known_error", "first_error_pattern", "error_exit_codes", "build_exit_codes",
              "out_arg", "timeout_arg", "junit", "junit_skipped", "seed_arg",
              "input_arg", "input_copy", "param_arg", "wave_arg", "wave_signals", "env", "path", "cwd", "interpreter", "log_coverage",
              "functional_coverage", "code_coverage", "measurements", "formal", "experiment"]
DEFAULT_ORDER = ["first_seed"] + [key for key in TEST_ORDER if key not in ("name", "build", "script")]
PASS_ORDER = ["exit_codes", "require", "forbid"]

# The headings of the sheet "plan" in English and in Japanese (docs/PLAN.md and docs/PLAN.ja.md).
PLAN_HEADINGS = {
    "en": {"ID": "id", "Title": "title", "Priority": "priority", "Refs": "refs", "Uses": "uses", "Coverage goals": "coverage.goals",
           "Owner": "owner", "Notes": "notes", "Test": "name", "Build": "build", "Script": "script", "Args": "args",
           "Seeds": "seeds", "Timeout": "timeout", "Pass exit codes": "pass.exit_codes", "Require": "pass.require",
           "Forbid": "pass.forbid", "Tags": "tags", "CPUs": "cpus", "Skip": "skip", "Known issue": "known_issue",
           "First error pattern": "first_error_pattern", "Error exit codes": "error_exit_codes",
           "Build exit codes": "build_exit_codes",
           "Log coverage": "log_coverage", "Functional coverage": "functional_coverage", "Code coverage": "code_coverage",
           "Measurements": "measurements", "Formal": "formal", "Experiment evidence": "experiment",
           "Wave signals": "wave_signals"},
    "ja": {"ID": "id", "項目": "title", "優先度": "priority", "参照": "refs", "参照テスト": "uses", "カバレッジの目標": "coverage.goals",
           "担当": "owner", "備考": "notes", "テスト": "name", "ビルド": "build", "スクリプト": "script", "引数": "args",
           "種": "seeds", "時間の上限": "timeout", "合格の終了コード": "pass.exit_codes", "必要なパターン": "pass.require",
           "禁止するパターン": "pass.forbid", "タグ": "tags", "CPU 数": "cpus", "スキップ": "skip",
           "既知の問題": "known_issue", "ログカバレッジ": "log_coverage", "機能カバレッジ": "functional_coverage",
           "最初のエラーのパターン": "first_error_pattern", "エラーの終了コード": "error_exit_codes",
           "ビルド失敗の終了コード": "build_exit_codes",
           "コードカバレッジ": "code_coverage", "測定値": "measurements", "フォーマル": "formal", "実験の証跡": "experiment",
           "波形の信号": "wave_signals"},
}
BUILD_HEADINGS = {"en": {"Name": "name", "Simulator": "simulator", "Files": "files", "Top": "top", "Options": "options",
                         "Design inputs": "design_inputs"},
                  "ja": {"名前": "name", "シミュレータ": "simulator", "ファイル": "files", "トップ": "top",
                         "オプション": "options", "デザイン入力": "design_inputs"}}
PAIR_HEADINGS = {"en": {"Field": "field", "Value": "value"}, "ja": {"フィールド": "field", "値": "value"}}
CODE_HEADINGS = {
    "en": dict(zip(("Build", "Scope", "Sources", "Line", "Branch", "Expression", "Toggle", "FSM state", "FSM arc"), CODE_FIELDS)),
    "ja": dict(zip(("ビルド", "範囲", "ソース", "行", "分岐", "式", "トグル", "FSM 状態", "FSM 遷移"), CODE_FIELDS)),
}
EXCLUSION_HEADINGS = {
    "en": dict(zip(("Build", "Kind", "Point", "Reason", "Evidence", "Approved by"), EXCLUSION_FIELDS)),
    "ja": dict(zip(("ビルド", "種類", "ポイント", "理由", "証跡", "承認者"), EXCLUSION_FIELDS)),
}
SHEETS = ("plan", "builds", "defaults", "about", "coverage", "exclusions")
PLAN_SHEET_FIELDS = set(ITEM_FIELDS) | {key for key in TEST_FIELDS if key not in TABLE_FIELDS}


def heading_field(heading, headings, fields):
    """The field that a heading names: an English or Japanese heading, or a field's own name."""
    heading = " ".join(str(heading).split())
    for language in ("en", "ja"):
        for text, field in headings[language].items():
            if heading == text or (language == "en" and heading.lower() == text.lower()):
                return field
    return heading if heading in fields else None


MAPPING_KEYS = {"sheet", "header_row", "columns", "sheets"}


def read_mapping(data):
    """A mapping from its TOML table or from the rows of a sheet "mapping": a dict, or ValueError."""
    if "mapping" in data and isinstance(data["mapping"], dict):
        data = data["mapping"]
    unknown = sorted(set(data) - MAPPING_KEYS)
    if unknown:
        raise ValueError(f"the mapping does not know {', '.join(unknown)}")
    mapping = {"sheet": v.text(data.get("sheet", "plan")),
               "header_row": v.whole(data.get("header_row", 1), 1),
               "columns": {}, "sheets": {}}
    for field, heading in dict(data.get("columns", {})).items():
        if field not in PLAN_SHEET_FIELDS:
            raise ValueError(f"the mapping names the column of {field!r}, which is not a field of the sheet plan")
        mapping["columns"][field] = v.text(heading)
    for sheet, name in dict(data.get("sheets", {})).items():
        if sheet not in ("builds", "defaults", "about", "coverage", "exclusions"):
            raise ValueError(f"the mapping names the sheet {sheet!r}; it may name builds, defaults and about")
        mapping["sheets"][sheet] = v.text(name)
    return mapping


def mapping_from_rows(rows):
    """A mapping's TOML-like table from the Field and Value rows of a sheet "mapping"."""
    data = {}
    for field, value in rows:
        target = data
        parts = str(field).split(".")
        for part in parts[:-1]:
            target = target.setdefault(part, {})
        target[parts[-1]] = value
    return data
