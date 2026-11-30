# Proposal for M1a: reading a plan

[日本語](m1a-proposal.ja.md) · [Design plan](../PLAN.md#milestones) · [Verification plan](../PLAN.md#verification-plan) · [Open points for the proposals](../PLAN.md#open-points-for-the-proposals)

The English text is the original. Proposed on 2026-12-01. On 2026-12-01 the maintainer approved every recommendation of this note, the items of "Approvals this proposal needs" among them. It fixes the names and forms that the plan leaves as drafts for M1a, and decides the six open points of M1a.

## Purpose

M1a reads a plan into one model, from a workbook, CSV, TOML or JSON, checks it, and writes what it understood as JSON. It also reads the configuration files. Running comes with M1b. The plan's milestone table asks for this:

| Milestone | Content | Exit criteria |
| --- | --- | --- |
| M1a · Plan | Read Excel workbooks with openpyxl, through mappings with the generic layout as the built-in one, and TOML, JSON and CSV, into one model. Apply the rules for reading cells. Read each test's parameters and its settings files by kind. Expand seeds and support `plan validate` and `plan export --json`. Read the configuration file of the project and the personal one. | Test every error and warning of "Checking a plan", the workbook ones included, on workbooks saved by Excel as well as by openpyxl. A company layout read through a mapping gives the same plan as the generic layout. The plan written by `make_plan.py` passes validation. A personal configuration file overrides the project's, an argument overrides both, and an unknown key is an error, as is the name of a path that the configuration does not define. |

## What M1a adds

| Path | Content |
| --- | --- |
| `src/kirimasim_regress/plan/model.py` | The model of a plan, its normalized form and its digest |
| `src/kirimasim_regress/plan/values.py` | The readers of values: names, seeds, time limits, lists, braces |
| `src/kirimasim_regress/plan/read.py` | The readers of TOML, JSON, CSV and workbooks, through a layout |
| `src/kirimasim_regress/plan/layout.py` | The generic layout, its English and Japanese headings, and mappings |
| `src/kirimasim_regress/plan/check.py` | The errors and warnings, each with the place it was found |
| `src/kirimasim_regress/config.py` | The configuration files and the settings in effect |
| `src/kirimasim_regress/cli.py` | `plan validate` and `plan export --json` |
| `tests/` | One test or more for each error and warning, and for each rule below |

## The model of a plan

A plan has five parts. In TOML they are tables; in a workbook they are sheets. The JSON that `plan export --json` writes has the schema name `kirimasim-regress.plan/1`.

| Part | TOML | Sheet | Keys |
| --- | --- | --- | --- |
| The plan | `[plan]` | `about` | `name` (needed); `source`, a table of text, numbers and true or false that says where a generated plan came from |
| Defaults | `[defaults]` | `defaults` | Any key of a test but `name`, `build` and `script`; `first_seed`; in a workbook, `param_columns` and `input_columns` |
| Builds | `[[build]]` | `builds` | `name`, `simulator` (both needed), `files`, `top`, `options` |
| Items | `[[item]]` | `plan` | `id` (needed), `title`, `priority`, `refs`, `owner`, `notes`, `coverage` |
| Tests | `[[item.test]]` | `plan` | `name` (needed), `build` or `script`, `args`, `inputs`, `params`, `seeds`, `timeout`, `pass.exit_codes`, `pass.require`, `pass.forbid`, `tags`, `cpus`, `skip`, `known_issue`, and the fields of runner scripts |

- The fields of runner scripts are those of the plan: `out_arg`, `timeout_arg`, `command_timeout`, `junit`, `junit_skipped`, `seed_arg`, `input_arg`, `input_copy`, `param_arg`, `env`, `path`, `cwd` and `interpreter`.
- `coverage` is read and kept as it is written. It is checked from M3.
- A test takes each key that it does not set from the defaults. `params` and `env` are merged key by key; the test's value of a key wins.
- `make_plan.py` writes `profile` and `seed` under `[plan]` today. They move into `[plan.source]`, as they say how the plan was generated.

The values:

| Value | Form | Rule |
| --- | --- | --- |
| Names of tests and builds | Text | Letters, digits, `_`, `-` and `.`, not starting with `.` or `-`, at most 100 characters. Two names that differ only in case are the same name |
| Item IDs | Text | One line, at most 100 characters. Two IDs that differ only in case are the same ID |
| Tags | Text | Letters, digits, `_`, `-` and `.` |
| Time limits | Text | A whole number greater than 0 and `s`, `m` or `h`: `90s`, `10m`, `2h` |
| Priority, `cpus`, `first_seed` | Whole number | Priority and `cpus` 1 or more; `first_seed` 0 or more |
| Exit codes | Whole numbers | 0 to 255 |
| Patterns | Text | Regular expressions of Python's `re` |
| Parameters | Text, number, or true or false | As written |

## Seeds

This decides the open point on a list of one seed.

- A count is a whole number of 1 or more. A list is written in brackets: `[17]`, `[4; 9]`. In a cell, the values of a list are separated by `;` or line breaks, as in other cells. In TOML and JSON, a count is an integer and a list an array.
- A list may not be empty, and may not hold a seed twice.
- A seed is a whole number from 0 to 4294967295. An adapter may accept fewer and says so from M1c.
- A count of N gives the seeds `first_seed` to `first_seed + N - 1`. `--random-seeds` comes with M1b.

| Cell | Read as |
| --- | --- |
| `20` | 20 seeds, from `first_seed` |
| `[17]` | The one seed 17 |
| `[4; 9]` | The seeds 4 and 9 |
| `[4; 4]` | Error: a seed written twice |
| `4; 9` | Error: a list needs brackets |

## Names in braces

This decides the open point on braces.

- `{name}` is a name in braces, where the name is lower-case letters, digits and `_`, starting with a letter or `_`.
- In `input_arg`, `param_arg`, `seed_arg` and `input_copy`, the tool fills `{name}`, `{value}`, `{path}` and `{seed}`. These four names are reserved: the configuration file may not give a path one of them.
- Every other name is a named path of the configuration file. It may stand in `args`, in `files` and `options` of a build, in `env`, `path`, `cwd`, `interpreter`, and in the paths of `inputs`.
- `{{` is a brace `{` itself, and `}}` is `}`. Any other brace that does not make a name is an error, so that `{a,b}` is written `{{a,b}}`.
- The Args cell is split first, with the quoting of a POSIX shell, and the names are filled after that. So a name inside quotes is filled too: `'{uvm_home}'`, as `make_plan.py` writes it, gives the path.
- A name that the configuration does not define is an error, when the configuration is read.

## Parameters and settings files in a workbook

A column of a workbook is a parameter or a kind of settings file only when the plan says so, as a column the tool does not know is otherwise a warning.

- The sheet `defaults` lists them: the field `param_columns` with the headings of the parameter columns, and `input_columns` with those of the settings files, each separated by `;`.
- A value in such a column is that test's value. An empty cell means that the test has none of its own, and the default holds.
- A default for every test is a row of `defaults` with a dotted field: `params.UVM_VERBOSITY` with the value `UVM_LOW`. In TOML it is `[defaults] params = { UVM_VERBOSITY = "UVM_LOW" }`.
- In TOML and JSON a test writes `params` and `inputs` as tables, and nothing is declared.

| Field of `defaults` | Value |
| --- | --- |
| `param_columns` | `MODE; BAUD` |
| `input_columns` | `REGFILE` |
| `param_arg` | `+{name}={value}` |
| `input_arg` | `+{name}={path}` |

## Reading a workbook

- The sheets are `plan`, `builds`, `defaults` and `about`. Other sheets are not read, and no warning names them, as a team's workbook often has a cover sheet or a history.
- The first row of a sheet is its headings. A heading is the column's name in English or in Japanese, as the two tables of the plan give them, or the field's own name, such as `out_arg`. English headings are matched without regard to case.
- The sheet `builds` has the headings Name, Simulator, Files, Top and Options (名前, シミュレータ, ファイル, トップ, オプション). The sheets `defaults` and `about` have Field and Value (フィールド and 値).
- The rules for reading cells are those of the plan: a formula is read as its stored value, and one without a stored value is an error; a date or a time is an error; a whole number stored as a number is read as that number; hidden rows and sheets are read; white space at the ends is removed. The tool opens the workbook twice with openpyxl, once for the stored values and once to see which cells hold formulas.
- A merged cell gives its value to its first cell only, so the rows below read as the same item, as the plan intends.
- This decides the open point on full-width characters: full-width digits or separators in a cell that must hold a number, a list or a name are an error that names them. The tool does not read them as their half-width forms.

## A workbook in a team's own layout

A mapping says which sheet, which heading row and which columns hold the fields. It is a TOML file given with `--map`, or a sheet `mapping` of the workbook with the rows Field and Value. A file given with `--map` replaces the sheet.

```toml
[mapping]
sheet = "検証項目"
header_row = 3

[mapping.columns]
id = "項目番号"
title = "検証内容"
name = "テスト名"
script = "実行スクリプト"
args = "引数"
seeds = "シード"

[mapping.sheets]
builds = "ビルド"
defaults = "既定値"
```

- In the sheet `mapping`, each key is a dotted field: `sheet`, `header_row`, `columns.id`, `sheets.builds`.
- The generic layout is the built-in mapping. A field that a mapping does not name is read from the column with its generic heading, if there is one.
- A column that neither the mapping nor the generic layout names is a warning, and it is kept for the report of M2.

## CSV

- A CSV plan is the file `plan.csv`, with `builds.csv`, `defaults.csv` and `about.csv` beside it when they are needed. Their headings are those of the sheets.
- The files are read as UTF-8, with or without a byte-order mark. `--encoding` names another, such as `cp932`. A file that does not decode is an error that names the option.
- Every cell is text, and is read by the same rules as a text cell of a workbook.

## The configuration files

This decides the open point on where they are and what their paths are relative to.

| File | Where | Committed |
| --- | --- | --- |
| The project's | `kirimasim-regress.toml`, in the directory of the plan or the nearest parent of it, up to the top of the git work tree that holds the plan | Yes |
| The personal one | The file that `KIRIMASIM_REGRESS_CONFIG` names, or else `~/.config/kirimasim-regress/config.toml` | No |
| An argument | `--config <file>` replaces the personal file | No |

- An argument overrides the personal file, which overrides the project's, which overrides the documented defaults. `KIRIMASIM_REGRESS_CONFIG` is the one environment variable that the tool reads of its own.
- A relative path in a configuration file is relative to the directory of that file. A command without a `/` is looked up in `PATH`.
- The keys of M1a: `[simulator.<name>] command`; `[run] jobs` and `grace`; `[plan] mapping`; `[paths]` with one name for each path. Later milestones add theirs. Any other key is an error.
- `plan validate --settings` prints the settings in effect, each with the file and key it came from, or "default". `run --list` adds the jobs in M1b.

## Checking a plan

`plan validate` reads the plan and the configuration and prints each problem on its own line:

```text
plan.xlsx:plan!F12: error: seeds: "4; 9" needs brackets for a list: [4; 9]
plan.toml:42: error: item FIFO-001, test fifo_order: seeds: 4 is written twice
plan.json:$.item[2].test[0]: warning: the test has no time limit
plan.xlsx: 139 items, 166 tests, 166 runs; 0 errors, 1 warning
```

- A cell is named by its sheet and address. A TOML file is named by the line of the table that holds the problem. A JSON file has no lines that the standard library gives, so its place is a path in the document.
- The exit code is 0 without an error, warnings or not, and 2 with one, as for an invalid plan in "Regression exit codes".

The errors are those of the plan and those that the decisions above add:

- an item ID or a test or build name used twice, also when they differ only in case; a name with a character it may not have;
- a test with neither Build nor Script, or both, or a Build that the plan does not define;
- a pattern, time limit, seed, exit code, number or list that cannot be read, or that is out of its range;
- a list of seeds without brackets, an empty list, or a seed written twice;
- a brace that does not make a name, a reserved name used for a path, or a named path that the configuration does not define;
- a value of an item that differs between its rows;
- a formula without a stored value, a date or time cell, full-width digits or separators where a number, list or name is needed;
- a column named in `param_columns` or `input_columns` that the sheet does not have;
- a CSV file that does not decode, a mapping that names a sheet or heading that the workbook does not have.

The warnings are those of the plan, and three more:

- a test with no time limit; an item with no test; a test with parameters or settings files and no rule to pass them; a column or key that the tool does not know;
- a settings file that does not exist yet, as a step before the regression may make it (M1b records the test as error if it is still missing when the run starts);
- a test with both `skip` and `known_issue`, as `skip` wins;
- a key that the plan reads only from a later milestone, such as `coverage`.

`cpus` above `-j` cannot be seen here, as `-j` belongs to the run: M1b makes it an error before any job starts.

## The JSON of a plan and its digest

- `plan export <plan> --json` writes the plan in its normalized form, to standard output or to `--out <file>`. Keys stand in a fixed order, text is in NFC and line breaks are LF, and the same plan gives the same bytes. Defaults are not applied and seeds are not expanded, so that the JSON reads back as the same plan.
- The digest of a plan is the SHA-256 of those bytes. `regression.json` (M1b) and the header of the TOML copy (M1d) use it.

## The example generator

- `profile` and `seed` move from `[plan]` to `[plan.source]`, and from the rows `profile` and `seed` of the sheet `about` to `source.profile` and `source.seed`.
- The plans that it writes pass `plan validate`, with no error and no warning, in all three sets, in every form.

## Exit criteria

- Every error and warning of "Checking a plan" has a test, in each form where it can occur.
- The workbook tests run on workbooks written by openpyxl. Workbooks saved by Excel are used as well once the maintainer gives them (see "Not confirmed").
- A workbook in a company layout, read through a mapping file and through a mapping sheet, gives the same JSON as the same plan in the generic layout, with English and with Japanese headings, and as its CSV, TOML and JSON forms.
- The plans of `make_plan.py` for the corpus at `2a9aa2f` pass `plan validate` in every form.
- A personal configuration file overrides the project's, an argument overrides both, an unknown key is an error, and so is a named path that the configuration does not define.
- `tools/local_ci.py` passes.

## What changes in the plan after approval

- "Seeds", "Settings files of a test", "Parameters of a test", "Excel layout", "Checking a plan" and "Settings of an environment" take the forms above and lose "draft" where this note fixes a name.
- The six M1a points of "Open points for the proposals" record their decisions.
- The M1a row links to this note.

## Approvals this proposal needs

1. The model and its keys, with `profile` and `seed` of the generator moved into `[plan.source]`.
2. Seeds: a list in brackets, no empty list and no seed twice, seeds from 0 to 4294967295.
3. Names: their characters, at most 100 characters, and no two that differ only in case.
4. Names in braces: the four reserved names, `{{` and `}}`, filled after the Args cell is split.
5. `param_columns` and `input_columns` in the sheet `defaults`, and dotted fields for defaults.
6. Full-width digits and separators as an error where a number, list or name is needed.
7. The mapping file and the sheet `mapping`.
8. The places of the configuration files, `KIRIMASIM_REGRESS_CONFIG`, `--config`, paths relative to their file, and the keys of M1a.
9. The commands `plan validate [--settings] [--map] [--encoding] [--config]` and `plan export --json [--out]`, the form of their output, and the exit code 2 for an invalid plan.
10. The digest as the SHA-256 of the JSON that `plan export --json` writes.

## Not confirmed

- Workbooks saved by Excel. This machine has no Excel that the tests can drive. The tests need, from the maintainer, a few workbooks saved by Excel: one in the generic layout, one with a formula, one with a date typed as `1-3`, one with merged item cells, and the two CSV forms of Excel. Until then, the rules about Excel rest on openpyxl and on the plan's earlier checks.
- How Excel writes full-width digits that a Japanese input method gives, and whether a team's workbooks hold them.
- Whether `~/.config` is the place that teams on macOS expect for a personal file. The tool does not read `XDG_CONFIG_HOME`, as the plan lets it read one environment variable of its own.

## Sources checked

On 2026-12-01: the plan's sections "Verification plan", "Seeds", "Settings files of a test", "Parameters of a test", "How the testbench receives them", "Checking a plan", "A plan without Excel", "Keeping an Excel plan under version control", "Settings of an environment" and "Command line"; `make_plan.py` and the plans it writes for the corpus at `2a9aa2f`; openpyxl 3.1.5.
