# kirimasim-regress plan

[日本語](PLAN.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

M0 to M8 are implemented. The maintainer approved the proposals of the milestones one by one. An approval of the plan as a whole is not recorded. The review record at the end lists the changes made since 2026-11-29. The [review of 2026-12-24](notes/review-2026-12-24.md) lists what is open.

[Inputs](#inputs) · [Running](#running) · [Judging](#judging) · [Coverage](#how-coverage-is-counted) · [Output files](#outputs-of-a-regression) · [Milestones](#milestones)

## Purpose

The tool reads a verification plan, runs its tests in parallel and maps each result back to a plan item. Reviewers can trace an item in the Markdown summary or the team's Excel report to the individual runs that determined its verdict.

![The tool reads a plan, passes commands and test arguments to external programs, and uses their output to judge each run and write results.jsonl, Markdown, JUnit and an Excel report.](images/regression-flow.svg)

A team uses the tool in a loop, from a change of the plan to a reviewed result.

![A loop of six steps: edit the plan, export and commit, CI checks and runs, results, share and review, act, and back to editing.](images/team-workflow.svg)

It is the tool side of phase P10 of [kirimasim](https://github.com/kurochan001/kirimasim). kirimasim's own P10 only makes its outputs stable for tools like this one ([P10 plan in kirimasim](https://github.com/kurochan001/kirimasim/blob/main/docs/notes/p10-regression-outputs-plan.md)); everything about plans, scheduling and reports lives here.

## Principles

1. Separate from simulators. A simulator is run as an external command, and only its documented outputs are read: exit codes, logs, coverage files, and kirimasim's result file. Nothing here changes how a simulator behaves, and the simulator knows nothing of this tool.
2. Simulator integration. A plan's `build` selects a built-in adapter, `kirimasim` or `icarus`. The adapter defines how to build and run and how to interpret the output. Use a [runner script](#tests-that-are-runner-scripts) for a project-specific integration. For example, runners start Verilator and this tool reads its coverage files. This repository accepts neither commercial simulator adapters nor their output.
3. The user's formats stay with the user. A company's report template and its verification plans are used where the user keeps them; this repository carries only generic examples.
4. Every result can be reproduced. Each run records its command line, seed, simulator and tool versions, start and end times, and a fingerprint of the design: kirimasim's design database fingerprint (kirimasim P8 M1b) when it is available, otherwise the SHA-256 of the input files.
5. Pass and fail follow written rules only. The plan states, for each test, which exit codes pass, which log patterns are required or forbidden, and which coverage goals apply. Defaults are documented; there are no hidden ones.
6. Nothing is counted as a pass that did not pass. A partial run, a skipped test, a known failure, a rerun and a missing result are each shown in the report as what they are, with their numbers apart from the passes.
7. A plan is code. Running a plan runs the commands it names, with the rights of the user, so a plan from someone else is read before it is run. The tool starts every command as a list of arguments, without a shell, so the text of a cell is never interpreted by a shell.

## Where it runs

- Python 3.12 or later, on Linux and macOS, the systems kirimasim supports. Project regressions run on Linux. Both systems run development checks, including unit tests and lint. Windows itself is not supported, but WSL2 is Linux and works: ending a job means ending its whole process group, which is written for POSIX, and the runners of the acceptance corpus need POSIX too.
- The tool is installed from this repository as a Python package and started as `kirimasim-regress` (the name was approved with M0). openpyxl, which reads and writes `.xlsx`, is a dependency that the tool needs from the start, as a team's plan is expected to be an Excel workbook. Reading a CSV, TOML or JSON plan, running it, and writing the results file, the Markdown summary and the JUnit file use the standard library.

## Inputs

### Verification plan

There is one plan schema and four ways to write it. All four are read into the same schema, and the tool can write the plan it read as JSON, so that a team can see exactly what was understood. The workbook is the form that teams are expected to use, and the plan's model is made for it first, in M1a. A team that does not use Excel can write its plan in TOML alone (see "A plan without Excel").

| Form | For | Read with |
| --- | --- | --- |
| Excel workbook (`.xlsx`) | The usual way to write and review a verification plan, as a table | openpyxl (required from M1a) |
| CSV (`.csv`) | The same table saved as CSV | The standard library (`csv`) |
| TOML (`.toml`) | Plans kept as text under version control, where differences are reviewed line by line | The standard library (`tomllib`, Python 3.12 and later) |
| JSON (`.json`) | Plans that tools generate, such as `examples/lsi-verification-handbook/make_plan.py` | The standard library (`json`) |

#### Excel layout

The generic layout has a sheet `plan` with one row per test:

| ID | Title | Priority | Test | Build | Args | Seeds | Timeout | Pass exit codes | Forbid | Coverage goals | Owner | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FIFO-001 | FIFO keeps order under back-pressure | 1 | fifo_order | fifo_tb | +N=1000 | 20 | 10m | 0 | ^ERROR; ^UVM_ERROR(?! :); ^UVM_FATAL(?! :) | fifo_cg 100% | | |
| | | | fifo_overflow | fifo_tb | +N=50 | 5 | 5m | 0 | ^ERROR | | | |

- A row with an empty ID belongs to the item above it, so that merged ID cells read as they look. The columns of an item (see the table below) are read from the item's first row; a different value in a later row of the same item is an error, not a silent choice.
- A cell that holds several values separates them with line breaks or `;`. A `;` inside a pattern is written `\;`: the cell is split only at a `;` that has no backslash before it, and `\;` in a regular expression means `;`.
- A sheet `builds` has one row per build: Name, Simulator, Files, Top, Options. Runner-script tests (below) use a Script column instead of Build.
- A sheet `defaults` has one row per default of the plan (Field, Value): the time limit, the pass rules, the first seed and the like. In TOML this is the table `[defaults]`. A default that the plan does not set is the one in the table below; there are no others.
- A sheet `about` has one row per field of the plan itself (Field, Value): its name and, for a generated plan, where it came from. In TOML this is the table `[plan]`.
- A CSV plan has one file for each sheet: `plan.csv`, with `builds.csv` and `defaults.csv` beside it when they are needed. The files are read as UTF-8, with or without a byte-order mark, which is what Excel's "CSV UTF-8" writes. Excel's plain "CSV" writes the system's own encoding (Shift_JIS on a Japanese Windows), so a file that is not valid UTF-8 is an error that names the option for another encoding; the tool does not guess.
- An existing plan in a company's own layout is read through a mapping file that names the sheet, the header row, and which column holds which field, by the header's text, so the plan need not be rearranged. The mapping can also be kept in a sheet of the workbook itself, so that each version of the workbook carries the mapping it was written for. Columns the tool does not know are kept and copied to the report, and the check of the plan names them, so that a misspelt heading is seen.

The columns of the generic layout, with their TOML keys. The table above shows the usual ones; the others are added when they are needed.

| Column | TOML key | Of | Meaning | When empty |
| --- | --- | --- | --- | --- |
| ID | `id` | Item | The item's name, unique in the plan | The row belongs to the item above |
| Title | `title` | Item | What is verified | Empty |
| Priority | `priority` | Item | A whole number. 1 is the highest and runs first | Starts after every item that has a priority |
| Refs | `refs` | Item | The requirements, or the places in the specification, that the item verifies | None |
| Uses | `uses` | Item | Test names defined under other items. Each selected seed runs once. [How to share a test](notes/shared-tests-proposal.md#example) | Only local definitions |
| Coverage goals | `coverage.goals` | Item | The goals of functional coverage of the item, from M3 (see "Coverage and random verification"). The goals of code coverage are not written per item but per scope of the design, in the sheet `coverage` | None |
| Owner, Notes | `owner`, `notes` | Item | Copied to the report | Empty |
| Test | `name` | Test | The test's name, unique in the plan. Letters, digits, `_`, `-` and `.` only, as it names the directory of the run | The item has no test, and is reported so |
| Build | `build` | Test | A row of the sheet `builds` | Needed unless Script is given |
| Script | `script` | Test | A runner script (see "Tests that are runner scripts") | Needed unless Build is given |
| Args | `args` | Test | The arguments of the run, split at white space with the quoting of a POSIX shell. Nothing is expanded but the names of paths from the configuration file, such as `{uvm_home}` | None |
| Settings files | `inputs` | Test | The files that the test reads, such as a register settings file, one column for each kind (see "Settings files of a test") | None |
| Parameters | `params` | Test | Named values of the test, such as a mode number, one column for each (see "Parameters of a test") | None |
| Seeds | `seeds` | Test | A count or a list (see "Seeds") | One run, with no seed passed |
| Timeout | `timeout` | Test | The limit for one run: a number with `s`, `m` or `h` (`90s`, `10m`, `2h`) | The plan's default. With none, there is no limit, and the check of the plan warns |
| Pass exit codes | `pass.exit_codes` | Test | The exit codes that pass | `0` |
| Error exit codes | `error_exit_codes` | Test | The exit codes with which a runner script says that it could not run the test | None |
| Build exit codes | `build_exit_codes` | Test | The exit codes with which a runner script says that the sources do not build | None |
| Require | `pass.require` | Test | Patterns that the log must have | None |
| Forbid | `pass.forbid` | Test | Patterns that the log must not have | None |
| Tags | `tags` | Test | Names for selecting tests, such as `smoke` or `nightly` | None |
| CPUs | `cpus` | Test | How many of the `-j` places one run takes | 1 |
| Skip | `skip` | Test | A reason. The test is not run, and the report shows the reason | The test is run |
| Known issue | `known_issue` | Test | The name or address of an issue. A failure of this test is reported as a known failure (see "Judging") | None |

The headings of the generic layout are the column names of this table. The Japanese headings in the table of the Japanese version of this plan (ID, 項目, 優先度 and so on) name the same columns, so a plan can be written with either.

The fields of runner scripts and of seeds (`out_arg`, `timeout_arg`, `command_timeout`, `junit`, `junit_skipped`, `seed_arg`, `input_arg`, `input_copy`, `param_arg`, `env`, `path`, `cwd`, `interpreter`) have columns of the same names, or stand in the sheet `defaults` when every test uses the same value, as the tests of the acceptance corpus do.

How the cells of a workbook are read:

- A formula is read as the value that the workbook stores for it, which is the value Excel computed when it last saved. A formula with no stored value is an error. A workbook written by a tool that does not compute formulas has none (checked with openpyxl 3.1.5).
- A whole number that Excel stores as a number is read as that number. A date or time cell is an error: Excel turns text such as `1-3` into a date as it is typed.
- Hidden rows, filtered rows and hidden sheets are read like any others. A test is switched off only by the Skip column, with a reason.
- White space at the start and the end of a cell is removed. Full-width forms of digits and of the separators are reported by the check of the plan; the tool does not guess at them.

The same item written in TOML:

```toml
[plan]
name = "example"

[[item]]
id = "FIFO-001"
title = "FIFO keeps order under back-pressure"
priority = 1

  [[item.test]]
  name = "fifo_order"
  build = "fifo_tb"          # a build entry below
  args = ["+N=1000"]
  seeds = 20                 # or a list of seeds
  timeout = "10m"
  pass.exit_codes = [0]
  pass.forbid = ['^ERROR', '^UVM_ERROR(?! :)', '^UVM_FATAL(?! :)']

  [[item.test]]
  name = "fifo_overflow"
  build = "fifo_tb"
  args = ["+N=50"]
  seeds = 5
  timeout = "5m"
  pass.exit_codes = [0]
  pass.forbid = ['^ERROR']

  [item.coverage]            # from M3
  goals = [{ group = "fifo_cg", percent = 100 }]

[[build]]
name = "fifo_tb"
simulator = "kirimasim"
files = ["-f", "fifo_tb.f"]
top = "tb"
```

The schema is versioned: `kirimasim-regress.plan/1`, fixed with M1a ([M1a proposal](notes/m1a-proposal.md)). A mapping is a TOML file given with `--map`, or a sheet `mapping` of the workbook.

#### Seeds

Each row shows the runs for one test. Here `defaults.first_seed` is 10.

| Plan setting | Ordinary run | With `--random-seeds` |
| --- | --- | --- |
| No `seeds` setting or default | Run once without passing a seed | Run once without passing a seed |
| `seeds = 3` | Run once each with 10, 11 and 12 | Run three times with derived seeds |
| `seeds = [4, 9]` | Run once each with 4 and 9 | Use the same 4 and 9 |

- A count of N uses `first` through `first + N - 1`. The plan sets `first` with `defaults.first_seed`. Its default is 1.
- For a count with `--random-seeds`, derive each seed from the master seed, the test name and the seed index. Set the master with `--master-seed` or draw it once at startup. Record the master seed in the regression record and the seeds used in the results and report. For the same master, test and index, the seed is the same at every `-j`. [Random verification](#random-verification)
- How a seed reaches the simulator belongs to the adapter. kirimasim takes `--seed=<n>` (kirimasim's CLI.md, section 2.2). For a simulator without such an option, and for a runner script, `seed_arg` names the argument that carries the seed, for example `seed_arg = "+seed={seed}"`, which the testbench reads.
- Each seed is one run. A test passes only when every one of its runs passes.
- In a cell, a list is written in brackets, `[17]` or `[4; 9]`, and a bare number is a count. A list holds no seed twice, and a seed is a whole number from 0 to 4294967295 (M1a).

#### Settings files of a test

Many tests read a file of their own, most often a register settings file. The plan names these files, so that they are reviewed with the plan and a result can be reproduced.

- A test lists its settings files by kind, for example `REGFILE` for register settings and `MEMFILE` for a memory image. In a workbook each kind has a column of its own. Paths are relative to the plan's root.
- The plan says how a file reaches the test, as testbenches differ. `input_arg` passes the path in an argument, for example `+REGFILE=<path>`. `input_copy` places a copy in the run's directory under a fixed name, for a testbench that reads a fixed file name. Without either, the tool only checks and records the file, and the test's own `args` carry the path. There is no hidden default.
- The test receives an absolute path, as it runs in a directory of its own. The results record the path relative to the plan's root, with its SHA-256. How the recorded command line writes the path is fixed in M1b.
- Before any job starts, a test whose settings file is missing is recorded as error without being started.
- Each attempt records the path and the SHA-256 of every settings file it used (principle 4). The same seed is the same experiment only with the same content of these files (see "Judging").
- The tool never changes a settings file. Each run works in its own directory.
- Making settings files from sheets of the workbook is not part of this plan. A runner script, or a step before the regression, can make them.

In a workbook, each kind of file is a column:

| ID | Test | Build | REGFILE |
| --- | --- | --- | --- |
| UART-003 | uart_loopback_mode3 | uart_tb | regs/uart_mode3.hex |
| | uart_loopback_mode5 | uart_tb | regs/uart_mode5.hex |

In TOML:

```toml
[defaults]
input_arg = "+{name}={path}"       # pass each file in an argument: +REGFILE=<path>
# or, for a testbench that reads a fixed file name in its run directory:
# input_copy = { REGFILE = "setting.hex" }

[[item]]
id = "UART-003"

  [[item.test]]
  name = "uart_loopback_mode3"
  build = "uart_tb"
  inputs = { REGFILE = "regs/uart_mode3.hex" }   # in a workbook, the column REGFILE
```

M1a fixed these names. In a workbook, the field `input_columns` of the sheet `defaults` lists the columns of settings files.

#### Parameters of a test

A test often takes a few values of its own as well, such as a mode number or a baud rate.

- A test lists its parameters by name. In a workbook each parameter has a column of its own, like each kind of settings file.
- `param_arg` says how a value reaches the test, for example `+{name}={value}`, which gives `+MODE=3`. Without it, the tool only records the values, and the test's own `args` carry them.
- A parameter in `defaults` applies to every test, and a test that names the same parameter replaces its value. An empty cell means that the test has no value of its own for that parameter.
- The values are written to the results of each attempt and stand in the report, so that a failure shows the values it ran with.
- A parameter that is fixed when the design is built is not one of these. Each such configuration is a build of its own.
- In a workbook, the field `param_columns` of the sheet `defaults` lists the parameter columns, and a default for every test is a dotted field such as `params.UVM_VERBOSITY` (M1a).

In a workbook:

| ID | Test | Build | MODE | BAUD | REGFILE |
| --- | --- | --- | --- | --- | --- |
| UART-003 | uart_loopback_mode3 | uart_tb | 3 | 115200 | regs/uart_mode3.hex |
| | uart_loopback_mode5 | uart_tb | 5 | 9600 | regs/uart_mode5.hex |

In TOML:

```toml
[defaults]
param_arg = "+{name}={value}"      # pass each value in an argument: +MODE=3
input_arg = "+{name}={path}"       # pass each file in an argument: +REGFILE=<path>

[[item]]
id = "UART-003"

  [[item.test]]
  name = "uart_loopback_mode3"
  build = "uart_tb"
  params = { MODE = 3, BAUD = 115200 }           # in a workbook, the columns MODE and BAUD
  inputs = { REGFILE = "regs/uart_mode3.hex" }   # in a workbook, the column REGFILE
```

#### How the testbench receives them

The testbench reads an argument with `$value$plusargs`, or opens the fixed name that `input_copy` gives. It should stop when a value that it needs is missing, so that a test never passes on a value that it was not given.

```systemverilog
string regfile;
int    mode;
initial begin
  if (!$value$plusargs("REGFILE=%s", regfile)) $fatal(1, "REGFILE is not given");
  if (!$value$plusargs("MODE=%d", mode))       $fatal(1, "MODE is not given");
  $readmemh(regfile, reg_init);
end
```

With `input_copy = { REGFILE = "setting.hex" }` the testbench needs no path: `$readmemh("setting.hex", reg_init);` reads the copy in the run's directory. A runner script takes the same values as its own arguments, for example with `input_arg = "--{name}={path}"`.

#### Checking a plan

`kirimasim-regress plan validate <plan>` (M1a) reads a plan in any of the four forms and reports every problem it finds, with the sheet and cell, or the line, where it is. `run` makes the same check before it starts anything.

Errors, which stop a run:

- an item ID or a test name used twice, or a test name with a character that cannot be in a directory's name;
- a test with neither Build nor Script, or with both, or with a Build that the plan does not define;
- a pattern that is not a valid regular expression, or a time limit, seed or exit code that cannot be read;
- a value of an item that differs between the rows of that item;
- a formula without a stored value, or a date cell;
- a list of seeds without brackets, an empty list, or a seed written twice;
- a brace that does not make a name, a reserved name used for a path, or a named path that the configuration does not define;
- full-width digits or separators where a number, a list or a name is needed.

Warnings, which do not stop a run:

- a test with no time limit, as a run that never ends would hold its place in the job pool for ever;
- an item with no test;
- a test with parameters or settings files, when the plan gives no rule to pass them;
- a column that the tool does not know;
- a settings file that does not exist yet;
- a test with both `skip` and `known_issue`;
- a key that is read only from a later milestone, such as `coverage`.

#### A plan without Excel

A team that does not use Excel can write its plan in TOML alone, by hand, in the form of the example above.

- The TOML file is then the plan itself, not a copy. It is edited by hand and reviewed in git like code, and its comments stay, as nothing generates the file again. `plan export` to a TOML copy, `plan check` and `plan dump`, which keep a workbook and its copy in step, are not needed; `plan export --xlsx` is used only when the team moves to Excel.
- The schema, the check by `plan validate`, the run and the outputs are the same as for a workbook. Builds and defaults are the tables `[[build]]` and `[defaults]`.
- Excel itself is not needed. openpyxl is still installed with the tool; from M2 it writes the Excel report of a TOML plan too, from the generic layout, beside the Markdown summary and the JUnit file.
- CSV and JSON can be used without Excel as well: CSV for a table exported from another tool, JSON for plans that tools generate. TOML is the form for a plan written by hand.

The two ways compared:

![With Excel, people edit plan.xlsx, plan export generates the TOML copy whose diff git shows, and plan check in CI keeps the two in step. plan export --xlsx writes a workbook back from the TOML when git cannot restore one. Without Excel, people edit plan.toml by hand. Either way, run reads one plan.](images/excel-toml.svg)

| | With Excel | TOML only |
| --- | --- | --- |
| The master | `plan.xlsx` | `plan.toml` |
| `plan.toml` | A copy that `plan export` generates; never edited | The plan itself, edited by hand |
| What people edit | The workbook, one person at a time | The TOML |
| What git reviews | The diff of the TOML copy; locally also `plan dump` | The diff of the TOML |
| Keeping files in step | `plan check` in CI; `run` warns about a stale copy | Nothing to keep in step |
| Notes and comments | In the workbook's Notes column; comments in the copy are lost | Comments in the TOML stay |
| Merging | No merge; a conflict is resolved in the workbook | Merged in git like code; `plan validate` checks the result |
| Making or restoring a workbook | Restore it from git; when git cannot, `plan export --xlsx` writes it again from the TOML copy, without its formatting | `plan export --xlsx` writes one when the team moves to Excel |
| Excel | Needed to edit the workbook, not to run | Not needed |
| Report, from M2 | A copy of the plan's workbook with result columns | A workbook in the generic layout |

### Keeping an Excel plan under version control

An Excel workbook can be committed to git, but git treats it as binary: `git diff` shows only that the file changed, and two people's edits cannot be merged. The tool therefore keeps a TOML copy beside the workbook. M1d fixed the commands below ([M1d proposal](notes/m1d-proposal.md)).

| File | Written by | Used for |
| --- | --- | --- |
| `plan.xlsx` | People | Editing and review; the master |
| `plan.toml` | The tool, from the workbook | Reviewing changes in git (on GitHub too) and checking in CI |
| JSON | The tool | Exchange between tools and large generated plans, when needed |

- `kirimasim-regress plan export plan.xlsx` writes `plan.toml`. Its first lines say it was generated, from which workbook, with the digest of the plan's content, and that it is not to be edited. Before each item it writes a comment with the item's ID and title, so that a change is easy to place in a diff. The Notes column of the workbook is written as `notes = "..."`. Output is deterministic: items in the workbook's row order, keys in a fixed order, values normalized, so that the same plan always gives the same bytes.
- The header holds the SHA-256 of the plan as normalized JSON. Saving the workbook can change the bytes while the plan stays the same. The earlier review observed updated timestamps in `docProps/core.xml` and the ZIP entries with openpyxl 3.1.5. Excel’s save behavior is not confirmed. Each regression also records the SHA-256 of the workbook file it read (see "Outputs of a regression").
- Both files are committed. Comments written by hand in `plan.toml` are lost the next time it is generated; notes that should last go in the workbook's Notes column.
- `kirimasim-regress plan check plan.xlsx plan.toml` fails when the TOML is not what the workbook gives now. CI runs it, so a stale copy cannot be merged. `run` makes the same check when it finds a TOML copy beside the workbook it is given, and warns when the copy is stale.
- `kirimasim-regress plan dump plan.xlsx` prints the plan one test per line, ordered by item ID, as items, tests, seeds and pass rules rather than cell positions. Set as git's text conversion for the plan workbooks (`plans/*.xlsx diff=kirimasim-plan` in `.gitattributes`, and `git config diff.kirimasim-plan.textconv "kirimasim-regress plan dump"`), it makes local `git diff` and `git log -p` show the plan's changes. This is a local git setting; GitHub shows the TOML's diff instead. General converters such as git-xlsx-textconv do the same at the level of cells.
- Two things about the text conversion, checked with git 2.43.0. When the conversion command fails, `git diff` stops with `fatal: unable to read files to diff` and shows nothing, so the pattern in `.gitattributes` names only the plan workbooks (`plans/*.xlsx` above, not `*.xlsx`), and not report workbooks or templates. And git gives the command a temporary copy of the committed version, in another directory, so a mapping file cannot be found beside it: the mapping is named in the command (`plan dump --map <file>`) or kept in the workbook.
- A broken or lost workbook is first restored from git. Both files are committed, so `git checkout <commit> -- plan.xlsx` brings back a committed version with its formatting, and a workbook that cannot be read fails `plan check` before it is merged.
- `kirimasim-regress plan export <plan> --xlsx <file>` writes a workbook in the generic layout from a TOML, JSON or CSV plan: for a workbook that git cannot restore, for a team that moves a TOML plan to Excel, and for a workbook made from a generated plan. The items, tests, builds, defaults, pass rules, seeds and the Notes column come back. Formatting, column widths, data validation, comments, other sheets, formulas (only their values come back) and a company's own layout do not. The new workbook becomes the master, and the TOML is generated again from it; edits made in the TOML are not carried back to a workbook this way. Writing into a team's own layout through its mapping is considered in M2, which fills templates.
- Workbooks cannot be merged: one person edits a plan at a time, and a conflict is resolved in the workbook, after which the TOML is generated again. The TOML is never merged by hand.
- A run reads either file and gets the same plan, which the check above ensures.
- A plan's workbook is small, so Git LFS is not needed.
- The lock files that Excel makes while a workbook is open (`~$plan.xlsx`) are listed in `.gitignore`.

### Tests that are runner scripts

Many verification repositories already have one runner script per test, which builds and runs its own simulations and writes a JUnit file. Such a test is written with `script` instead of `build`: the tool runs the script with `args`, gives it its own output directory through `out_arg`, then judges the exit code and the JUnit file.

To integrate an existing tool, first run both seeds of the [working example](../examples/runner-script/README.md). Then point `script` at your runner and supply the arguments it takes. A build test instead selects a built-in `simulator`. The `command` setting selects the executable for that name. It cannot register an adapter.

```toml
  [[item.test]]
  name = "local-apb-wait0"
  script = "examples/local-apb/run.py"
  args = ["--profile", "smoke", "--seed", "17", "--wait", "0"]
  out_arg = "--out"
  timeout_arg = "--timeout"
  junit = "junit.xml"
  pass.exit_codes = [0]
```

- Where it runs. A script's path is relative to the plan's root, which is `--root` on the command line, or else the directory of the plan file. The script is started in the root; `cwd` in the test names another directory. A script whose name ends in `.py` is run with the Python that runs the tool, or with the test's `interpreter`; any other script must be executable. The `run.py` files of the acceptance corpus are not executable, and that repository's runner starts them from its root.
- The output directory. The tool creates a directory for each attempt and writes its log there. It passes the path of a new `out` subdirectory through `out_arg`. The runner creates `out` itself. This also works on a rerun with runners that reject an existing directory.
- The environment. `env` sets variables and `path` puts directories at the front of `PATH`, for one test or in the plan's defaults. Nothing else of the environment is changed.
- JUnit. `junit` names the file, relative to the output directory. The test passes only when the file is there, holds at least one test case, and reports no failure and no error. A skipped case fails the test unless the test sets `junit_skipped = "allow"`. A file that is missing or cannot be read gives the class error, when the exit code passes.
- Exit codes. An exit code outside `pass.exit_codes` gives the class fail. A runner can tell more. A code of `error_exit_codes` gives the class error: a tool is missing, and nothing is known about the design. A code of `build_exit_codes` gives a fail with the reason "build". A code stands in only one of the three lists. [UVM triage proposal](notes/uvm-triage-proposal.md)
- The first error of the simulator. A runner that starts kirimasim can keep its result file as `out/result.json`. When the simulator ended with another code than 0, the tool saves its first error in the result row. It does not change the verdict. It shows in the summary and the Excel report beside the runner's own message, and `triage` uses it.
- Waveforms. `wave_arg` gives the arguments that a diagnostic rerun adds, such as `--wave` (M1b). A script without an effective argument is rerun unchanged. With `--wave-rerun`, both `run --list` and `run` warn on standard error before launch, once per selected runner test in plan order. Apply defaults, overrides and any saved replay selection first. Omit skipped tests and simulator adapters. See the [F8 checks](notes/wave-rerun-proposal.md#acceptance-record).
- What the tool sees. A runner script has one verdict per attempt based on its exit code and any declared evidence. With `measurements`, a runner can save named numeric values and have the plan judge limits. [Measurement format](notes/m7-measurements-proposal.md#recommended-interface) With `formal`, a runner can save the checks of a formal tool and have the plan judge them by rules. [Formal format](notes/m8-formal-proposal.md#recommended-interface)

Which simulator such a script uses is set by the environment the tool gives it: the commands found first on `PATH`. The corpus already runs kirimasim in this way. Its `tools/run_kirimasim_examples.py` puts a directory with commands named `iverilog` and `vvp`, which run kirimasim, at the front of `PATH` (`--tool-bin` of `tools/run_regression.py`). M1e uses that repository's commands as they are, written by `tools/kirimasim_shims.py` ([M1e proposal](notes/m1e-proposal.md)).

#### Job and command time limits

The tool enforces `timeout` for the whole job, including its descendants. If the plan sets `command_timeout`, pass its value in seconds using the runner's `timeout_arg`. In the corpus at `2a9aa2f`, the APB runner uses `--timeout` separately for tool probes, compilation and simulation. The reference scheduler enforces the whole-job limit with `--job-timeout`. [APB runner](https://github.com/kurochan001/lsi-verification-handbook/blob/2a9aa2f/examples/local-apb/run.py#L145-L179)

![Example with a 60-second job limit and a 30-second limit per command. A simulation starting at 35 seconds reaches the job deadline at 60, five seconds before its own deadline.](images/runner-timeouts.svg)

In this example, second 60 is when shutdown starts. The scheduler can reuse the slot once it has verified that the job's descendants have stopped. [Job shutdown](#running)

### Report template and mapping

A team can fill a copy of its own `.xlsx` template with a TOML map of schema `kirimasim-regress.report-map/1`. Each table names the sheet, first data cell, maximum row count and absolute column letters. The supported tables are `items`, `tests`, `failures` and `references`. The `summary` entries name individual cells. The writer checks the whole reserved range and reports occupied cells, merged cells, overlapping targets and insufficient space. The sample map lists fields and addresses to adapt. [Example template](../examples/report-template/README.md) · [M2 proposal](notes/m2-proposal.md#template-mapping)

### Settings of an environment

Settings come from three places, by what they are.

![The plan, a configuration file and arguments feed the run. Arguments override the personal configuration file, which overrides the project's. Each test gets its arguments, its seed and its settings file, in an argument or as a copy. regression.json records the settings in effect, and results.jsonl the SHA-256 of each settings file.](images/settings-places.svg)

| Kind of setting | Examples | Where it is given |
| --- | --- | --- |
| What to verify and how to judge it | Tests, arguments, parameters, seeds, time limits, pass rules, settings files, the variables a test needs | The plan |
| How this environment runs it | Which command a simulator's name means, the backend (the local pool or Slurm) and its options, the default `-j`, the grace period, where mappings and report templates are, named paths such as the UVM library | A configuration file |
| This run only | The selection of tests, `-j`, `--out`, how seeds are chosen | Arguments |

- The configuration file is TOML. A project keeps one under version control, and a person or a machine can have one more that is not committed. An argument overrides the personal file, which overrides the project's file.
- A plan names a simulator, as in `simulator = "kirimasim"`, and the configuration says which command that name means on this machine. So a plan holds no path of one machine and can be used in another environment.
- A key that the tool does not know is an error, so that a misspelt key is not ignored in silence.
- The settings that a run used, each with the place it came from, are written to `regression.json`, and `run --list` prints them. Nothing is a hidden default (principle 5), and a run can be repeated (principle 4).
- What a machine needs before a simulator runs, such as `module load` or a licence variable, is prepared in the shell that starts the tool, and the jobs inherit it. The tool starts no shell. Of its own, the tool reads at most one environment variable, which names the configuration file for CI. Secrets do not go in a committed file.
- A path that differs between machines, such as where the UVM library is, has a name in the configuration file. The plan refers to it by that name in braces, as in `{uvm_home}`, in a build's files and options, in a test's arguments, and in `env` and `path`. A name that the configuration does not define is an error before any job starts. Such a path is recorded as an absolute path, as the run used it. The names `root` and `out` are kept for the tool (see "Outputs of a regression").
- M1a fixed the files: `kirimasim-regress.toml` of the project, found from the plan's directory up to the top of its git work tree; the personal file that `KIRIMASIM_REGRESS_CONFIG` names, or else `~/.config/kirimasim-regress/config.toml`; and `--config`, which replaces the personal file. A relative path in a file is relative to that file. M1b added `[run] log_limit` and `[run] record_env`; the keys of a backend come with M5.

```toml
# kirimasim-regress.toml, committed with the project
[simulator.kirimasim]
command = "kirimasim"        # found in PATH; a path of one machine goes in the personal file

[run]
jobs = 8
grace = "10s"

[plan]
mapping = "plans/mapping.toml"

[paths]
uvm_home = "third_party/uvm"   # a plan writes {uvm_home}; a path of one machine goes in the personal file
```

## Running

- A local job pool runs up to `-j N` jobs at once; the default is the number of CPUs that the process may use. A test that uses several CPUs itself (a runner that builds in parallel, a simulator with threads) says so with `cpus` and takes that many of the N places. Each unique build runs once and is reused by its tests; a build is a job like any other. An adapter for a simulator that has no separate build step, as kirimasim's command line has none today (kirimasim's CLI.md, section 1), has an empty build, and each run starts from the sources. kirimasim can already save a verified design and run it many times (`--dump-sir=1` and `--load-sir=<file>`, CLI.md 2.3); its adapter does not use that.
- Before any job starts, the tool checks the plan (see "Checking a plan"), finds the command of each simulator and each script, and records the versions. A test whose command or settings file is missing is recorded as error without being started; the other tests still run. If the OS refuses to start a local job, its attempt records `error` with the command, the cause and a null exit code. Its log contains the cause. The job takes no places. A test waiting for that build inherits the error. See the [M1b launch checks](notes/m1b-proposal.md#local-launch-checks). `run --list` prints the settings in effect and the jobs with their commands, and runs nothing.
- Selecting. `--item`, `--test`, `--tag` and `--priority` choose a part of the plan. The summary then says at its top that the regression is partial, with the number of tests that were not selected, `regression.json` keeps this number, and the Excel report lists the tests as "not selected" (principle 6). The summary gives an item with no selected test the same word.
- Selecting a shared test. `--item` includes the tests that the selected item names in `uses`. Tags, priority and seeds come from the definition. Each item judges the attempts it received and its own coverage goals. `summary.md` lists omitted tests in shared plans. The workbook records each reference, its owner and its result in Shared tests.
- Order: higher-priority items first (1 is the highest); within a priority, the order of the plan. To start longer tests first by the times of earlier runs is an idea that is not implemented.
- Each job starts in its own session. The tool tracks its descendants from launch through shutdown, including children that start a new session during the grace period and outlive their parent. On a timeout, Ctrl-C or SIGTERM, send the simulator its graceful stop signal once (SIGINT for kirimasim, which then writes its result and exits with code 130 once its simulation has started; while it compiles, a SIGINT ends it as the system does by default, with no result file, as kirimasim's SCHEDULER_SPEC 16.2 says). After the configured grace period, kill the remaining processes of that job. Release its slots only after verifying that no member can still run or create a child. Record a timeout at the time limit. On an interrupt, stop launching jobs, write the results so far and mark the regression incomplete.
- When a build fails, it is recorded once, with its first error, and its tests are not started. When the sources are at fault, these tests are fail, with the build as the reason (M1c).
- A failed test can be run again with waveforms on. Within a regression, the scheduler assigns attempt numbers starting at 1 for each test and seed before launch. A waveform rerun gets the next number and its own log, runner output and result row. The report links both attempts and keeps the original failure even if the diagnostic rerun passes.
- Every run goes in its own directory with its log and result files; one results file (JSON Lines) per regression holds all of them. Later milestones read earlier regressions from these files. A build test runs in its own directory, with the paths of the plan resolved against the plan's root.
- Logs are kept for every run. Waveforms are written only by the diagnostic reruns of `--wave-rerun`, and by plans that ask for them. The tool removes no file of a run.
- Progress. While a regression runs, the tool prints its progress in the terminal: the runs finished out of all, the count of each class so far, the jobs running and the time elapsed. Each failure, error or timeout is printed as one line as soon as it is known, with its test, seed and attempt directory, so that it can be looked at before the regression ends. The lines are plain text, so a CI log keeps them; their exact form is decided in the M1b proposal.
- Time limits are limits of wall-clock time, so they depend on the load of the machine. A limit close to a test's usual time turns into timeouts at a high `-j`; the check of the plan cannot see this, and the report gives each run's time so that it can be seen.
- The local pool and the Linux Slurm backend share the regression coordinator. Select Slurm with `run --backend slurm` or set `run.backend = "slurm"`. The submitter and workers need the same source and tool paths, plus a shared writable regression directory. Configure the optional partition, memory in MiB, licence request, compute timeout and queue timeout under `[slurm]`. Slurm array mappings and worker results are saved with the regression. [Slurm backend](notes/m5b-slurm-backend-proposal.md)

The steps that end a job, in order:

![Five steps end a job: the time limit or an interrupt, one stop signal, the grace period, killing what is left, and checking that nothing remains before the slots are freed.](images/job-shutdown.svg)

## Judging

- Each run is classified as pass, fail, error (the simulator or the tool failed, not the design), timeout, or not run. Each result also carries a reason: for fail, whether the build, the run or a pass rule failed, or the run met an unsupported construct or a resource limit; for not run, whether the test was skipped or was cut off by an interrupt.
- A run passes when its exit code is one of the plan's, every `require` pattern is found, no `forbid` pattern is found and, for a runner script, its JUnit file passes. Patterns are regular expressions of Python's `re`, searched in each line of the run's log, so `^` is the start of a line. The log is standard output and standard error together, unless the rule names one of them.
- A note on UVM. The summary that UVM prints at the end has the lines `UVM_ERROR :    0` and `UVM_FATAL :    0`, so a pattern of only `UVM_FATAL` fails every UVM test. The patterns of the example, `^UVM_ERROR(?! :)` and `^UVM_FATAL(?! :)`, find the messages and leave the summary out. This was checked in the source of the UVM library (`uvm_report_server.svh` writes the counts as `%s :%5d`, and a message as the severity, a space, and the file or `@`).
- The adapter targets the latest main of kirimasim, and works with the release 0.7.1. It requests `--result=<file>` and uses the `kirimasim.result/1` record and the process outcome to apply the table below. The result file and `--fail-on-error` were verified at `5e41c1d1`, the latest main on 2026-11-29. If a requested result file is missing or unreadable, classify the run as error, preserving any timeout or interruption already recorded by the scheduler. [kirimasim CLI specification](https://github.com/kurochan001/kirimasim/blob/5e41c1d1/docs/spec/CLI.md)
- A kirimasim without P10 M1 is not supported. That includes the 0.3.0 release (`f0abaff`, 2026-11-27), which has neither `--result` nor `--fail-on-error`, and the `6b45c57` of the reference CI run (see "Acceptance corpus"). Before starting any job, the tool checks that the kirimasim it found has these options; if not, it records the tests that use it as errors without starting them. The version number cannot tell them apart, as `5e41c1d1` still has the project version 0.3.0. M1c checks with a probe: `kirimasim --fail-on-error --result=<file> parse <empty module>` exits with 0 and writes the file only with P10 M1 ([M1c proposal](notes/m1c-proposal.md)).
- The first failure message, with its simulation time and source position when the simulator gives them, goes into the report. For a run that fails on a forbidden pattern, it is the first line that matches one. For a runner exit-code failure, `first_error_pattern` can select the first matching nonempty log line. Without a match it is the failure in the JUnit file, or the last nonempty log line when there is no such file. [Runner error selection](notes/m1e-runner-error-proposal.md)
- The same seed giving different results in two regressions is reported separately, as it points to a bug in the design, the testbench or the simulator. This holds only between runs with the same plan, the same fingerprint of the design, the same simulator version and the same content of the settings files; without them, the same number is not the same stimulus. A rerun with waveforms that does not fail as the first run did is reported in the same way.
- Known failures. A test that names a `known_issue` and fails is reported as a known failure, with the issue, and is counted apart from new failures. From M1c, `known_error` names the first error of the known failure: a fail whose first error does not match it, or a run of another class, is a new failure. It is never counted as a pass. When such a test passes, the report says that the known issue no longer shows, so that the entry is taken out of the plan.

For same-seed comparisons, direct builds can list all effective source files and their dependencies in `design_inputs` (Design inputs in Excel or CSV). The tool saves a fingerprint when the declared files have the same contents before and after the regression. Runner tests can set `experiment = "experiment.json"` (Experiment evidence in Excel or CSV), relative to the attempt's `out/`. The runner writes an object with `schema = "kirimasim-regress.experiment/1"`, a lowercase SHA-256 `design_fingerprint` for the complete design inputs, and the actual `simulator` and `simulator_version`. Unavailable evidence is reported without changing the attempt verdict. [Experiment identity](notes/m4-identity-proposal.md)

The figure shows how a run is classified and how an item takes its verdict from its runs.

![Four questions classify a run as not run, timeout, error, fail or pass. An item takes the first of fail, error, timeout and not run among its runs, fails on an unmet required coverage goal, and otherwise passes.](images/verdict-flow.svg)

For each verification item, read the conditions from top to bottom. Individual runs keep their own verdicts.

| Condition | Item verdict |
| --- | --- |
| The item has tests, and none is selected | Not selected |
| The item has no test | Not run |
| At least one selected run did not pass | Use the first class present in the sequence fail → error → timeout → not run |
| All selected runs passed, but a required coverage goal was missed or unmeasured (from M3) | Fail with reason `coverage_goal_unmet`. Report the goal, its target and the measured value or “not measured” |
| All selected runs passed and every required goal was met | Pass |

![FIFO-001 with three selected seeds. Seeds 1 and 3 pass, seed 2 times out, so the item is reported as a timeout.](images/seed-verdict.svg)

The classes of the kirimasim adapter. The names of stages and of kinds of the first error are those of the result file. M1c fixed it, with the refinements of the M1c proposal: an elaboration that ends at a limit is fail with the reason "limit", and the first error comes from the result file. The Icarus Verilog adapter fails a run on a line that starts with `ERROR:` or `FATAL:`, as `$error` leaves the exit code of `vvp` 0.

| kirimasim exit code (CLI.md, section 5) | Class | Notes |
| --- | --- | --- |
| 0 | Pass, when the pass rules hold | `$finish`, no events left, `$stop`; also a time limit with `--max-time-ok` |
| 1 | Fail | `$fatal`; one or more `$error` with `--fail-on-error`, which the adapter passes unless the build sets `fail_on_error = false` (kirimasim's own default is off); `$stop` with `--stop=error` |
| 2 | By `stage` and the outcome reported for that stage | Stage `elaboration`, an error in the sources: fail, with the reason "build". Stage `elaboration` also ends at slang's limits on elaboration and at `--error-limit` (CLI.md 2.1), which are limits and not faults of the design; the adapter gives them the reason "limit". Stage `lowering` with the kind `unsupported`: fail, with the reason "unsupported", as it is a limit of the simulator and not a fault of the design. A design run-time error in stage `simulation` gives fail. `end.reason` is `error` even when `first_error` records an earlier `$error`. Stages `command_line`, `vpi_load`, `sir_load` and `native_build`: error, as the plan, the adapter or the machine is at fault and nothing is known about the design. An unusable result directory gives code 2 before simulation. If writing the result fails at the end, code 0 becomes 2 and an existing nonzero code is preserved |
| 3 | Error | An internal error of kirimasim |
| 4 | Timeout | `--max-time` or `--max-wall-time` reached |
| 5 | Timeout | Time did not advance (reason zero_time_limit) |
| 6 | Fail, with the reason "resource limit" | A limit on resources reached, or memory ran out, also while compiling or at stage `vpi_load` (CLI.md 2.7 and 2.8). Whether the design or the limit is at fault is for a person to decide |
| 130 | Timeout when the tool sent the signal at the run's time limit; otherwise not run (interrupted) | The first SIGINT once the simulation has started. kirimasim still writes the result file. A SIGINT while it compiles gives no code 130 and no result file (next row) |
| Ended by a signal, or requested result file missing or unreadable | Timeout if stopped at the deadline. Not run (interrupted) if stopped by a regression interrupt. Otherwise error | Use the recorded stop reason and process outcome |

### UVM tests

UVM tests need rules of their own, because UVM ends a simulation with `$finish` also after `UVM_FATAL` or too many errors: its `die` prints the summary and calls `$finish` (uvm-core at `78c0654`). So the exit code is the same for a test that passes and one that fails, and the log decides.

- Pass rules. Forbid the message lines of `UVM_ERROR` and `UVM_FATAL`, and require the line of the summary, so that a run that ended before UVM finished does not pass. A test that checks something should also require a line of its own, as any random test does (see "Random verification").
- The test. One build runs many tests, chosen with `+UVM_TESTNAME`. The name is a parameter with a column of its own (see "Parameters of a test").
- Arguments of every test. A parameter in `defaults`, such as `UVM_VERBOSITY`, is passed to every test.
- The library. Where the UVM library is differs between machines, so the plan writes `{uvm_home}` and the configuration file says where that is (see "Settings of an environment").
- The first error. UVM writes its messages to the log, so the first error of a failing run is the first line that matches a forbidden pattern. That line carries the file, the line number and the time.
- Simulators. kirimasim runs UVM since 0.5.0, and Icarus Verilog does not. With kirimasim 0.7.1, a build with the option `--uvm-dpi`, the include directory `+incdir+{uvm_home}/src` and the file `{uvm_home}/src/uvm_pkg.sv` ran a small UVM test through the adapter on 2026-12-24. The adapter compiles for each run. A larger environment is a runner-script test that builds once, as in [kirimasim-uvm-template](UVM_TEMPLATE.md); the UVM examples of the corpus use Verilator in that way (see "An additional check with UVM").

```toml
[defaults]
param_arg = "+{name}={value}"
params = { UVM_VERBOSITY = "UVM_LOW" }                  # for every test
pass.exit_codes = [0]
pass.require = ['^--- UVM Report Summary ---']          # UVM reached its end
pass.forbid = ['^UVM_ERROR(?! :)', '^UVM_FATAL(?! :)']  # messages, not the lines of the summary

[[build]]
name = "uart_uvm"
simulator = "verilator"
files = ["+incdir+{uvm_home}/src", "{uvm_home}/src/uvm_pkg.sv", "-f", "uart_uvm.f"]
top = "tb"

[[item]]
id = "UART-010"

  [[item.test]]
  name = "uart_smoke"
  build = "uart_uvm"
  params = { UVM_TESTNAME = "uart_smoke_test" }
  seeds = 5
```

The example is an illustration.

### Analog simulations with SPICE

No adapter of this tool runs SPICE, and kirimasim does not simulate analog circuits: its README puts analog and mixed-signal simulation outside its language targets. A SPICE simulation enters a regression as a runner-script test. The script runs the simulator, compares what it measured with what it expects, and writes an exit code and a JUnit file, which the tool judges as for any runner script (see "Tests that are runner scripts").

- Corners. A corner of process, temperature and supply is a test with parameters of its own (see "Parameters of a test"), which `param_arg` passes to the script.
- Netlists and models. The netlist and the model cards that a test reads are its settings files (see "Settings files of a test"). Each attempt records their SHA-256, so that a changed model is not taken for the same test.
- Monte Carlo. The seed of a Monte Carlo run reaches the script through `seed_arg`, as for any random test.
- Analyses that do not end. A transient analysis that does not converge, or does not end, meets the test's `timeout`, and the tool ends it with every process it started.
- The simulator. A SPICE simulator is found on `PATH`, like any command of a runner script. Commercial SPICE simulators are not run in this repository (principle 2); a team runs them through its own scripts.

M7 can save and independently judge measured values. Declare `measurements` on a runner test and write a versioned JSON manifest under the attempt's `out/`. The plan can specify an inclusive lower or upper bound, or a target with an absolute tolerance. The feature applies to any runner that writes the manifest. [Measurement format and ngspice acceptance](notes/m7-measurements-proposal.md)

- A completed runner's own verdict takes precedence. For an otherwise passing attempt, a value outside its limits is a failure. Missing or invalid evidence, including a unit that differs from the plan, gives an error.
- The report records original decimal strings and units in the Measurements sheet with the item, test, seed, attempt and each rule's status.
- Coverage. The three kinds of coverage of this plan are those of digital designs.
- Waveforms. Whether Surfer reads the output files of SPICE simulators is not confirmed, so `view` is not promised for them.
- Mixed-signal simulation in one simulator. The corpus couples RTL and SPICE inside its runners, and the tool runs those runners like any other.

The corpus has seven examples that run ngspice. `local-spice-regression` judges an RC filter, the delay of an inverter and a ring oscillator by their measured values against formulas and recorded ranges, over corners and Monte Carlo runs; the other six couple ngspice with Icarus Verilog or Verilator. `make_plan.py --examples spice` writes their plan. They are not part of the acceptance of M1.

### Formal verification

The tool proves nothing itself. Open-source formal tools, SBY for properties and EQY for equivalence, run inside runner scripts, and the tool judges and reports what they found (M8). The corpus's equivalence examples run on SBY. [M8 formal proposal](notes/m8-formal-proposal.md)

Declare `formal` on a runner test and write a versioned JSON manifest, `kirimasim-regress.formal/1`, under the attempt's `out/`. Each check of the manifest has a name, a kind (`assert`, `cover` or `equivalence`), a mode (`prove`, `bmc`, `cover` or `equivalence`), a status and, where it has them, a depth, an engine, a time, a trace and a command that replays the trace. A rule names a check and the statuses that it accepts.

- Statuses. `proven`, `bounded` (no violation up to the depth), `violated`, `reached`, `unreached` (not reached within the depth), `unknown`, `timeout` and `error`. The runner maps its tool's result to them.
- Bounded results. A rule accepts `bounded` or `unreached` only with `min_depth`, and only when the check's depth is at least that. Without them, a rule accepts what it names, such as a proof.
- Partial results. `unknown`, `timeout` and `error` never satisfy a rule. A rule that accepts `violated` or `reached` needs the trace file to exist.
- Verdicts. A completed runner's own verdict takes precedence. For an otherwise passing attempt, a check that fails its rule is a failure. A missing or invalid manifest, a check that a rule names and the manifest lacks, or a missing trace gives an error. Omitting `rules` records every check without judging any.
- The report. JUnit gives each rule's verdict as a property of the attempt's test case. The sheet `Formal` lists each check with its status, depth, engine, tool versions, trace and the rule's verdict. A VCD trace is a file of the attempt, so `view --waveform out/<trace>` opens it as it opens a simulation's waveform.

The corpus's formal runners write their own `summary.json`. `make_plan.py --examples formal` writes the plan of the formal examples that run on the corpus's pinned YoWASP tools and runs each through `examples/lsi-verification-handbook/formal_manifest.py`, which writes the manifest from that summary without a change to the corpus. [M8 acceptance](notes/m8-formal-proposal.md#acceptance-record)

## Coverage and random verification

The tool measures no coverage and makes no stimulus: the simulator and the testbench do. The tool's part is to give each run its seed, to collect the coverage that each run wrote, to decide whether that coverage may be counted, to merge it, to compare it with the goals of the plan, and to report what is missing. The rules below follow the method documents of lsi-verification-handbook: [code coverage](https://github.com/kurochan001/lsi-verification-handbook/blob/main/docs/method/code-coverage.md), [functional coverage](https://github.com/kurochan001/lsi-verification-handbook/blob/main/docs/method/functional-coverage.md), [constrained-random verification](https://github.com/kurochan001/lsi-verification-handbook/blob/main/docs/method/constrained-random-verification.md), [managing random search](https://github.com/kurochan001/lsi-verification-handbook/blob/main/docs/method/random-search-management.md) and [metrics and closure](https://github.com/kurochan001/lsi-verification-handbook/blob/main/docs/method/verification-metrics-and-closure.md).

### Three kinds of coverage

Each verification item focuses on functional coverage. It tracks which conditions in the specification the passing tests reached. For a FIFO, the goals might be to reach empty, reach full and wrap a pointer ([FIFO hit counts](#how-coverage-is-counted)). Functional coverage is not function coverage, which records which functions were called.

M3a counts named goals from testbench logs. M3b reads functional coverage from the simulator, including covergroups and assertion cover statements. M3c reports RTL code coverage by design scope, such as which lines and branches ran. [Milestones](#milestones)

| Kind | What it shows | Where the plan writes the goal | Where the numbers come from |
| --- | --- | --- | --- |
| Named goals in the log | That the testbench reached a condition it names, by printing a line such as `COVER reset/empty` | For each item, in Coverage goals | The run's log, through a pattern of the plan. It needs nothing from the simulator, so it works with Icarus Verilog and with kirimasim as it is today. The testbenches of the corpus report their goals in this way |
| Functional coverage | The covergroups, with their coverpoints, crosses and bins, and the cover statements of assertions: what the specification asks to be reached | For each item, in Coverage goals | The simulator's coverage file. The tool reads that of Verilator 5.052 and 5.054, `coverage.dat`, and the covergroups and cover statements of kirimasim, `kirimasim.coverage/1` |
| Code coverage | Which lines, branches, expressions, signal toggles, and FSM states and transitions of the RTL ran | For each scope of the design, in the sheet `coverage` | A simulator that measures it. The tool reads these five from Verilator 5.052 and from kirimasim, `kirimasim.coverage/1` |

The goals in TOML:

```toml
[coverage]
log_goal = '^COVER (\S+)$'       # how a testbench names a goal in its log

[[item]]
id = "FIFO-001"

  [item.coverage]
  goals = [
    { group = "fifo_cg", percent = 100 },              # a covergroup, from the coverage file
    { goal = "cross/full/op3", hits = 1 },             # a named goal, over all runs of the item
    { goal = "reset/empty", hits = 1, over = "run" },  # every passing run must reach it
  ]

[[coverage.code]]                # code coverage: for a scope of the design, not for an item
build = "fifo_tb"
scope = "tb.dut"
sources = ["rtl/**"]             # optional: only the points of these files
line = 100
branch = 100
toggle = 95

[[coverage.exclude]]             # in Excel, the sheet `exclusions`
build = "fifo_tb"
kind = "branch"
point = "50fc87d3b1dcd598661a35cff50284890fad77d953629b7516321681d17b7954"  # from the report
reason = "unreachable"
evidence = "formal/ctl_default.sby"
approved_by = "the name of the person who approved it"
```

### How coverage is counted

1. Only the coverage of runs that passed is counted. What a failed, timed-out or unfinished run reached is kept and shown apart, for diagnosis.
2. Coverage is merged only between runs of the same build, with the same fingerprint of the design, the same options that affect measuring, the same simulator version and the same exclusions. Each run's own coverage file is kept, and the merged counters are checked against the sum of the runs' counters. Where the simulator has a merge tool of its own, the adapter uses it (`verilator_coverage --write`, as the corpus does); for kirimasim, the tool merges by the rule that kirimasim documents (P10 M2a).
3. The kinds are never added into one number, and the numbers of two simulators are not compared: each tool and each version defines its metrics in its own way. The report names the simulator and its version beside every number.
4. A point is in one of four states: reached, not reached, excluded, not measured. Excluded and not measured are never shown as reached. A goal of a kind that the simulator does not measure is "not measured", and its item does not pass.
5. An exclusion is written in the plan, with its reason, its evidence and the person who approved it, so that it is reviewed in git like any other change of the plan. "Not reached yet" is not a reason. The report gives every number before and after the exclusions, as an exclusion changes the denominator.
6. The plan says over what a goal is merged: all passing runs of the item (the default), the runs of one test, or each passing run by itself (`over = "run"`). Goals are checked for each build: the union of two configurations or two instances does not stand for each of them.
7. The report lists the points that are not reached, not only a rate, with the denominator and with the number of builds and runs that were not counted.
8. Coverage is collected only when it is asked for (`run --coverage`, or by tag), as it slows a simulation down. A build with coverage is a different build from the one without.
9. The tool knows the coverage file of a build that it gives to kirimasim. A runner script names the coverage files that it writes and the adapter that reads them. Without that, the script's coverage stays the script's own (see "Tests that are runner scripts").
10. An adapter reads a coverage file only of the simulator versions that it was checked with, as the form of the file changes between versions: Verilator 5.052 and 5.054 write the name of a covergroup's bin under different keys and with different names. For any other version the adapter reads nothing and does not guess. The goals are then "not measured", and the report names the version that it found and the versions that the adapter knows. A newer version is added once it has been checked; the form of Verilator 5.054 is expected to continue in later versions (not confirmed). kirimasim specifies the format of its file and numbers it, so its files are chosen by that number, and the report names the version and the commit.

For example, suppose one FIFO item requires at least one hit on each of three named log goals. The runs below use the same build and measurement settings. The table shows the hit counts from each log.

| Seed | Run verdict | `empty` | `full` | `wrap` |
| --- | --- | ---: | ---: | ---: |
| 11 | Pass | 1 | 0 | 0 |
| 12 | Pass | 1 | 1 | 0 |
| 13 | Fail | 0 | 0 | 1 |
| Merged | Passing runs | 2 | 1 | 0 |

Two of the three goals are met. The log for seed 13 shows where `wrap` occurred. Its hit is kept for diagnosis and contributes zero to the merged count.

![Seeds 11 and 12 pass and their hits are merged into empty 2, full 1 and wrap 0, so two of three goals are met. Seed 13 fails; its hit of wrap is kept for diagnosis and not counted.](images/coverage-count.svg)

### Named goals from saved logs

M3a runs with `run --coverage`. The item field `coverage.goals` gives named goals with positive `hits` and a scope of `item`, `test` or `run`. The default is one hit over the item. In the Excel or CSV Coverage goals column, use semicolon-separated names for the default form or a JSON array of goal records for explicit counts and scopes.

- The default pattern matches full lines of the form `COVER <goal>` and counts each match. `coverage.log_goal` supplies a pattern with one capture group. In Excel and CSV, place it in the `about` sheet or `about.csv`.
- Direct simulators use the saved `output.log`. A runner script declares `log_coverage.stdout = true` or a `log_coverage.manifest` path relative to its attempt's `out/`. The workbook and CSV column is Log coverage. Each manifest case names its configuration, identity, kind, verdict and relative log. [Manifest and goal formats](notes/m3a-proposal.md#plan-input)
- The collector keeps observations from diagnostics and failures. Required hits come from passing primary attempts and their passing functional cases. Builds and declared configurations have individual totals. A passing case with a readable log and no matches has zero hits. An unavailable source makes its required scope unmeasured.
- `coverage/coverage.json` has schema `kirimasim-regress.coverage/1` and kind `log`. It records the plan digest, selection and interruption flags, thresholds, statuses and evidence. The Markdown summary lists missed and unmeasured goals and collection errors. Excel regeneration uses the saved evidence for its Log coverage goals sheet. A required miss gives exit 1 and the original test verdicts stay in the result records and JUnit.

### Verilator functional coverage

When `run --coverage` is enabled, a runner test can use `functional_coverage = { manifest = "functional-cases.json" }`. The Excel and CSV column is Functional coverage. The runner writes the case manifest and the original databases inside its attempt's `out/`. It gives the exact simulator version and the fingerprint of the design and measuring options. [Manifest fields](notes/m3b-verilator-proposal.md#recommended-input-and-rules)

- In `coverage.goals`, `{ group = "goal_tb.checks", percent = 100 }` requires all bins of the named group instance. `{ cover = "goal_tb.observed", hits = 1 }` requires a hit of the named cover statement. The default scope is `item`. `over = "test"` or `over = "run"` restricts it further. A percentage is greater than zero and at most 100. An Excel or CSV cell uses an array in JSON syntax for these records.
- The adapter reads 5.052 and 5.054. It counts only passing functional cases of primary passing attempts. A configuration and scope need identical versions, fingerprints and point sets to merge. `[simulator.verilator] coverage_command` selects the matching `verilator_coverage` if it is outside the default path. The adapter checks every merged counter against the sum of its inputs.
- `coverage/functional.json` has schema `kirimasim-regress.functional-coverage/1`. It records individual case points, merged counts, required goals and their evidence. The Markdown summary and Excel Functional coverage sheet display results and missed points. An unavailable or incompatible source can leave a required goal unmeasured and gives exit 1.

### kirimasim functional coverage

A runner that starts kirimasim uses the same field, `functional_coverage`, with a manifest of its own. It names the result file of each case and nothing that the files already hold. [Proposal and record](notes/kirimasim-coverage-proposal.md)

![Three files of one run are checked: the manifest of the runner, the result file with the SHA-256, and the coverage file with the hits. The points are saved once and the counts of each run, and their sum is judged against the goals. A failed run is not counted, and anything else that does not fit leaves the goal not measured, with the reason.](images/kirimasim-coverage.svg)

```json
{
  "schema": "kirimasim-regress.kirimasim-cases/1",
  "cases": [
    {"configuration": "fifo_tb", "case": "smoke", "kind": "functional", "result": "pass", "run": "result.json"}
  ]
}
```

- `run` is the file of `--result`, relative to the attempt's `out/`. It has to name one coverage file, which has to lie in `out/` too. When the path in the result file does not lead there, the file of that name beside the result file or in `out/` is taken. The SHA-256 decides in every case.
- `{ group = "p::holder::cg", percent = 100 }` names a covergroup as kirimasim does in `type`: with the path of the instance for a covergroup of a module, and with the package and the class for one of a class. A bin is reached when the sum of its hits is at least its own `at_least`. `default` bins and items with weight 0 are not counted.
- `{ cover = "tb.dut.c_full", hits = 1 }` counts the successes of a `cover property`, without the vacuous ones, and the matches of a `cover sequence`.
- Runs are added when their design, their measuring options and their list of covergroup instances are the same. Runs of another version of kirimasim are judged apart. When a covergroup has several instances without an `option.name`, the report notes that only the order of construction tells them apart.
- Schema 2 of `coverage/functional.json` (`kirimasim-regress.functional-coverage/2`) stores the points once in `point_sets`, with hit counts for each attempt and each sum. A report can still read schema 1. The summary and the Excel sheet list missed points of the goals. The JSON holds every point.
- When an input supplies names, the list of misses gives the bin name beside the instance and ordinal, for example `value[1] (full)`. In schema 2 an optional `bin_names` on a measurement is the zero-based index of a vector in `bin_name_sets`. Its positions match the point set. A conflict among credited names at one position leaves a `null` there and the report gives the ordinal alone. Older evidence can omit both fields. Totals, exclusions, comparisons and seed rankings use the points and counts. [Checks](notes/coverage-bin-names-proposal.md#acceptance-record)

### Verilator RTL code coverage

`run --coverage` checks `[[coverage.code]]` percentages for a build, a hierarchy scope and each specified kind. The `coverage` and `exclusions` sheets, or `coverage.csv` and `exclusions.csv` beside the plan CSV, hold the same records. Runner tests declare a manifest path and their coverage build names with `code_coverage`. [Input and exclusion fields](notes/m3c-proposal.md#recommended-input-and-rules)

- The adapter reads Verilator 5.052, checks each native merge and applies exclusions to the declared build, kind and point identifier. Scopes include their descendants. `sources` narrows a goal to the files that match one of its patterns, relative to the source root: `*` and `?` stay in one directory, and `**` crosses directories. In Excel and CSV the column is Sources, with `;` between patterns. A partial regression checks its selected builds. Incompatible sources or a required kind with no applicable points give an unmeasured goal.
- `coverage/code.json` retains native counters, excluded points with their review data and each goal's original and applicable counts. The RTL coverage sheet lists point identifiers and counts. An unreached or unmeasured required goal returns exit 1.

### kirimasim code coverage and approved exclusions

kirimasim writes the code coverage into the same file as the covergroups. So the manifest above serves `code_coverage = { manifest = "cases.json", builds = ["fifo_tb"] }` too, and its `configuration` is then the coverage build. The runner starts kirimasim with `--code-coverage=line,branch,toggle,expression,fsm`, or with the kinds that the goals need, and with `--coverage-root` at the project, so that every source has a name. A test with a build needs none of this. [Coverage without a runner](#coverage-without-a-runner)

![An example with a toggle goal of the template. The file has 27,516 rows. The scope tb_top.u_dut and the kind toggle leave 19,664, the sources rtl/** leave 15,458, and there is no exclusion. 13,026 points are reached, 84.3 %. Rows that do not count, rows not measured and the numbers before exclusions stand beside the goal.](images/kirimasim-code-goal.svg)

| Kind in the plan | Rows of kirimasim that count | Shown apart |
| --- | --- | --- |
| `line` | Every statement | None |
| `branch` | Every arm of `if`, `case` and `?:` | None |
| `toggle` | `rise` and `fall` of each bit | None |
| `expr` | `true` and `false` of each term, where the term decided the result | `true-masked`, `false-masked`, `unknown`, `skipped` |
| `fsm_state` | Each state that the design names | `other`, `unknown` |
| `fsm_arc` | Each transition that the design names | `other` |

- A point is reached with one hit in the sum of the passing runs. The runs of a build need the same version and commit, the same design, and the same kinds, scopes and points. Otherwise the goals of the build are not measured, with the reason.
- A goal for a kind that the runs did not select, or for a scope outside the measured ones, is not measured. A note says which it is.
- The rows that kirimasim lists as unmeasured, such as continuous assignments, are counted by reason beside the goal and do not block it.
- Up to kirimasim 0.7.1 the `line` rows of concurrent assertions always have the count 0 ([issue 357](https://github.com/kurochan001/kirimasim/issues/357)). A goal of 100% for lines cannot be met where the scope has such assertions.
- `coverage/code.json` then has the schema `kirimasim-regress.code-coverage/2`, with `point_sets` as for the functional coverage. Files with the number 1 are still read. The summary names up to 20 places with unreached points for each goal. The Excel sheet has all unreached and excluded points of the goals, and the JSON every point. The identifier of a point for `[[coverage.exclude]]` stands in both.

The numbers of kirimasim and Verilator are never added or compared, and the results of M8 stand apart from both. The [UNR proposal](notes/unr-review-proposal.md) covers approval records and expiry. Receiving a candidate alone leaves the denominator unchanged.

[Recheck an exclusion](notes/unr-audit-proposal.md#checks-and-operation) with `run --coverage --unr-review DIR`. An evidence reference bound to the reviewed UNR manifest and point needs a fresh match for a missed point before each adjustment.

### Coverage without a runner

A test that names a build of kirimasim needs no manifest. With `run --coverage` the tool adds the options that its goals need, and reads the coverage file of each attempt. Everything else is as described above. [A complete example](../examples/fifo-coverage/README.md)

| Option | When it is added | Value |
| --- | --- | --- |
| `--coverage` | The item of the test has a `group` or `cover` goal, or a code goal names the build | `coverage.json` in the directory of the attempt |
| `--coverage-root` | With `--coverage` | The root of the regression |
| `--code-coverage` | A code goal names the build | The kinds of all goals of the build. `expr` is `expression`, and the two FSM kinds are `fsm` |
| `--coverage-scope` | With `--code-coverage` | Once for each scope of these goals |

- An option that the plan already gives, in the options of the build or the arguments of the test, is not added.
- A run without a goal that needs its coverage runs as before, as measuring costs time.
- A scope that is not in the design ends every run of the build with `error` and the message `unknown coverage instance`.
- Sources of the design have to lie below the root of the regression. For others, add `--coverage-root` with the directory above them to the options of the build.
- A build that loads a saved design (`--load-sir`) cannot have coverage goals here. kirimasim resolves the names of its sources against the directory of each run, so they are wrong, and the goals are not measured.
- Icarus Verilog measures no coverage that this tool reads. A goal on such a build is not measured.

With `--until-goals` the tool runs rounds of seeds until every goal is reached or the budget of the plan ends. Each coverage file is read once.

![The upper row is the flow from the goals of the plan through rounds of seeds until every goal is reached or the budget ends. In the example two of five goals are reached after the rounds 1 to 3, four after round 4 and five after round 5, with 15 runs.](images/coverage-rounds.svg)

### Random verification

1. Two sets of seeds are kept apart in the plan and in the report. Fixed seeds are a list: the short regression, and every seed that once failed. Exploring seeds are new at each regression (`--random-seeds`). How they are derived is in "Seeds"; the tool also maps them into the range of seeds that the simulator takes, and records the seed that was actually passed.
2. A seed is part of what a run is, together with the plan, the design and the simulator. kirimasim fixes its generator and seeding so that a seed gives the same numbers on every system and tier (kirimasim's SYSTEM_TASKS, section 13); the random state of objects came with P5, complete in 0.5.0 (RANDOMIZE_SPEC).
3. A failed seed stays failed. A pass with another seed, or a later pass of the same seed, never replaces it (principle 6). `seeds` lists the failed seeds of a regression, each with the command that runs it again. Adding them to the plan is a person's decision.
4. A randomization that fails must fail the run. kirimasim has `--randomize-fail=warn|error` (kirimasim's CLI.md). The adapter does not pass it, so write `--randomize-fail=error` in the options of the build. With other simulators, the testbench checks the result of `randomize()` itself, and the plan's pass rules see its message.
5. A random test that checked nothing must not pass. The tool cannot see this by itself: the plan's `require` patterns say what a run must report, for example the number of transactions it compared.
6. Running until the goals are reached (M4). Seeds are run in rounds. The seeds of a round are fixed before the round starts. When all its runs have ended, the tool merges the coverage of the passing ones, and starts another round only when goals are still open and the budget of the plan (rounds, seeds, time) is not used up. Completion order within a round does not change its seeds. Check the wall-clock budget before starting another round. With this limit, a faster regression may start more rounds. If the budget runs out with goals still open, the item does not pass.
7. What each run adds (M4). The tool ranks the passing runs by the goals and points that only they reach, and gives the smallest set of runs it finds that keeps the merged coverage. This is advice for choosing a short regression. The tool takes no test and no seed out of a plan: a run that adds no coverage can still be the one that finds a fault, and a pass in the past is not a reason to stop running a test.
8. The numbers of seeds and runs, the hours, and the growth of coverage are given as measures of how much was explored. They are not criteria of completion; the plan's goals are.
9. Stimulus that is chosen from the coverage reached so far, and the shrinking of a failing random sequence, belong to the testbench or the runner (the corpus's `local-coverage-feedback` and `local-failure-reduction`). The tool runs such a runner like any other.

`run --random-seeds --coverage --until-goals` checks coverage after complete rounds. Set `explore_rounds`, `explore_seeds` and `explore_time` in `[coverage]`, or use the three fields with the `coverage.` prefix in the Excel or CSV about table. The initial round includes fixed and unseeded runs and must fit the random seed limit. The wall-time limit is checked before each additional round. Saved round records show the scheduled random seeds, elapsed time and goal counts. A runner that maps the tool's 32-bit values into a narrower simulator range can record the effective simulator seed in its own evidence. [Seed exploration proposal](notes/m4-exploration-proposal.md)

## Outputs of a regression

One regression writes one directory, named by `--out`. The directory must not exist yet, so that a regression never writes over an earlier one.

| File | Content |
| --- | --- |
| `plan.json` | From M2, a snapshot with the same bytes as `plan export --json` |
| `regression.json` | The original plan file's SHA-256 and its content digest, the optional external input map's SHA-256, test selection, jobs, settings, seed, versions, times and completion. Optional `provenance` fields record the original Git `commit` and `ci_run`. |
| `results.jsonl` | One line for each attempt and each build, schema `kirimasim-regress.results/1`. An attempt records the item, test, seed, `attempt` number, command line, class and reason, exit code, first error, start and end times, attempt directory, parameters, and settings files with their SHA-256. With `design_inputs` or `experiment` it also holds the design fingerprint. A fail, error or timeout also has `simulator_error`, the message, scope, file, line, time and kind of the first error of kirimasim, and `first_error_case`, the name of the JUnit case before the message in `first_error`. Each can be null |
| `summary.md` | The Markdown summary |
| `junit.xml` | One test case per attempt. Set `classname` to the item ID and `name` to `<test>/<seed>/attempt-<n>`. Use `unseeded` when no seed is specified. The attributes `failures`, `errors` and `skipped` of the suite count its elements, so a timeout counts as a failure, and a known failure under `--allow-known` as skipped |
| `report.xlsx` | The Excel report produced by `report`. The GitLab L2 corpus job keeps it with the completed regression. |
| `coverage/` | `coverage.json` records named log goals, `functional.json` records functional coverage and `code.json` records RTL coverage. Each keeps a plan digest and evidence. |
| `runs/<test>/<seed>/attempt-<n>/` | The log and artifacts of attempt `n`. Use `unseeded` for a run without a seed. A runner script writes its files under `out/` |

For a runner that declares `measurements`, the result row also keeps the relative manifest path, original values, applied rules, statuses and diagnostics. The Excel report regenerates the Measurements sheet from those rows.

For a runner that declares `formal`, the result row also keeps the relative manifest path, the tools, each check, the applied rules, the verdicts and diagnostics. JUnit adds each rule's verdict as a property `formal:<check>`, and the Excel report regenerates the Formal sheet from those rows.

As a tree, with the milestone that adds a part where it is not M1:

```text
<out>/
├── plan.json                M2
├── regression.json
├── results.jsonl
├── summary.md
├── junit.xml
├── report.xlsx              M2
├── coverage/                M3, for each build
└── runs/
    └── <test>/
        └── <seed>/          "unseeded" for a run without a seed
            ├── attempt-1/
            │   ├── the log and result files of the attempt
            │   └── out/     the files of a runner script
            └── attempt-2/   a diagnostic rerun of the same test and seed
```

For the M1b JUnit check, let `fifo_order/1/attempt-1` pass, `fifo_order/2/attempt-1` fail and its diagnostic rerun `fifo_order/2/attempt-2` pass. At both `-j 1` and `-j N`, the saved XML must contain all three names with those outcomes. At L2, run the same check in a GitLab job and confirm that GitLab displays the three cases and the original failure.

- M1b fixed the schemas `kirimasim-regress.regression/1` and `kirimasim-regress.results/1`; the log of an attempt is `output.log` in its directory, standard output and standard error together.
- Each file has a schema name with a number. Fields are only added under the same number; removing a field or changing its meaning raises it. Readers ignore fields they do not know. These are the rules of kirimasim's own outputs (kirimasim P10).
- A line of `results.jsonl` is written when its run ends, so an interrupted regression leaves a file that can be read. The other files are written under a temporary name and renamed when they are complete.
- The digest of the plan's content is the one in the header of the TOML copy, so a report can be traced to the copy that was reviewed in git.
- Paths of the tool's own files and of the design are relative to the regression's directory or to the plan's root. The exceptions are in the table below. The tool writes no host name unless it is asked to, and it never writes the whole environment, which can hold secrets: it writes only the variables that the plan sets.

Absolute paths can hold a user name. So the files that are written for people have names in their place ([proposal](notes/report-paths-proposal.md)):

| Files | Paths |
| --- | --- |
| `summary.md`, `junit.xml`, the Excel report | Names. `{root}` is the root of the plan, `{out}` the directory of the regression, and `~` the home directory of the person who ran it. A path of the configuration has its name, such as `{uvm_home}` |
| `results.jsonl`, `regression.json` | Exact. The commands, the messages, the paths of the configuration and the field `places` hold absolute paths |
| Logs, and the files of simulators and runners | As they were written. The tool does not change evidence |
| The terminal and every `--json` output | Exact |

![On the left are the records: results.jsonl, regression.json, the logs and the files of the simulator stay exact. On the right are the texts that the tool writes for people: summary.md, junit.xml and the Excel report. There names stand for paths. Below is one command before and after.](images/report-path-names.svg)

- `regression.json` keeps the absolute paths of the root, the directory and the home directory in `places`. So `report` finds the names again after the directory was moved. The report of a regression from before this field keeps its paths.
- A path outside of all these places stays as it is, such as `/opt/tools/bin/vvp`.
- `summary.md` and the sheet `Regression summary` say what the names mean.
- A recorded command writes into the regression that it belongs to. To repeat a failure, use `run --rerun` with a new directory, as `summary.md` shows.

### Regression exit codes

CI receives one exit code for the whole regression. The [kirimasim adapter table](#judging) describes the simulator's code for an individual run.

| Code | When the tool returns it |
| ---: | --- |
| `0` | The regression completes and all selected tests and applicable required goals pass. |
| `1` | A selected test fails, times out, ends in error or is not run. A cleanup error also gives 1. From M3, a missed or unmeasured required goal also gives 1 for a selected item or build scope. |
| `2` | The command line or plan is invalid. |
| `130` | The regression was interrupted. This takes precedence over a cleanup error. |

Known failures alone, and skipped tests, give 1 unless `run --allow-known` or `run --allow-skipped` is given (M1c).

## Report

- The default report is a copy of the plan's own workbook with result columns added to the right of each test's row (result, passed seeds, failed seeds, first error, rerun command, waveform), and a summary sheet, so that each plan item and its results are read on the same row. The original workbook is never changed. A plan written as CSV, TOML or JSON gets the same report built from the generic layout.
- A company's own report format is filled from its template and a mapping file (see "Report template and mapping").
- `Regression summary` gives run, test and item counts by class and priority, the selection and interruption status, the times and versions, and original provenance. The initial attempts determine the totals. `Regression failures` preserves nonpassing attempts, diagnostic reruns and failed builds, with their error text, reasons, commands and log paths. Names stand for absolute paths (see "Outputs of a regression"). Known failures and skips have their own counts. Tests outside the selection are marked `not selected`.
- When the plan has Refs, a sheet lists each reference with its items and their results, and the items that have no reference.
- From M3, coverage has sheets of its own, one for each kind and never one total: the goals of each item with what was needed and what was reached; and code coverage for each build, scope and metric, with the numbers of points reached, not reached, excluded and not measured, before and after the exclusions, and the list of the points not reached. Each sheet names the simulator and its version, and the runs that were not counted.
- From M4, a sheet of seeds: the master seed, the fixed and the exploring seeds of each test, and the failed seeds with their commands.
- Openpyxl writes the generic report and the appended sheets. The copy writer uses `zipfile` and `xml.dom.minidom` to fill worksheet cells and update the internal sheet directory. It preserves the bytes of the other parts, including drawings.
- For a plan workbook, `--plan` supplies the original file. The report checks its SHA-256, the canonical plan digest and the external input map's SHA-256 when recorded. `--generic` can instead build a new workbook from the verified saved plan. A run without a snapshot needs a matching plan.
- The writer stores evidence as text, including values beginning with `=`. It marks truncated text with `[truncated]` at Excel's limit. The original evidence retains the full text.
- `kirimasim-regress report <directory>` regenerates a workbook from `regression.json`, `results.jsonl` and the verified plan without running simulations. It writes `report.xlsx` in that directory by default. Give a new path with `--out` to regenerate again. The command returns 0 when the report is written, 2 for invalid input or a destination conflict, and 1 for an I/O error.
- A Markdown summary from the standard library, for CI logs and pull requests.
- A static HTML report remains a candidate for M4.
- The GitLab L2 corpus job keeps `report.xlsx` as an artifact even when tests fail. Set the protected variable `KIRIMASIM_REGRESS_REPORT_SHARE` to a writable directory mounted on the Linux Runner to publish `<commit>-<ci-run>.xlsx` and `latest.xlsx`. The directory must support file locks, hard links and atomic replacement. The writer reuses the published file if its SHA-256 matches on retry. The original start time and CI run ID decide which report becomes latest. An unsuccessful regression retains its exit status.
- Updating chosen columns of a shared status workbook in place, a workbook apart from the plan, needs credentials and a new link to the service that holds it (Microsoft Graph for SharePoint, for example). It is proposed only if the shared report files are not enough.
- Differences from the previous regression: tests that newly fail, tests that were fixed, and coverage that moved.

For the FIFO example of the Excel layout, the result columns stand to the right of the plan columns. The table uses illustrative values.

| ID | Test | … | Result | Passed seeds | Failed seeds | First error | Rerun command | Waveform |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FIFO-001 | fifo_order | … | Fail | 1, 3–20 | 2 | read B, expected A (1250 ns, fifo_tb.sv:88) | the command line of seed 2 | |
| | fifo_overflow | … | Pass | 1–5 | | | | |

## Command line

The commands of this plan in one place, with the milestone that brought each of them. All are implemented.

| Command | What it does | Milestone |
| --- | --- | --- |
| `plan validate <plan>` | Checks a plan and reports every problem | M1 |
| `plan export <workbook>` | Writes the TOML copy; with `--json`, the plan as JSON | M1 |
| `plan export <plan> --xlsx <file>` | Writes a workbook in the generic layout from a TOML, JSON or CSV plan | M1 |
| `plan check <workbook> <toml>` | Fails when the TOML is not what the workbook gives now | M1 |
| `plan dump <workbook>` | Prints the plan as text, for git's text conversion | M1 |
| `run <plan> --out <directory>` | Runs a regression. `-j N`, `--root`, `--item`, `--test`, `--tag`, `--priority`, `--random-seeds`, `--master-seed`, `--wave-rerun`, `--allow-known`, `--allow-skipped`, `--list` | M1 |
| `run <plan> --shard K/N` | [Divide selected test and seed pairs](notes/regression-shards-proposal.md#using-a-shard) among CI jobs | M5 |
| `merge DIR... --out NEW` | [Check and combine shards](notes/regression-shards-proposal.md#combining-worker-directories) and judge the original evidence | M5 |
| `run --list` | Prints the settings in effect and the jobs with their commands, and runs nothing | M1 |
| `run --wave-rerun` (M1b) | Requests waveforms for the next attempt of a failed test. Warns when a runner would repeat its command, including in `--list` | M1 |
| `report <directory> [--out <file.xlsx>]` | Writes an Excel report from saved results. Use `--plan` and `--map` for the original input, `--generic` for a new workbook, or `--template` and `--report-map` together. | M2 |
| `run --ci-commit <sha> --ci-run <id>` | Records the original Git commit and CI run in the saved regression | M2 |
| `run --coverage` | Collects and checks named log goals and declared functional and RTL coverage of Verilator and kirimasim. A missed or unmeasured required goal gives exit 1. | M3a to M3c |
| `diff <earlier> <later> [--json]` | Compares original verdicts and saved coverage evidence. Marks changes without a matching design fingerprint or other provenance as unverified. The JSON names each side with `plan_digest` and `results_sha256`. | M4 |
| `run --rerun <earlier> --root <sources> --out <new>` | Replays the saved non-passing primary test and seed pairs. It uses the saved plan or a matching explicit plan. | M4 |
| `run <plan> --random-seeds --coverage --until-goals --out <directory>` | Runs complete rounds of random seeds until the coverage goals are reached or the plan's exploration budget runs out. | M4 |
| `seeds <directory> [--json]` | Lists failed primary attempts, ranks passing attempts by their saved coverage and suggests a short regression when the evidence supports it. | M4 |
| `run <plan> --backend slurm --out <directory>` | Submits builds and attempts as Slurm arrays from a Linux host. The tool retains its own verdict, coverage and report rules. | M5b |
| `triage <directory> [--earlier <directory>] [--json]` | Groups symptoms from saved primary failures and shows their representative attempts and earliest supplied occurrences. The JSON names each regression with `plan_digest` and `results_sha256`, the SHA-256 of its `results.jsonl`, so that a reader can tell whether the groups belong to it. | M6a |
| `triage --parts <parent> [--earlier <parent>] [--json]` | Checks the template summary against its saved parts. Compares like parts with matching plan digests and groups original failures within each part. [Acceptance record](notes/uvm-parts-proposal.md#acceptance-record) | M4, M6 |
| `wave-diff <earlier> <later> [--signal <path>] [--json]` | Locates the first observed difference in VCD or FST digital values and reports incomplete observations. FST uses the optional `fst2vcd` command. | M6b, M6f |
| `view <directory> <test>/<seed>[/attempt-<n>]` | Opens a saved waveform in a local Surfer viewer through WCP and positions it at the recorded first error when the time is available. | M6c |
| `bisect <plan> --repo <checkout> --good <revision> --bad <revision> --failed <regression> --test <test> --out <directory>` | Replays a saved failing pair using detached worktrees and records the first failing commit or remaining candidates. | M6d |
| `wave-diff <earlier> <later> --view <earlier-port> <later-port>` | Opens both compared waveforms in local Surfer viewers at the first observed difference when representable. | M6e |

## Milestones

The maintainer approved stage L for local GitLab CI after M1e acceptance and before M2. The L1 and L2 checks met their exit criteria on 2026-12-02. [Approved proposal](notes/local-gitlab-ci-proposal.md)

M0 is proposed, with its choices and the full text of the rules, in [the M0 proposal](notes/m0-proposal.md). On 2026-12-01 the maintainer approved every recommendation of it, and M0 was implemented the same day: the package with its command, `tools/check_docs.py`, `tools/local_ci.py`, the workflow of CI, and the rules in `CONTRIBUTING.md`, `AGENTS.md` and `CLAUDE.md`. The first run of CI on GitHub, and the maintainer's approval of M0 as done, are to come.

M1a is proposed in [the M1a proposal](notes/m1a-proposal.md), which fixes the forms of a plan and decides the six open points of M1a. On 2026-12-01 the maintainer approved every recommendation of it, and M1a was implemented the same day: `plan validate` and `plan export --json` read every form of a plan and the configuration files. Its tests with workbooks saved by Excel wait for workbooks from the maintainer.

M1b is proposed in [the M1b proposal](notes/m1b-proposal.md), which fixes how a regression runs and what it writes, and decides the four open points of M1b. On 2026-12-01 the maintainer approved every recommendation of it, and M1b was implemented the same day: `run` runs runner-script tests, and a test that names a build waits for M1c.

M1c is proposed in [the M1c proposal](notes/m1c-proposal.md), which fixes the adapters of kirimasim and Icarus Verilog and how their runs are judged, and decides the six open points of M1c. On 2026-12-01 the maintainer approved every recommendation of it, and M1c was implemented the same day: tests with a build run on Icarus Verilog and kirimasim, and builds run as jobs before their tests.

M1d is proposed in [the M1d proposal](notes/m1d-proposal.md), which fixes the forms of the TOML copy and of the dump, and the commands that keep a workbook and its copy in step. On 2026-12-01 the maintainer approved every recommendation of it, and M1d was implemented the same day.

M1e is proposed in [the M1e proposal](notes/m1e-proposal.md), which fixes how M1 is accepted on the corpus and runs kirimasim through the corpus's own commands. On 2026-12-01 the maintainer approved every recommendation of it, and its runs were made the same day ([record](notes/m1e-acceptance.md)): with Icarus Verilog and with kirimasim at `4f29ce63`, every job had the verdict of the reference, at `-j 1` and at `-j 8`, from the JSON plan and from the workbook. On 2026-12-01 the maintainer accepted M1. kirimasim's own suites as the first real user, and the check with UVM, follow as the M1e proposal says; the suite is proposed in [the M1e suites proposal](notes/m1e-suites-proposal.md), which the maintainer approved on 2026-12-01. The tool ran kirimasim-tests the same day ([record](notes/m1e-kirimasim-tests.md)): each of its 22,773 tests had the status of the suite's nightly at the same commits.

M1 is split into five parts and M3 into three. The table pairs each deliverable with the check that accepts it. [Acceptance corpus](#acceptance-corpus)

![The milestones from M0 to M8 in order, with what each uses or waits for. All are implemented, apart from the features of M6 that use kirimasim P9 and P11.](images/milestones.svg)

| Milestone | Content | Exit criteria |
| --- | --- | --- |
| M0 | Repository basics: licence, rules for contributors and AI assistants, the layout of the Python package with `pyproject.toml` and the name of the command, CI with lint and `unittest` on Linux and macOS, Python 3.11 or later | Approved by the maintainer |
| M1a · Plan | Read Excel workbooks with openpyxl, through mappings with the generic layout as the built-in one, and TOML, JSON and CSV, into one model. Apply the rules for reading cells. Read each test's parameters and its settings files by kind. Expand seeds and support `plan validate` and `plan export --json`. Read the configuration file of the project and the personal one. | Test every error and warning of "Checking a plan", the workbook ones included, on workbooks saved by Excel as well as by openpyxl. A company layout read through a mapping gives the same plan as the generic layout. The plan written by `make_plan.py` passes validation. A personal configuration file overrides the project's, an argument overrides both, and an unknown key is an error, as is the name of a path that the configuration does not define. |
| M1b · Execution | Select tests, list jobs with `run --list`, and schedule parallel jobs within the CPU budget. Write run and build records, the Markdown summary and JUnit results. Rerun a failed attempt with waveforms in the same regression. Show the progress in the terminal. Give each test its parameters and settings files. Record the settings in effect. | `-j 1` and `-j N` give the same classifications. Record timeouts and interrupts. On Linux and macOS, small scripts test both: a stop handler starts a child in a new session and exits at once, and the child records its PID and ignores SIGINT. The child is gone before the slot is reused or the interrupt returns. While one job times out, a parallel job keeps running. A same-seed rerun keeps the logs and result rows of both attempts, each with a new output directory. The progress lines give the counts by class, and each failure as soon as it is known. `junit.xml` holds the three attempt names of the JUnit check in "Outputs of a regression", at `-j 1` and at `-j N`. A test whose settings file is missing is recorded as error without being started; both ways of giving a file to a test are tested, a parameter reaches the test through `param_arg`, and each attempt records the parameters and the file's SHA-256. `regression.json` and `run --list` give the settings in effect with the place each came from. |
| M1c · Judging | Apply pass rules through kirimasim, Icarus Verilog and runner-script adapters. | Exercise each class in the adapter's verdict table and check runner JUnit evidence. Check actual result files against exit codes on the latest main of kirimasim, and check that a kirimasim without P10 M1, such as the 0.3.0 release, gives errors without starting its tests. With the rules for UVM, a log with UVM's summary and no error message passes, one with a `UVM_ERROR` message fails and one without the summary fails; the first error of such a run is the first line that matches a forbidden pattern. |
| M1d · Version control of workbooks | Support `plan export` (the TOML copy), `plan check` and `plan dump` for workbooks under version control, and `plan export --xlsx`, which writes a workbook in the generic layout from a TOML, JSON or CSV plan. | Reading exported TOML with `tomllib` yields the same plan as the workbook. The same plan gives the same bytes twice. `plan check` fails on a stale copy, and `run` warns about one. A workbook written from a TOML copy reads back as the same plan, with the same digest, and `plan export` of it gives the copy again byte for byte. |
| M1e · Acceptance | Compare the corpus results with its reference runner. Run the corpus from a workbook as well, which `make_plan.py` writes in the generic layout. Run kirimasim's own suites as the first real user. After acceptance, run the additional check with the corpus's UVM examples. | Meet the job-by-job and cleanup criteria in [Acceptance corpus](#acceptance-corpus). Compare each job with the reference runner at matching revisions and limits, and record the versions, the machine's system, the limits and the commands in a note. |
| L1 · Local CI | Install GitLab EE Free on Linux. Register project runners for Linux and macOS. Run M0's `unittest` and lint using the same commands and supported Python versions as GitHub CI. | For one published commit, the SHA and the M0 check results match on GitHub and GitLab for each OS. On GitLab, a controlled failing check makes the job fail, and the corrected commit passes. Record tool versions. |
| L2 · Local acceptance | Run the M1e corpus on the Linux Runner with Icarus Verilog and kirimasim. Publish `junit.xml` via `artifacts:reports:junit` and the full result directory via `artifacts:paths` with `when: always`. Run the M1b JUnit check in a GitLab job as well. | At matching revisions, seeds and limits, compare all 166 configurations with the reference runner. Verdicts agree at `-j 1` and `-j N`, and a timed-out run leaves no child processes. GitLab displays the same case counts and failures as the saved JUnit file. For the M1b JUnit check, it displays the three attempts and keeps the original failure beside the passing rerun. For a completed failing job the exit status remains nonzero and the downloaded results include `results.jsonl`, logs and the first error. Retrieve an older run by SHA and pipeline ID. |
| M2 | Excel reports from the plan workbook, the generic layout or a mapped template. Saved plan snapshot and `report` regeneration. CI publishes completed reports. | Verify the classifications and preserved primary attempts, package parts, Excel opening, literal text and template validation. Check a 22,773-test report and publication from passing and failing regressions, including retries and out-of-order completion. [M2 proposal](notes/m2-proposal.md#exit-criteria) |
| M3a · Log goals | Count log hits against each item's named goals. In the corpus's `requirements.json` files a goal is a name with no count: it is met when a passing run reaches it once. The logs supply all the coverage data for this step. | For the 135 Icarus Verilog examples that have a `requirements.json`, the goals reached from the saved logs match the runner's `coverage.json`. The corpus's runners write the `COVER` lines to the logs of their cases under `out/`, not to their standard output, and credit them only from passing functional cases; the M3a proposal says how the tool reads those logs. |
| M3b · Functional coverage | Read simulator coverage files through the kirimasim adapter (P5.5 and P10 M2b) and the Verilator adapter. Both parts are done. | Coverage merged across seeds matches kirimasim's documented merge rule. The Verilator adapter reads the coverage files of 5.052 and of 5.054, whose forms differ, as the same bins. |
| M3c · Code coverage | Read measured code coverage by design scope and apply the exclusions sheet. Verilator and kirimasim are read. | For `local-code-coverage`, the merged counters equal the sums of the included runs' counters. |
| M3 · All three | Apply the counting and merge rules and write a report sheet for each kind of coverage. Each part can be proposed separately. | Count only passing runs. Show excluded and unmeasured points separately. With all runs passing, a required goal at 90% against 100%, or an unmeasured required goal, gives exit 1. Meeting all required goals gives exit 0. A coverage file of a simulator version that the adapter was not checked with gives "not measured", not numbers. |
| M4 · History and reruns | Compare regressions, flag different results for the same seed and track each coverage kind over time. Rerun tests that did not pass. | Detect the differences in a constructed pair of regressions. Keep each failed seed in the original regression, including when a diagnostic rerun passes. If the same test and seed fail in a later regression, report the failure separately from the earlier pass. |
| M4 and M6 · UVM parent | `triage --parts` verifies each part's saved plan and attempts. | Link references and diagnostic attempts to their own part even when all three parts repeat a test and seed. |
| M4 · Exploring seeds | Run seeds in rounds until goals are met or the budget is spent. List failed seeds and rank runs by the coverage they add. | With the same master seed, fixed round or seed budget and repeatable outcomes, compare `-j 1` and `-j N` without a binding time limit. The full seed lists and stopping round agree. With a binding wall-clock budget, compare seeds for the rounds both completed. For the fixed-budget example, check the stopping round, ranking and smallest set against a hand calculation. |
| M5 | Slurm for cluster regressions on Linux. M5a verifies the command transport. M5b integrates regression jobs and verifies verdict parity and cleanup. [Selection](notes/m5-workload-manager-proposal.md) · [M5a](notes/m5a-slurm-proposal.md) | Verify arrays, resource limits, accounting, interruption and node-loss reporting against the local backend. |
| M6 | Triage (see "Triage"): failure signatures, reruns with waveforms around the failure, branch experiments from checkpoints, the first difference between two runs, bisecting RTL commits, opening a failure in the Surfer waveform viewer, and opening a failing run for interactive debugging | Each feature is proposed on its own; those that use kirimasim P9 or P11 wait for them, the others can come after M4 |
| M7 | Named measurements from runner scripts, unit checks, decimal limits and an Excel sheet | Compare real ngspice RC and inverter measurements with their references. Preserve passing, out-of-range and evidence-error cases in JUnit and regenerated Excel. [M7 acceptance](notes/m7-measurements-proposal.md#acceptance-record) |
| M8 | Formal checks from runner scripts: a versioned manifest, rules with statuses and least depths, JUnit properties and an Excel sheet | Run the corpus's formal jobs on its pinned YoWASP tools through `formal_manifest.py`: the statuses agree with the runners' summaries, mutations are violated with traces, and `-j 1` and `-j 2` agree. Preserve passing, failing and evidence-error rules in JUnit and regenerated Excel. Repeat on the Slurm backend. EQY waits until a way to install it is chosen. [M8 acceptance](notes/m8-formal-proposal.md#acceptance-record) |

## Triage

The maintainer chose [A for F7](notes/uvm-parts-proposal.md). M4 supplies history per part. M6a groups its symptoms. The parent summary identifies the selection. Each part supplies the original verdicts in `results.jsonl`. A reference that cannot be compared carries a reason.

Triage turns a list of failures into a short list of causes. Each feature below records what it ran, so that a person can repeat it.

- Failure signatures. The first error of each failing run is normalized (numbers, times, paths and instance indices replaced by placeholders, by rules the plan can extend) and runs with the same signature are grouped. The error is the scope and the message of `simulator_error`, or else `first_error` without the name of the JUnit case; a line that `first_error_pattern` selected comes before both. The report lists the signatures with their counts, first seen, and one run to look at. `triage` also gives the source positions of the members, so that a group with several places is visible. [UVM triage proposal](notes/uvm-triage-proposal.md)
- Reruns with waveforms. A failing run is rerun with waveforms on. With kirimasim, the rerun restores a checkpoint taken shortly before the failure (kirimasim P11) and dumps only that window; with other simulators, the whole test is rerun.
- Opening a failure in a waveform viewer. `view <directory> <test>/<seed>[/attempt-<n>]` opens the waveform of an attempt in the Surfer viewer through its control protocol, WCP. It loads the file, adds the signals of the failing scope, or those that the plan names for the test in `wave_signals`, and puts the cursor and a marker at the time of the first error, with the view around it. The time is the first of these that exists, in the order of `triage`: the simulator's own error, when kirimasim failed; the time in a message of UVM; and for a VCD of another simulator the line `Time: ... Scope: ...` after the first error. `view` prints the time and its source, and `--time-fs` replaces it. For kirimasim, the file, the time and the scope come from the result file (`files.waveforms`, `first_error.time` and `first_error.scope`; P10 M1), which a runner script keeps beside the waveform. It also gives the precision (`end.time.precision`), with which `view` reads a UVM time without a unit and places the cursor in an FST. The time is read from its steps and precision, not from its text, and `files.waveforms` gives the paths as they were given to kirimasim, so a relative path is read against the directory where kirimasim ran. For other simulators, the file comes from the attempt's output files. Without a time, the view starts at the beginning. The Waveform column of the report gives this command.

  As it opens the waveforms of every simulator, the tool writes its own small WCP client with Python's standard library; kirimasim's [P13 plan](https://github.com/kurochan001/kirimasim/blob/main/docs/notes/p13-waveform-viewer-plan.md) uses the same protocol, and its P13 M2 plans a client of its own, `kirimasim.viewer`. `view` needs nothing of kirimasim beyond P10 M1. Surfer is optional: without it, `view` says so, and the rest of the tool is unchanged. For a regression run on another machine, Surfer's server mode lets a local Surfer read the file without copying it; whether `view` starts that is decided in the proposal.
- Branch experiments. From one checkpoint, run variants that differ in a forced or deposited value, a plusarg, or the seed of later randomization, in parallel through the job pool, each in its own directory, and report which variants still fail. Variants are written in the plan file, for example:

  ```toml
  [[triage.variant]]
  name = "hold_ready_high"
  force = { "tb.dut.ready" = "1'b1" }

  [[triage.variant]]
  name = "other_seed"
  reseed = 12345
  ```

- The first difference between two runs. For two kirimasim runs (a passing and a failing seed, two RTL versions, or tier 1 and tier 2), compare kirimasim's per-slot state digests (kirimasim P11 M4) to find the first time slot that differs, then rerun both with waveforms around it. For two RTL versions the digests are taken over a scope that both declare alike (`--state-digest-scope`, a draft name in P11), and files of different scopes are not compared. For other simulators, compare their waveform files. `view` then opens the waveforms of both runs with a marker at that time.
- Bisecting RTL commits. For a test that passes at one commit and fails at a later one, build and run it at commits between them, halving the range each time, and report the first failing commit. The repository and build commands come from the plan; the tool only checks commits out in a separate working tree. A commit that cannot be built is skipped and named in the report, as `git bisect skip` does. This holds for a build job, for a run of kirimasim that ends before its simulation (the reasons "build", "unsupported" and "limit"), and for a runner script with a code of `build_exit_codes`.
- Interactive debugging. Open a failing run, or a checkpoint just before the failure, for interactive debugging through kirimasim P9's Python library. With kirimasim P13 (M3 and M4), Surfer follows the paused run or shows it live.

## Acceptance corpus

The examples of [lsi-verification-handbook](https://github.com/kurochan001/lsi-verification-handbook) are the first large regression to run. That repository was named lsi-verification-method until December 2026; GitHub redirects the old address, and the review record below keeps the old name. That repository registers 228 entries in `tools/regressions.json` (188 simulation, 28 formal, 10 aggregate and 2 STA, at its commit `2a9aa2f`), and its `tools/run_kirimasim_examples.py` selects the 139 examples that need only Icarus Verilog, which expand to 166 configurations. A push to that commit triggered the “Kirimasim latest” smoke job with kirimasim `6b45c57`. It took 39 min 19 s including the build, with 1,834 lowerings and 3,559 simulations. Of the 166 configurations, 165 passed. The only failure was `local-cordic`. Issue 144 describes the same verifier error and was open on 2026-11-29. [CI run](https://github.com/kurochan001/lsi-verification-handbook/actions/runs/46202819967) · [kirimasim issue 144](https://github.com/kurochan001/kirimasim/issues/144)

M1e uses the latest main of kirimasim at the time of acceptance and compares with a run of that workflow at the same kirimasim commit. The workflow uses the latest main once a day and on pushes that change the examples or their runners, and takes a commit when started by hand. On 2026-11-29 it had no run at `5e41c1d1`. Its scheduled run that day used `3a11271` and also passed 165 of the 166 configurations. Its scheduled run of 2026-11-30 used `4f29ce63`, 8 commits after `5e41c1d1` and so with P10 M1, and passed 165 of the 166 again; only `local-cordic` failed. [Scheduled run of 2026-11-29](https://github.com/kurochan001/lsi-verification-handbook/actions/runs/46206460549) · [Scheduled run of 2026-11-30](https://github.com/kurochan001/lsi-verification-handbook/actions/runs/46333723447)

[`examples/lsi-verification-handbook/make_plan.py`](../examples/lsi-verification-handbook/make_plan.py) writes a plan of these 166 configurations, one script test each. Their names and arguments are those of that repository's `tools/run_regression.py`, so that results compare job by job; this was checked against `run_regression.py --list` for the same examples (166 of 166 identical). Each test carries the time limits of that runner: by default a job limit of 10800 s and no limit for a command, and with `--job-timeout`, `--command-timeout`, `--child-timeout` and `--build-timeout` those of a reference run, such as 900 s for the job and 70 s for each command in the kirimasim smoke job. It also writes the same plan as a workbook, in the draft of the generic layout, which M1a fixes.

M1 is accepted on this corpus when:

- with Icarus Verilog, every configuration passes exactly where that repository's `tools/run_regression.py` reports success, on the same commit and the same Icarus Verilog, and is a timeout exactly where that runner reports a job timeout (the corpus pins Icarus Verilog by its commit `ca6b8d3` in `tools/environment.json`, and its `tools/check_environment.py` accepts only a version 14);
- with the latest main of kirimasim, the same holds against that repository's kirimasim run for the same kirimasim commit, and the report lists `local-cordic` (or whatever fails then) with its first error;
- the plan that `make_plan.py` writes as a workbook gives the same jobs and verdicts as its JSON plan;
- `-j 1` and `-j N` agree, a run cut short by a time limit is recorded as a timeout, and no process of that run is left.

That repository's runner judges more than the exit code and the JUnit file: it also checks the run's own record of what it planned and ran, and the digests of the sources. This tool does not repeat those checks. A difference that comes from them is listed with its cause, not hidden. The kirimasim run of that repository also fails a job when one of the simulator's starts ends in a way it does not expect, even where the runner passed; M1 says how the tool gets the same answer.

Later milestones use more of that repository: `local-plan-traceability` (requirements mapped to verification items) for the Refs column and the reference sheet of M2's reports; the `requirements.json` files, which 170 of its examples have and which list requirements with their named coverage goals (in 167 of them, every requirement names its goals), for M3a; `local-functional-coverage` (covergroups with Verilator) and `local-uvm-random` (constrained-random tests that ask every run for all 24 bins, with no union over runs) for M3b; `local-code-coverage` (line, branch, expression, toggle and FSM coverage with Verilator, merged from a first test and added tests) for M3c; `local-regression-report` (deliberate time-outs and reruns), `local-closure-trend` (the course of results and coverage over eleven made-up regressions) and `local-reduction` (a full regression against shorter ones chosen by goals) for M4; and `local-failure-triage` (deliberately mixed RTL, expectation, assertion-setting, missing-tool and time-out failures; it needs Verilator) for M6.

### An additional check with UVM

After M1e, the UVM examples of the corpus are run as an additional check. It does not decide whether M1 is accepted. It shows that UVM tests run through the tool as "UVM tests" describes.

- The subject is the eight simulation examples at `2a9aa2f` that need only Verilator, make, a C++ compiler and the UVM library: `local-uvm`, `local-uvm-coordination`, `local-uvm-hierarchy`, `local-uvm-layering`, `local-uvm-multiclock`, `local-uvm-outstanding`, `local-uvm-reactive` and `local-uvm-reg-sequences`. The other seven entries that take the UVM library are left out: three are aggregates, and four need another Python, a solver or Icarus Verilog as well.
- `make_plan.py --examples uvm` writes their plan: one runner-script test for each, whose arguments end with `--uvm-home {uvm_home}`. The configuration file says where `{uvm_home}` is.
- The UVM library is 1800.2-2020.3.2, fetched by the corpus's `examples/local-uvm/setup_uvm.py`, which checks the SHA-256 of the archive. The check uses the Verilator that the corpus pins at the commit in use: 5.052 at `2a9aa2f`. A machine can keep a newer Verilator beside it: the plan's `path` puts the directory of the pinned one first, written with a named path such as `{verilator_home}/bin`. The pin of 5.052 holds for this corpus commit only. The form of the coverage file that Verilator 5.054 writes is expected to stay in later versions (not confirmed); once the corpus accepts that form and pins a newer Verilator, the check moves with it.
- The check is met when every test passes exactly where the corpus's `tools/run_regression.py` reports success, for the same commit, Verilator and UVM library, at `-j 1` and at `-j N`; when the tests are errors before any job starts if the configuration does not define `{uvm_home}`; and when a note records the versions and the results.

On 2026-11-30 the eight tests were run by hand in the form of that plan, on macOS (arm64) with Python 3.14.7, Verilator 5.054 and UVM 1800.2-2020.3.2. Six ended with exit code 0 and a `junit.xml` without failures. Two ended with exit code 1: `local-uvm-coordination` (4 of 19 cases) and `local-uvm-reg-sequences` (11 of 26). Their failures name covergroup bins that differ. A second run of each gave the same failing cases. The failing cases compare names in Verilator's coverage file with names that the examples fix. Verilator 5.054 wrote the bins of a covergroup in a class as `coord_pkg::edge_scoreboard::measured.cp_gain.zero`, where the example expects `__vlAnonCG_measured.cp_gain.zero`, and it wrote a bin's name under the key `B`, where the other example reads the key `bin`. The bins and their hits were there: all 23 bins of the first example were hit. The change notes of Verilator 5.054 list changes to covergroups, a runtime registry among them. So both failures come from the form of the coverage file, not from the counts. With Verilator 5.052, which the corpus pins, all eight examples passed on the same machine, and the coverage file had the names and the key that the two expect (`__vlAnonCG_measured.cp_gain.zero`, `bin`). The corpus's nightly job at `2a9aa2f` stopped in its environment step on 2026-11-28 ([run](https://github.com/kurochan001/lsi-verification-handbook/actions/runs/46203008468)). Its next run, on 2026-11-30, passed ([run](https://github.com/kurochan001/lsi-verification-handbook/actions/runs/46328789139)): with the nightly profile, seed 17, the UVM library 1800.2-2020.3.2 and the Verilator that it builds from its pin and checks to be 5.052, the eight passed, `local-uvm` inside the aggregate `local-workflow-regression`. That run is a reference for the check at the same versions.

On 2026-12-04 all eight examples matched the corpus runner with Verilator 5.052, at one and two places through kirimasim-regress. The missing UVM path was rejected during plan checking. [Additional UVM acceptance](notes/m1e-uvm-acceptance.md)

## What this tool needs from kirimasim

| Need | kirimasim | State | Used from | Until it exists |
| --- | --- | --- | --- | --- |
| Exit codes | CLI.md 5 | Exists | M1 | |
| The seed, `--seed=<n>` | CLI.md 2.2 | Exists | M1 | |
| An end on SIGINT with code 130, so that a run that the tool ends still closes its files; and `--max-wall-time`, with which kirimasim ends a run at the plan's limit by itself and names the reason. Both act once the simulation has started: a SIGINT while compiling ends kirimasim as the system does by default, with no result file, and the wall-clock limit does not count compiling, so the tool's own limit stays | CLI.md 5 and 2.7; SCHEDULER_SPEC 16.2 | Exists | M1 | |
| Waveform output, `--wave=<file>` | CLI.md 2.2 | Exists | M1, for reruns with waveforms | |
| The waveform files of a run, and the time and scope of its first error | P10 M1 (`files.waveforms`, `first_error.time`, `first_error.scope`; CLI.md 2.8) | Exists | M6, opening a failure in a viewer | |
| A result file for each run | P10 M1 (`--result=<file>`, CLI.md 2.3 and 2.8) | Verified on the latest main, `5e41c1d1` | M1 | Not needed: the adapter supports only a kirimasim with P10 M1 |
| The option that makes `$error` fail a run | `--fail-on-error`, off by default (CLI.md 2.2; P10 M1) | Verified on the latest main, `5e41c1d1` | M1 | Not needed, as above |
| A compiled model that many runs reuse, `build` and `run <model>` | CLI.md 1 lists them under P3; they are not implemented, and kirimasim's `p8-preparation.md` leaves them to whichever phase implements them. The reference manual lists them as planned, not as present commands | Planned, in no phase | Shorter regressions; nothing waits for it | Each run starts from the sources, or from a saved design: `--dump-sir=1` writes a verified design, and `--load-sir=<file>` runs it with the simulation options, plusargs and `--seed` (CLI.md 2.3). It has limits of its own: 64 MiB; condition diagnostics, nonstandard initial values and VPI are chosen when the design is saved; and `reports.assertion_failures` can be `null` (CLI.md 2.8). The adapter does not use it. With tier 2, parallel runs share the cache of generated modules safely (CODEGEN_SPEC: a finished module is published atomically), and the adapter starts one run of a build before the others, so that the same module is not compiled N times at once |
| Functional coverage JSON and merge rules | P5.5 and P10 M2b. [Output specification](https://github.com/kurochan001/kirimasim/blob/v0.7.1/docs/spec/ASSERTION_COVERAGE_SPEC.md) | Exists in 0.7.1. Read here since step K1, and for the builds of the plan since step K3 | M3b | Named log goals and the coverage files of Verilator |
| Design code coverage | [P12 plan](https://github.com/kurochan001/kirimasim/blob/v0.7.1/docs/notes/p12-code-coverage-plan.md) and P10 M2a | Exists in 0.7.1: lines, branches, toggles, expressions and FSMs. Read here since step K2, and for the builds of the plan since step K3 | M3c | Only the coverage of Verilator is read |
| A failed `randomize()` that fails the run, `--randomize-fail=warn\|error`; and `--assert-incomplete` for assertion attempts still pending at the end | CLI.md 2.3 | Exists. The adapter does not pass them; write them in the options of a build | Random tests on kirimasim | The testbench checks the result of `randomize()` itself |
| Constrained randomization and the random state of objects | RANDOMIZE_SPEC, P5 | Exists. P5 is complete in 0.5.0 | Random tests with classes on kirimasim | `$urandom` and related functions with seeding from SYSTEM_TASKS 13 |
| Design fingerprint | P8 M1b; in the result file, P10 M3 | Proposed | Any milestone | The SHA-256 of the input files (principle 4) |
| Interactive debugging of a failure | P9 | Proposed | M6 | That feature waits |
| Waveform files checked with the reader that Surfer uses; a viewer that follows a paused run, and a live view | P13 M1; P13 M3 and M4, with P9 | Approved on 2026-11-30, not started ([P13 plan](https://github.com/kurochan001/kirimasim/blob/main/docs/notes/p13-waveform-viewer-plan.md), at `11a2d32d`). M1 comes right after P8 M1; M3 and M4 after P9 M5 | M6 | Saved FST as kirimasim writes it, checked on a small digital design; interactive debugging without a viewer that follows it |
| Checkpoints, snapshots and branches; per-slot state digests | P11 | Proposed | M6 | Reruns of the whole test, and comparing waveform files |

kirimasim's [review of the way forward from P4](https://github.com/kurochan001/kirimasim/blob/main/docs/notes/p4-onward-review-2026-11-29.md) (2026-11-29) asks this plan to confirm that P10 M1 comes first among kirimasim's milestones outside its main line. It does. P10 M1 is the only one of those milestones that M1 uses. M1a and M1b do not need it, and the kirimasim adapter of M1c requires it (see "Judging"). It gives what the exit code alone cannot: the stage of an exit code 2 (the build or the run, an unsupported construct or an error of the design) and the first error as data. P10 M2b is used from M3b, the fingerprint of P8 M1b has a substitute in every milestone, and P9 and P11 are used only by M6. M3a and M3c do not wait for kirimasim at all. kirimasim approved that order, and P10 M1 itself, on 2026-11-29. Its proposal for P10 M1 read this plan at `a35ecac`; the review of this plan since then asks nothing more of the result file.

### What this tool asks of a code coverage in kirimasim

kirimasim had no code coverage of the design in its phases. On 2026-11-29 the maintainer chose to propose it there, as a phase of its own, and on 2026-11-30 kirimasim proposed it as P12 at the maintainer's request ([P12 plan](https://github.com/kurochan001/kirimasim/blob/6703a5b0/docs/notes/p12-code-coverage-plan.md)). Its plan read this list at `ef9ee79`. At 0.7.1 (`e7a1e0c8`) its milestones M1 to M5 are done, so every kind of this list is there, and this tool reads them since 2026-12-24. This list is what this tool reads from it, in the way kirimasim's P10 plan took its needs from this plan.

- Off unless it is asked for, by an option that names the kinds, and with no cost when it is off.
- The kinds one at a time, in this order: lines and branches, then toggles, then expressions and FSMs. Lines and branches give the most for the least work. Toggles need the value of every signal, also of the signals that a fused island keeps without storage of its own (kirimasim's P8 preparation, 4a), so their cost is measured before they are promised.
- Every point is in the file, also with a count of 0, so that the denominator comes from the simulator and "not reached" is told from "not measured". What a kind does not cover in a design is listed as not measured.
- A point has a name that stays the same for the same design: the kind, the hierarchical name of the instance as P8 gives it, the source position, and a number within that position. Merging and exclusions go by this name.
- Counts and not flags, for each instance. The totals of a module are made from its instances.
- The same file and the same merge rule as functional coverage: the counts of the same point are added, and files with different fingerprints of the design are not merged. P10 M2a, written with P12 M1, defines the file and its merge rule with these kinds, and P10 M2b adds the functional kinds under the same schema number.
- The same counts on tier 1 and tier 2, as the result file is the same on both. Since P12 M2, line and branch counts can be taken on both tiers, and kirimasim compared them in 98 cases (README of 0.7.1).
- No exclusions in the simulator. kirimasim reports every point, and this tool applies the exclusions of the plan, so that the simulator keeps no knowledge of a verification plan.
- The result file names the coverage file (`files.coverage` of `kirimasim.result/1`).

One point is open: the `line` rows of concurrent assertions, which nothing can reach ([issue 357](https://github.com/kurochan001/kirimasim/issues/357)).

## Out of scope

- Development of adapters for commercial simulators here and inclusion of their output.
- Changing any simulator.
- A requirements management system, and a web server or dashboard. A static HTML report without a server is a candidate for a later proposal (see "Report").
- A waveform viewer of its own. A failure's waveform opens in Surfer (see "Triage").
- Windows itself. WSL2 works (see "Where it runs").
- Running a failed test again until it passes.
- Sign-off. The report shows the results; people approve them.
- Measuring coverage, solving constraints and making stimulus. The simulator and the testbench do these; the tool collects, counts and reports.
- Proving properties itself. Formal tools run inside runner scripts, and the tool judges and reports their results (M8, see "Formal verification"). For an exclusion, the plan records the evidence that a person gives; the corpus's `local-coverage-unreachable` shows one way to get it, with formal tools.

## Risks and open questions

- Excel's own behavior. The rules for reading cells rest on what Excel does: it turns `1-3` into a date, stores the values of formulas, writes two kinds of CSV and makes lock files. None of this is confirmed with Excel itself. As plans are read from workbooks from M1a, these are checked with workbooks saved by Excel before M1a's tests rely on them.
- M2 edits only the necessary workbook package parts. The standard writer supports unsigned `.xlsx` workbooks. The team's workbook and chosen shared mount need to be checked in their own environment.
- Two files for one plan. `plan check` in CI stops a stale TOML copy from being merged, but a machine without CI can still run a workbook whose copy is stale. `run` warns there (see "Keeping an Excel plan under version control"); M1d decided that it stays a warning, as CI's `plan check` is the gate.
- What a runner script hides. The tool judges such a test by one exit code and one JUnit file. A runner that reports success wrongly is not found by this tool; the corpus's own runner makes further checks that this tool does not repeat (see "Acceptance corpus").
- Time limits and load. Time limits are limits of wall-clock time, so the M1 criterion that `-j 1` and `-j N` agree holds only with limits well above the measured times. The acceptance runs set them so, and say what they set.
- The classes of kirimasim's exit codes 2 and 6 rest on its result file. Code 2 is a fault of the design in one case and a limit of the simulator in another, and only the result file of kirimasim P10 M1 tells them apart.
- Following the latest main of kirimasim. Its main changes several times a day, so each regression records the kirimasim version and commit it used (principle 4), and results are compared only between runs at the same commit. The adapter ignores fields of `kirimasim.result/1` that it does not know; a new schema number means reviewing the verdict table of M1c.
- Code coverage from kirimasim. Its definitions have a number of their own, `code-1` to `code-4` at 0.7.1. The tool leaves the goals of any other number unmeasured until it has been checked. Keep unmeasured points outside UNR exclusions.
- Coverage numbers are a tool's own. What counts as a line, a branch, an expression or a toggle differs between tools and versions, and so does the file that holds them. An adapter reads one tool's file at the versions it was checked with, the report names that version, and a change of version is a reason to look at the denominators again before the numbers are compared with older ones. The UVM examples of the corpus showed this on 2026-11-30: Verilator 5.054 names the bins of a covergroup in its coverage file differently from what examples written for 5.052 expect (see "An additional check with UVM").
- The cost of coverage. Collecting coverage slows runs down and the files can be large. M3 measures the time and the size on the corpus before the defaults for keeping coverage files are set.
- Third-party sources in the acceptance corpus retain their own licences. For example, the SoCLib sources under LGPL-2.1-only stay in lsi-verification-handbook. The project licence matches the `LICENSE` files of kirimasim at `8310cb83` and lsi-verification-handbook at `2a9aa2f`. [Project licence](../LICENSE)
- A run executes the scripts named by the plan and the commands chosen by the configuration with the user's permissions. Review both before a run. There is no setting that loads a local Python adapter. [Review F14](notes/review-2026-12-24.md) · [Decision and checks](notes/runner-boundary-proposal.md)
- WCP is young. Surfer's release notes name some of its messages (greetings, required since 0.4.0; `add_scope`, `add_scope_recursive` and `waveforms_loaded` in 0.4.0; `set_cursor` before 0.6.0), but its whole list of commands, its framing and its default port are not confirmed for this plan, and the protocol may change. The proposal of `view` records the Surfer version it was written against, and a test runs the client against a small WCP server written in the test, so that CI needs no Surfer.

### Local GitLab CI

- Conflicting CI results. GitHub supplies the public merge and release checks. GitLab supplies local acceptance evidence. If they disagree on a SHA, match the OS, tools, seeds and limits and rerun. Keep L2 acceptance open until the difference is explained.
- Offline Runner. Record the SHA and attempt of a pending or interrupted job. Rerun the same SHA on the matching OS when the worker returns and keep the interrupted attempt identifiable.
- Versions and capacity. Record the server, Runner and simulator versions with acceptance evidence. Safe parallelism, timeouts, disk usage, restore duration and the JUnit view on the intended machines are not confirmed. Measure these in L1 and L2. Assign patch ownership and set the frequency of smoke runs and restore drills.
- History. Keep CI artifacts for 30 days and up to 10 GiB of acceptance records. Back up GitLab outside the VM each week. Archive the runs needed for M4 in backed-up storage before CI artifacts expire. Retrieve them by commit SHA and pipeline ID. Include `report.xlsx` from M2.

### Open points for the proposals

The review of 2026-12-01 found these points that the plan leaves open. Each is decided in the proposal named, by the maintainer.

- M0. The rules for contributors say which sources may be read. Surfer is under the EUPL-1.2, a copyleft licence. Whether the WCP client of `view` may be written from Surfer's source, or only from its documents, is decided there. Decided on 2026-12-01: code under the EUPL is not read, and the client is written from Surfer's documentation and its behaviour.
- M1a. A Seeds cell of `17` is a count. A list of one seed has no form in a cell or in CSV, and `plan export --xlsx` must write one that reads back (M1d). Decided on 2026-12-01: a list is written in brackets, `[17]` or `[4; 9]`.
- M1a. `.` and `..` fit the characters allowed in a test's name. Two names that differ only in case share one directory on the default file system of macOS. Decided on 2026-12-01: a name may not start with `.` or `-`, and two names that differ only in case are the same name.
- M1a. A seed written twice in a list would share the directory of the first. Decided on 2026-12-01: a seed written twice in a list is an error.
- M1a. The names of paths of the configuration file and the fields `{name}`, `{value}`, `{path}` and `{seed}` of `input_arg`, `param_arg` and `seed_arg` share one form. There is no way to write a brace itself, and it is not said whether a name inside quotes in the Args cell is replaced; `make_plan.py` writes `'{uvm_home}'` in quotes. Decided on 2026-12-01: `{name}`, `{value}`, `{path}` and `{seed}` are reserved, `{{` and `}}` are braces themselves, and names are filled after the Args cell is split, inside quotes too.
- M1a. A test whose `cpus` is more than `-j` can never start. Full-width characters are reported, but the check of the plan lists them neither as an error nor as a warning. Decided on 2026-12-01: `cpus` above `-j` is an error before any job starts (M1b), and full-width digits or separators where a number, list or name is needed are an error.
- M1a. What a relative path in the configuration file is relative to, and where the tool finds the project's file and the personal one. Decided on 2026-12-01: a relative path is relative to the directory of its file; the project's file is `kirimasim-regress.toml` in the plan's directory or the nearest parent; the personal one is named by `KIRIMASIM_REGRESS_CONFIG`, or else is `~/.config/kirimasim-regress/config.toml`.
- M1b. A run that writes to its log without end can fill the disk before its time limit. The log has no limit of size. Decided on 2026-12-01: `[run] log_limit` of the configuration, 1 GiB by default; an attempt that reaches it is ended and recorded as error.
- M1b. Each job starts in its own session, out of reach of a CI runner that ends the tool's process group. If CI kills the tool before its grace period ends, the jobs stay. The grace period has to fit inside that of CI, and L2 tests a cancelled job. The mechanism on macOS is not confirmed (see "A job is ended with every process it started"). Decided on 2026-12-01: the tool handles SIGTERM as an interrupt and ends every process of each job by the mark in its environment; CI must wait longer than the grace period before it kills.
- M1b. A runner script has no field that turns waveforms on, so a rerun with waveforms of a script test is not defined. The plan's rule that removes the large files of passing runs has no field either. Decided on 2026-12-01: the field `wave_arg` gives the arguments of a diagnostic rerun.
- M1b. The variables that a job inherits from the shell, such as `VERILATOR_ROOT`, can change a result and are not recorded. A list of names to record could be kept in the configuration file. Decided on 2026-12-01: `[run] record_env` of the configuration names the variables whose values are recorded; none by default.
- M1c. A test with a `known_issue` that fails in any way is a known failure, so a new fault in that test is hidden. Which classes it covers, and its place in the table of item verdicts, are not given. Decided on 2026-12-01: `known_error`, a pattern, names the first error that a known failure has; another class or another first error is a new failure.
- M1c. A selected test with a `skip` reason is not run, which gives exit code 1, so a plan with a skipped test never returns 0. Decided on 2026-12-01: `run --allow-skipped` lets skipped tests leave the exit code 0, as `run --allow-known` does for known failures.
- M1c. The tests of a failed build are not run, so their items are "not run". kirimasim, which has no separate build, gives fail with the reason "build" for the same fault. Decided on 2026-12-01: the tests of a build that failed on an error of the sources are fail with the reason "build failed".
- M1c. Whether the coverage goals of a run without `--coverage` are "not measured", and fail their items, or are not checked. The exit codes say "applicable required goals" without defining them. Decided on 2026-12-01: without `--coverage` the goals are not checked, the summary says so, and the exit code does not change.
- M1c. Which element of `junit.xml` each class and a known failure take,, and how a failed build shows there. Decided on 2026-12-01: a known failure is a `failure` (with `--allow-known`, `skipped`) whose message names the issue; a failed build is a `failure` of the test case `<build>/build` and of its tests.
- M1c. The first error of a runner-script test. The runner's output often names only a file: for `local-cordic` it says "build failed; see" a build log under `out/`. M1e asks the report for that first error. Decided on 2026-12-01: when the first message names a file with "see", the tool adds the first line with "error" from that file in the attempt's `out/`.
- M1e. Decided on 2026-12-04. For a corpus plan that records the runner seed, use `make_plan.py --record-seed`. It writes a one-element `seeds` list and `seed_arg = "--seed={seed}"` for profile-aware runners. [Seed recording](notes/m1e-corpus-seed-proposal.md)

## Why it is designed this way

The main decisions of this plan, each with the reason it was made (2026-11-29 and 2026-11-30).

### A repository of its own

- The tool should drive other simulators too, including the commercial ones used at work. kirimasim's repository does not run commercial simulators or hold their output, so the tool cannot live there.
- Its dependencies (openpyxl and later ones) then do not touch kirimasim's dependency rules or its C++ build, and a Python tool gets a light CI and its own releases instead of kirimasim's four build presets and approval records.
- kirimasim's test suites are already separate repositories (kirimasim-tests, kirimasim-uvm-tests); this follows the same split. kirimasim keeps only what the tool reads: stable, versioned outputs (kirimasim P10).

### Simulators as external commands, through adapters

- The tool must not change what a simulator does, and a simulator must know nothing of tests (kirimasim's rule "Do not put knowledge of the test suite in the simulator"). Reading only documented outputs keeps both true.
- An adapter per simulator keeps the rest of the tool the same for every simulator, so that results from different simulators can be compared.
- Runner-script tests exist because many verification repositories already have a runner per test that builds, runs and judges by itself; running those scripts reuses their judging instead of rewriting it.

### Excel as the master of a plan

- Verification plans have been written in Excel, and a table is easier to read than a text file: hundreds of items fit on a screen, filters and sorting work at once, people who do not write software can review it, and columns for owners, approval and colour coding fit a team's own practice.
- So Excel is read from M1a, the first part of M1, and the plan's model is made for the workbook first. A company's own layout is read through a mapping file instead of being rearranged, and the generic layout is the built-in mapping. openpyxl is therefore needed from the start.

### A generated TOML copy beside the workbook

- git can store a workbook but treats it as binary: a diff shows only that the file changed, and two people's edits cannot be merged. Reviewing who changed which item's pass rule is part of verification, so a readable diff is needed.
- TOML rather than JSON: one value per line with few brackets and quotes makes the diff easier to review, and the tool can write comments (each item's ID and title) that show at once which item a change belongs to. JSON allows no comments.
- TOML rather than YAML: Python's standard library reads TOML (`tomllib`, Python 3.11 and later), while YAML needs a new dependency, and the implicit typing of YAML 1.1, which PyYAML follows (`no` read as false, `010` as octal), can change a plan's meaning without anyone noticing.
- The TOML copy beside a workbook is generated, never edited: a hand edit would make the two files disagree, and a comment written by hand would be lost the next time the file is generated. Notes that should last go in the workbook's Notes column, which the TOML copies.
- A TOML plan without a workbook is different: it is the plan itself, written and edited by hand, so its comments stay (see "A plan without Excel").
- The TOML can be turned back into a workbook (`plan export --xlsx`), to restore one that git cannot or to move a TOML plan to Excel. It is not a way to carry edits made in the TOML back to a workbook: that would make two masters, and the workbook's formatting would be lost. A blank argument cell inherits its default. Export refuses a test's empty `args` or `wave_arg` list when the corresponding default supplies arguments. It names the test and field and preserves any existing destination.
- Deterministic output, so that a diff shows only real changes and not reordering; the digest of the plan's content in the header, so that the copy, the workbook's content and a regression's record can be matched. The digest is not taken over the workbook's bytes, because saving a workbook again changes its bytes without changing the plan, and the check in CI would then fail for nothing.
- `plan check` in CI, because a person can forget to generate the copy again; without the check, the copy reviewed in git could differ from the workbook that is run.
- `plan dump` as git's text conversion, because a generic converter shows cell positions, while this shows items, tests, seeds and pass rules in item order. It is a local git setting and GitHub cannot use it; that is why the TOML copy is committed as well.
- Workbooks are not merged and the TOML is not merged by hand, because neither merge can be checked: the only safe way is to edit the workbook and generate the copy again.
- No Git LFS: a plan's workbook is small, and LFS would add a server-side quota and a client setting for no gain.

### JSON only where tools write plans

- The standard library writes JSON but not TOML, so plans generated in bulk (for example by `examples/lsi-verification-handbook/make_plan.py`) are written as JSON. TOML is still offered there for people who want to read the generated plan.

### The report as a copy of the plan's workbook

- Putting result columns beside each test's row lets a reader see a plan item and its results on the same line, in the file they already know. The original workbook is never changed, so a run cannot damage the plan.
- A company's own report format is still filled from its template through a mapping file, because report formats are fixed by teams and customers.

### Why openpyxl for Excel and CSV for plain tables

- Using openpyxl for `.xlsx` files saves the project from implementing Office Open XML. It is required rather than optional because teams keep their verification plans in workbooks, and a missing optional package must not be the reason that a plan cannot be read. CSV stays for a plain table exported from another tool.

### lsi-verification-handbook as the first corpus

- It is large (166 configurations, thousands of simulations per run), it has a real failure (`local-cordic`, kirimasim #144), and its own runner gives every job's result, so the tool's classification can be compared job by job against a known answer on both Icarus Verilog and kirimasim.

### What is counted as a pass, and what is not

- A skipped test, a known failure and a test that was not selected are shown apart and never counted as passes, because a report that folds them into the passes cannot be used to decide that verification is complete. The corpus's own runner follows the same rule: a part of a plan that passed is not read as the whole plan passing.
- A failed or timed-out test is not run again to make it pass, because a pass after a retry hides a test that does not give the same result twice. A rerun is recorded beside the first run.
- A known failure names its issue, so that the entry can be taken out when the issue is closed. A known failure that passes is reported for the same reason.

### Two time limits for runner scripts

- A runner's own option limits one command inside the runner, and the tool's limit covers the whole test. Passing the test's limit to the runner's option would change what the runner does, and would leave the whole test without a limit.

### The same seeds unless random ones are asked for

- A count of seeds gives the same seeds each time, so that two regressions can be compared run by run and a report can be made again. Random seeds find more, so they can be asked for, and the seeds that were drawn are recorded.

### A job is ended with every process it started

- A runner can start a child in another session and exit before the next scan of the process table. Even repeated scans can miss that child. M1b must show on Linux and macOS how the backend retains ownership through that transition. On Linux a dedicated subreaper per job can adopt orphaned descendants and reap children until none remain. On macOS the backend must likewise account for a new session after the parent exits. M1b does it on both systems with a mark in the environment of each job, `KIRIMASIM_REGRESS_JOB`, which every descendant inherits: it finds the marked processes in `/proc` on Linux and with `ps -x -E -ww` on macOS, and kills them until none is left ([M1b proposal](notes/m1b-proposal.md)). Its tests passed on macOS 27.2.1; Linux is checked by CI. If cleanup cannot be verified, stop scheduling, record a cleanup error and mark the regression incomplete. [Linux subreaper](https://man7.org/linux/man-pages/man2/PR_SET_CHILD_SUBREAPER.2const.html)

### Coverage only from runs that passed, and each kind by itself

- A goal that a failing run reached was not reached by correct behaviour, so it is not counted. The kinds have different denominators, and one number made of them shows the completion of none. Both rules are those of lsi-verification-handbook's method documents; the tool keeps them, so that its reports can be read with the same method.
- Named goals from the log come first (M3a) because they need nothing from a simulator. Coverage goals for each item then work with Icarus Verilog, and with kirimasim before its P5.
- Exclusions are written in the plan and not in a tool's own file, so that who excluded what, and why, is reviewed in the same diff as the rest of the plan.

### Exploring seeds from one recorded master seed

- A regression with new seeds can be run again only when its seeds are known. The recorded master seed, test name and seed index reproduce each seed, even at a different `-j`. To replay exactly the work completed under a wall-clock limit, use the saved seeds.

### No GUI of its own

- Teams already look at Excel and at their CI, so the results go there: the report in a workbook, the JUnit view and the Markdown summary.
- A web server would need authentication, a host, care that design information does not leak, and upkeep.
- The outputs are files with numbered schemas, so a GUI can be added later without changing the tool.
- What was missing is the state of a running regression, which matters most for a long one. The terminal shows it from M1b.
- Waveforms are shown by an existing open-source viewer, Surfer, which `view` opens at the failure through its control protocol (WCP). The tool draws nothing itself, and needs Surfer for nothing else.

### A shared report, written by the tool

- Teams look at shared Excel files, so the report goes there. The plan's own workbook is not written to: that would break the digest and the check against its TOML copy, and an automatic writer would edit it alongside people.
- Copying report files from CI needs nothing new. Updating a shared workbook in place needs credentials and a link to the service that holds it, so it waits until it is needed.

### Settings files are named in the plan

- A register settings file decides what a test does, so it is part of the test: it is named in the plan and reviewed with it, not given on the command line of one run.
- Its content is recorded by its SHA-256, because a file that changed under the same name would otherwise look like the same test.
- The plan says how a file reaches the test, because testbenches differ: some take a path in an argument, and others read a fixed file name.
- A value of a test has a column of its own, because a value in the Args cell is only text. In its own column it is reviewed as a value, passed by one rule and shown in the results.

### Three places for settings

- Arguments alone would make a long command line for each environment, kept in CI settings and shell scripts where it is neither reviewed nor easy to repeat.
- Environment variables alone would hide what is in effect, and the tool does not record the whole environment, which can hold secrets.
- A path of one machine in a plan would tie the plan to that machine. So the plan names a simulator and the configuration file says where it is.

### UVM is judged by its log

- UVM ends with `$finish` whether a test passed or failed, so no exit code can judge it. The rules forbid its error messages and require its summary.
- The summary is required because a log without errors is also what a run leaves when it stops early.
- The library's place has a name in the configuration file, because a build needs it on its command line and a plan must not hold a path of one machine.

## Approvals this plan needs

1. This plan.
2. On 2026-11-29 the maintainer approved the Apache License 2.0 with LLVM Exceptions (`Apache-2.0 WITH LLVM-exception`) for this repository. [Licence text](../LICENSE)
3. The rules for contributors and AI assistants (M0). On 2026-12-01 the maintainer approved the texts of `CONTRIBUTING.md`, `AGENTS.md` and `CLAUDE.md` in the [M0 proposal](notes/m0-proposal.md), with issues only from outside and code under the EUPL not read.
4. Each new dependency:
   - On 2026-11-29 the maintainer approved openpyxl and made it a dependency that the tool needs from the start: Excel plans are read from M1a, and M2 writes Excel reports. It requires et_xmlfile. The versions reviewed were openpyxl 3.1.5 and et_xmlfile 2.0.0, both under the MIT licence.
   - On 2026-11-29 the maintainer approved GitLab EE Free and GitLab Runner as development dependencies for stage L. The versions reviewed were 19.6.2 and 19.6.1 respectively. Check supported patches at installation and record the versions used.
   - M2 uses the standard library to preserve the existing drawing parts of copied workbooks.
   - On 2026-12-01 the maintainer approved ruff 0.17.6 as the lint tool of CI, with the rules E4, E7, E9 and F, a dependency of development only, and setuptools 84.2.1 as the build backend, a dependency of building only, both as the M0 proposal reviewed them. The same approval set openpyxl to `>=3.1.5,<3.2`.
   - On 2026-11-30 the maintainer approved Surfer, as recommended with kirimasim's P13, as a program that `view` starts or connects to. It is not a Python dependency, and the tool runs without it. Its licence is the EUPL-1.2. The version reviewed was 0.6.0, released on 2026-02-12; the proposal of `view` records the version it is written against.
   - On 2026-11-29 the maintainer selected Slurm for M5. The proposal reviewed 26.11.0. Choose the installation version and approve the backend design after M4.
5. The formats of the plan file, the report mapping and the configuration file, as each milestone fixes them. On 2026-12-13 the maintainer approved the formal manifest `kirimasim-regress.formal/1` and its rules (M8, see "Formal verification").
6. The classes of the kirimasim adapter, the tool's own exit codes and the names of the commands (M1). On 2026-11-29, the maintainer chose that the tool uses the latest main of kirimasim.
7. The form of the coverage goals and of the exclusions, and the rules for counting and merging coverage (M3); how exploring seeds are derived, and the rounds (M1 and M4).
8. On 2026-11-29 the maintainer approved the placement, name and exit criteria of stage L and the use of `.gitlab-ci.yml` for the shared M0 checks and M1e acceptance regression. Once local CI is in service, GitHub remains canonical. Push the same commit from the development machine to GitHub first and GitLab second. Compare both `main` SHAs and the GitLab pipeline SHA. If GitLab is offline, record the outstanding SHA and retry after recovery. On 2026-11-30 the maintainer also approved the division of work between GitLab and the cluster scheduler: one CI job starts one regression, and the tool's local pool or its M5 backend places the tests.
9. On 2026-12-01 the maintainer approved proposing, for a later milestone, measured values in the results and the report, and rules of the plan that judge a value against a range or a tolerance (see "Analog simulations with SPICE"). The milestone and the forms are decided in that proposal.

## Review record

On 2026-11-29 the plan was reviewed against kirimasim at `322eafd` (CLI.md, CODEGEN_SPEC, the reference manual and the plans of P8 to P11), lsi-verification-method at `2a9aa2f` (the registry, `tools/run_regression.py` and `tools/run_kirimasim_examples.py`), openpyxl 3.1.5, git 2.43.0, and the source of the UVM library (accellera-official/uvm-core at `78c0654`). The existing unit tests were run; no simulation was run.

Corrected:

- The `forbid` pattern `UVM_FATAL` of the examples would fail every UVM test, as it finds the summary line `UVM_FATAL :    0`. The examples now use patterns that leave the summary out.
- The draft passed the whole-job limit to the runner through `timeout_arg`. The plan now has separate `timeout` and `command_timeout` fields for the job and its individual commands.
- The header of the TOML copy held the SHA-256 of the workbook's bytes, which change on every save. It now holds the digest of the plan's content.
- The text conversion for git named `*.xlsx`. A workbook that is not a plan would stop `git diff`, so the pattern now names the plan workbooks only, and the mapping file is named in the command.
- The exit codes of kirimasim lacked 130, and no class was given for each code. A draft table now gives the classes.
- The kirimasim adapter read a result file that kirimasim does not write yet. The plan now says what the adapter uses until then.
- The Verilator adapter was named in the principles and had no milestone. It is now in M3.
- "M2's plan import" did not match the milestones, and `requirements.json` is not only in the SoC examples: 170 examples have one. The paragraph now says which milestone uses which example.
- The direction of Priority, the meaning of a count of seeds, and where a runner script runs were not stated. They are now.

Added: principles 6 and 7; "Where it runs"; the table of columns and how cells are read; "Seeds"; "Checking a plan"; the rules for runner scripts (root, output directory, environment, JUnit); checks before a run, selection, process groups, failed builds and the keeping of files in "Running"; the classes of items, known failures and the pass rule in "Judging"; "Outputs of a regression" with the tool's exit codes; the summary and reference sheets, the limits of openpyxl and text cells in "Report"; "Command line"; the columns "Used from" and "Until it exists" in the table of what kirimasim provides, with the answer to kirimasim's review; "Risks and open questions"; four reasons in "Why it is designed this way"; and the dependencies of openpyxl in the approvals.

Not confirmed:

- The Linux and macOS shutdown guarantees in “Running” still need the M1b acceptance tests.
- Saving a workbook in Excel, the encodings of its two CSV forms, date conversion of text such as `1-3`, stored formula values and lock file names have not been checked in Excel for this review.
- Whether kirimasim ends in a defined way on SIGTERM is not stated in its CLI.md; the plan relies on SIGINT only.

A second pass on the same day added code coverage, functional coverage and random verification, which the plan had only as "coverage goals" of M3 and as seeds. It was checked against kirimasim at `0770ae0` (ASSERTION_COVERAGE_SPEC, whose two sections on coverage are not written yet; RANDOMIZE_SPEC, which has only headings; SYSTEM_TASKS 13; CLI.md) and against lsi-verification-method at `2a9aa2f` (the five method documents named in "Coverage and random verification", and the examples named for M3 and M4).

- Added: "Coverage and random verification"; the master seed in "Seeds"; the conditions under which "the same seed" is compared in "Judging"; the coverage files and the list of failed seeds in "Outputs of a regression"; the coverage and seed sheets in "Report"; three commands; M3 in three steps and more in M4; four rows in the table of what kirimasim provides; two entries in "Out of scope"; three risks; two reasons.
- Found: kirimasim plans no code coverage of the design. It is listed as a need and as a risk.
- Not confirmed: what Verilator and Icarus Verilog measure, beyond what the corpus's examples use with Verilator 5.052, was not looked up; the plan states only what those examples do.

A third pass on the same day brought the plan in line with kirimasim at `4c1f661`, where P10 M1 was approved after the first pass: the result file is approved and not implemented yet; the option that counts `$error` is `--fail-on-error`, off by default, and the adapter passes it unless a build says otherwise; the classes of exit code 2 use the stages and kinds of the result file; SIGINT is sent once. The maintainer's choice to propose code coverage in kirimasim was recorded, with what this tool asks of it. Nothing was pushed to kirimasim: its proposal is written there, by its own rules.

A correction on the same day: the first pass named the licence of kirimasim and lsi-verification-method as the Apache License 2.0, from the first lines of their `LICENSE` files only. It is the Apache License 2.0 with LLVM Exceptions. "Risks and open questions" now says so.

This review specified how coverage goals affect the exit code, when shutdown is complete for a child born in a new session, and where each numbered attempt writes its files. The plan generator now tests the seed bounds and round-trips descriptions through JSON and TOML. Generating both formats from the corpus at `2a9aa2f` gave identical plans with 139 examples and 166 configurations. The run linked in “Acceptance corpus” confirms the CI figures and the trigger.

A later check used kirimasim at `5e41c1d1`, the latest main on 2026-11-29. It confirmed the P10 M1 result file, the effect of `--fail-on-error`, and the exit codes when writing the result fails. A simulation that reports `$error` before a run-time error exits with code 2 and keeps the earlier message in `first_error`. At corpus revision `2a9aa2f`, all 166 generated jobs matched the reference job list for both smoke (seed 17) and nightly (seed 19).

A reading of the plan against its Japanese version and the other documents corrected the following. The reasons for fail now include the "unsupported" and "resource limit" reasons of the kirimasim table. M6 features that use P9 wait for it, as those that use P11 do. The field list of runner scripts includes `junit_skipped`. A sentence on function coverage stood between the FIFO example and its link; it now says how function coverage differs. The Japanese text of the priority column, the same-seed comparison, the TOML comments and the corpus revision now says what the English says.

The tag v0.3.0 of kirimasim points to `f0abaff`, the release of 2026-11-27, whose CLI.md has neither `--result` nor `--fail-on-error`. The checks that this plan recorded as made in 0.3.0 were made at `5e41c1d1`, 78 commits later, whose project version is still 0.3.0. On 2026-11-29 the maintainer chose that the tool uses the latest main of kirimasim. "Judging", "Acceptance corpus", "What this tool needs from kirimasim" and "Risks and open questions" now say so, and the fallback for a kirimasim without P10 M1 is removed. Checked against kirimasim `f0abaff`, `6b45c57`, `3a11271` and `5e41c1d1`, and the workflow `kirimasim.yml` of lsi-verification-method at `2a9aa2f` with its runs on 2026-11-29.

M1b and the command table now name the rerun with waveforms in the same regression, as the M1b check of `junit.xml` uses one.

The handoff note is removed. The milestone table now holds the M1 criteria that only that note had: how M1b tests cleanup, a parallel job and a same-seed rerun; the checks of M1c on the latest main; the same bytes in M1d; and what M1e compares and records.

On 2026-11-29 the maintainer chose that plans are read from Excel from the start, with openpyxl as a required dependency. M1a now reads workbooks through mappings, with the generic layout built in, and applies the rules for reading cells. M1d keeps the version control of workbooks. M1e also runs the corpus from a workbook that `make_plan.py` writes. "Where it runs", "Verification plan", the milestone table, "Acceptance corpus", "Risks and open questions", two reasons and the approval of openpyxl now say so.

A new section, "A plan without Excel", says that a team that does not use Excel can write its plan in TOML alone, by hand. Such a TOML file is the plan itself, not a copy, and the rule that the TOML copy is never edited applies only to the copy beside a workbook. A figure and a table compare the two ways.

On 2026-11-29 the maintainer chose that a workbook can also be written from a plan. `plan export --xlsx` (M1d) writes the generic layout from a TOML, JSON or CSV plan, for a workbook that git cannot restore, a move to Excel, or a generated plan. A workbook written from a TOML copy must read back as the same plan and give the copy again byte for byte. The new workbook becomes the master; writing into a team's own layout is left to M2.

On 2026-11-29 the maintainer chose to have no GUI of its own for now. M1b shows the progress of a running regression in the terminal, and a static HTML report without a server is a candidate for the proposal of M2 or M4; a web server or dashboard stays out of scope.

On 2026-11-30 the maintainer chose how the status reaches a shared Excel. The tool writes the report of each regression, and CI places it in a shared folder (M2); the plan's own workbook is never written to. Updating a shared workbook in place is proposed only if that is not enough.

A review on 2026-11-30 removed what the decisions of these two days had left behind. The kirimasim table no longer says "on supported versions", and the answer to kirimasim's review says that M1c requires P10 M1. The sentence on a missing result file moved to the bullet on `--result`. "A plan without Excel" says which commands a TOML plan does not need. The M1b and L2 rows name the JUnit check of "Outputs of a regression", which L2 runs in a GitLab job. The dates at the top and above the reasons cover both days.

On 2026-11-30 the maintainer approved the division of work between GitLab and the cluster scheduler that the local CI note proposed: one CI job starts one regression, and the tool places its tests through the local pool or the M5 backend. The note, the approval entry, the FAQ, the glossary and the figure now say so.

Five figures were added on 2026-11-30: the loop in which a team uses the tool, the milestones with what each waits for, how a run and an item get their verdicts, how a job is ended, and the counting of coverage in the FIFO example. "Outputs of a regression" gained the directory as a tree, and "Report" an example of the report's rows.

On 2026-11-30 the maintainer chose that a test names its settings files in the plan, most often a register settings file. A new section, "Settings files of a test", says how the files are written by kind, how one reaches the test (in an argument, or as a copy under a fixed name), that a missing file is an error before the test starts, and that each attempt records the file's SHA-256. M1a reads them and M1b gives them to the tests.

On 2026-11-30 the maintainer chose that settings come from three places: the plan for what to verify, a configuration file for how an environment runs it, and arguments for one run. A new section, "Settings of an environment", gives the two levels of the file, the order in which they override, the error on an unknown key, and the record of the settings in effect in `regression.json` and `run --list`.

A figure now shows the three places and what is recorded, "Settings files of a test" shows the column of a workbook, and the README has a section "Where settings come from".

On 2026-11-30 the example generator gained the workbook, as plans are read from Excel from the start. `make_plan.py` writes `.xlsx` with openpyxl 3.1.5 in the draft of the generic layout: the sheets `plan` and `defaults`, and a new sheet `about` for the plan's own fields, which "Excel layout" now names. At corpus revision `2a9aa2f` the workbook reads back as the same plan as the JSON, with all 166 tests. The README's example writes the workbook.

`make_plan.py --headings ja` writes the same workbook with the Japanese headings of the column table. A workbook with either set of headings reads back as the same plan.

On 2026-11-30 the maintainer chose how the values in a workbook reach a test. A new section, "Parameters of a test", gives a test's own values, such as a mode number, a column each and a rule that passes them (`param_arg`). "Settings files of a test" now says that the test receives an absolute path while the results record the path relative to the plan's root. "How the testbench receives them" shows the testbench's side with `$value$plusargs`.

On 2026-11-30 the maintainer chose what UVM tests need. A new section, "UVM tests", gives the pass rules (forbid the error messages, require `--- UVM Report Summary ---`), checked against uvm-core at `78c0654`, where `die` ends a simulation with `$finish`. A parameter in `defaults` applies to every test. The configuration file names a path that differs between machines, and a plan writes it as `{uvm_home}`. The first error of a run that fails on a pattern is the first line that matches one. At corpus revision `2a9aa2f`, 15 entries take the place of the UVM library as `--uvm-home`, and all of them use Verilator, the three aggregates through their children.

On 2026-11-30 the maintainer chose to run the corpus's UVM examples as an additional check after M1e. "An additional check with UVM" names the eight examples, what the check needs and when it is met. `make_plan.py --examples uvm` writes their plan, and its eight tests are identical to the jobs of `run_regression.py --list` for the same examples. The section records a run of the eight by hand: six passed, and two failed on covergroup bins with a Verilator newer than the corpus pins.

On 2026-11-30 the maintainer asked for a plan of working with the Surfer waveform viewer, here and in kirimasim, where it is proposed as P13 ([plan](https://github.com/kurochan001/kirimasim/blob/main/docs/notes/p13-waveform-viewer-plan.md), at `66d788e6`). "Triage" now opens a failure in Surfer through WCP, with the command `view` in M6, and the comparison of two runs opens both waveforms. The table of what this tool needs from kirimasim gains two rows, and "No GUI of its own", "Out of scope", "Risks and open questions" and the approvals say how Surfer is used. `view` needs nothing of kirimasim beyond P10 M1. Not confirmed: WCP's command names and Surfer's current version.

Later the same day kirimasim approved P13, at `11a2d32d`, with its order and the reading of Surfer's source. The table of what this tool needs from kirimasim says so, and the approvals record Surfer 0.6.0 as the version reviewed. The risk on WCP names the messages that Surfer's release notes give.

The two failures of the UVM examples were looked into on 2026-11-30 by reading the examples' checks, the coverage files that Verilator 5.054 wrote and the change notes of 5.054. They come from the names and keys in the coverage file, not from the counts. With Verilator 5.052, taken from Homebrew's bottle, both examples pass on the same machine.

The six other UVM examples were then run with Verilator 5.052 too, and all eight pass with it. From this, "How coverage is counted" gained a rule: an adapter reads a coverage file only of the versions it was checked with, and gives "not measured" for another. M3b reads both forms of Verilator's file, and a named path can stand in `env` and `path`. The additional check uses the Verilator that the corpus pins, 5.052 at `2a9aa2f`, and moves to a newer one with the corpus: the form of 5.054 is expected to continue, so the corpus's two examples are to accept it.

On 2026-12-01 the plan was read again against kirimasim at `6703a5b0`, the latest main. On 2026-11-30 kirimasim proposed code coverage of the design as P12 (`ce62a55b`). It placed P12 after P4's exit and P8 M1, not after P5.5, and split P10 M2 into M2a, the file with the kinds of code coverage, and M2b, which adds the functional kinds (`8f4ced23`). "What this tool needs from kirimasim", "What this tool asks of a code coverage in kirimasim", the coverage tables, M3b, the risks, the glossary, the FAQ and the figure of the milestones now say so. A SIGINT while kirimasim compiles ends it with no code 130 and no result file (SCHEDULER_SPEC 16.2), and "Running", the table of classes and the FAQ now say so. Added from CLI.md: a saved design that runs many times with `--dump-sir=1` and `--load-sir`, whose use M1c decides; slang's limits on elaboration at code 2; code 6 while compiling and at `vpi_load`; the time and the paths of waveforms in the result file. Added from the P11 plan: the scope of its digests for two RTL versions. Corrected: kirimasim's CHANGELOG dates the 0.3.0 release 2026-11-27, and 2026-11-26 was the date of the GitHub release in UTC; kirimasim lists only FST, not VCD, as not confirmed with viewers; `--result` is defined in CLI.md 2.3.

The same day the plan was read again against lsi-verification-method at `2a9aa2f`, which is still its main. Corrected: the corpus's `requirements.json` files give no minimum count of hits; a goal is a name, met when a passing run reaches it once. The runners write the `COVER` lines to the logs of their cases, not to their standard output, and credit only passing functional cases; 135 of the 139 Icarus Verilog examples have such a file. M3a now says so. The nightly job at `2a9aa2f` that stopped in its environment step ran again on 2026-11-30 and passed the eight UVM examples with Verilator 5.052, so "An additional check with UVM" and the example's guide now name it as a reference. Added: the scheduled run of 2026-11-30 at kirimasim `4f29ce63`, which has P10 M1, as the newest reference for M1e; the corpus's pin of Icarus Verilog (commit `ca6b8d3`, version 14), which the hand run of two tests with Icarus Verilog 12.0 did not use; and that the three aggregates among the UVM entries use Verilator through their children.

The plan that `make_plan.py` wrote had no time limits: no `timeout` and no `command_timeout`. Its jobs would have had no limit, and each runner would have used its own default for a command, 10 s for most, where the kirimasim smoke job gives 70 s. So M1e could not have found a timeout where the reference runner reports one. Each test now has the job limit of `tools/run_regression.py`, 10800 s, and `make_plan.py` takes the options of that runner for the limits of a reference run. `--child-timeout` and `--build-timeout`, for which the plan has no field, go into the arguments of the runners that take them, as that runner passes them. With the options of the kirimasim smoke job, the 166 tests are identical to that runner's jobs with the same options, counting the `--timeout` that the tool passes from `command_timeout`; the 8 UVM tests are identical with the options of the nightly job.

`make_plan.py` now refuses text that a workbook would not give back as it was written. With openpyxl 3.1.5, a cell with U+FFFE or U+FFFF was saved without an error and the workbook could then not be read, a carriage return came back as a line feed, and text longer than 32,767 characters came back cut. No entry of the registry at `2a9aa2f` has such text.

`make_plan.py` now stops when an example it selects takes a runner option that it does not write, such as `--python`, which `tools/run_regression.py` passes to every runner that takes it. Without this, a change of the registry could make the plan differ from that runner's jobs without a word. It also stops when the registry has no example of the set, where that runner reports an empty execution plan. At `2a9aa2f` the plans are the same as before.

A review of the whole plan on 2026-12-01 found points that the plan leaves open: in the rules for contributors, the plan's format, running, judging and the outputs. They are listed in "Open points for the proposals" with the proposal that decides each. Nothing of them is decided here.

`make_plan.py --examples spice` writes the plan of the seven examples of the corpus that run ngspice, alone or with Icarus Verilog or Verilator. At `2a9aa2f` its 7 tests are identical to the jobs of `tools/run_regression.py --list` for the same examples, with the smoke profile and with the options of the nightly job, whose run of 2026-11-30 passed all seven.

A new section, "Analog simulations with SPICE", says how a SPICE simulation runs as a runner-script test: corners as tests with parameters, netlists and models as settings files, Monte Carlo seeds through `seed_arg`, and `timeout` for an analysis that does not end. It also says what the tool does not do for analog simulations. The FAQ answers the same question.

On 2026-12-01 the maintainer approved proposing, for a later milestone, measured values in the results and the report, and rules of the plan that judge a value against a range or a tolerance. "Analog simulations with SPICE", the approvals and the FAQ say so.

On 2026-12-01 M0 was proposed in `docs/notes/m0-proposal.md`: the licence in each file, the package with its command, the checks before a push and in CI, and the full text of `CONTRIBUTING.md`, `AGENTS.md` and `CLAUDE.md`, each with a recommended choice.

On 2026-12-01 the maintainer approved every recommendation of the M0 proposal. The approvals of the rules, of the lint tool and the build backend, and the decision on code under the EUPL are recorded.

The M0 proposal called the rules E4, E7, E9 and F ruff's default rules, which was not checked. The default of ruff 0.17.6 is wider. The four groups are written in `pyproject.toml`, and the proposal and the approval of the lint tool name them.

M0 was implemented on 2026-12-01, one purpose per commit: the lines of the licence, the package with its command, `tools/check_docs.py`, `tools/local_ci.py`, the workflow of CI and the rules. `tools/local_ci.py` passed on macOS (arm64) with Python 3.11 to 3.14. CI on GitHub had not run yet, as nothing was pushed.

On 2026-12-01 M1a was proposed in `docs/notes/m1a-proposal.md`: the model of a plan and its keys, seeds with a list in brackets, names, names in braces, the declared columns of parameters and settings files, the reading of workbooks, mappings and CSV, the configuration files, the errors and warnings of `plan validate`, and the JSON of a plan with its digest.

On 2026-12-01 the maintainer approved every recommendation of the M1a proposal. The six M1a points of "Open points for the proposals" record their decisions.

M1a was implemented on 2026-12-01. "Seeds", "Settings files of a test", "Parameters of a test", "Excel layout", "Checking a plan" and "Settings of an environment" now give the forms that the M1a proposal fixed. Not confirmed: the tests with workbooks saved by Excel, which need workbooks from the maintainer, and Python 3.15, which this machine does not have.

On 2026-12-01 M1b was proposed in `docs/notes/m1b-proposal.md`: runner-script tests from start to end, with tests that name a build recorded as error until M1c; a mark in the environment of each job, found in `/proc` and with `ps`, to end every process the job started, which a test on macOS 27.2.1 confirmed for a child in a new session that outlived its parent; SIGINT with 10 seconds of grace; `log_limit`, SIGTERM as an interrupt, `wave_arg` and `record_env`; the options of `run`; and the files of a regression.

On 2026-12-01 the maintainer approved every recommendation of the M1b proposal. The four M1b points of "Open points for the proposals" record their decisions.

M1b was implemented on 2026-12-01. "A job is ended with every process it started" now says how, and "Tests that are runner scripts", "Outputs of a regression", "Settings of an environment" and "Command line" give the forms that the M1b proposal fixed. On macOS 27.2.1 the tests of M1b passed, and with the corpus at `2a9aa2f` and the pinned Icarus Verilog (`ca6b8d376`), `run -j 8` passed all 166 configurations, as `tools/run_regression.py` did on the same machine, job by job. This is not the acceptance of M1e, which also compares timeouts and kirimasim. Not confirmed: Linux, until CI runs after a push.

On 2026-12-01 M1c was proposed in `docs/notes/m1c-proposal.md`: the adapters of Icarus Verilog and kirimasim with their commands, builds as jobs before their tests, the Icarus adapter's rule on `ERROR:` and `FATAL:` lines, the refined classes of kirimasim with a probe for P10 M1, and the six open points of M1c, with `known_error`, `run --allow-known` and `run --allow-skipped`. It rests on runs of Icarus Verilog `ca6b8d376` and of kirimasim `4f29ce63` on small modules.

On 2026-12-01 the maintainer approved every recommendation of the M1c proposal. The six M1c points of "Open points for the proposals" record their decisions.

M1c was implemented on 2026-12-01. "Judging", "Regression exit codes" and "Command line" now give what the M1c proposal fixed. `tools/check_simulators.py` ran small designs on Icarus Verilog `ca6b8d376` and on kirimasim `4f29ce63`, a local build of a commit of main: `$finish` passed on both; `$fatal`, `$error` and an undeclared identifier failed on both, with the reasons and first errors of the two tables. Not confirmed: kirimasim at the newest main, `6703a5b0`, and the 0.3.0 release, neither of which was run.

On 2026-12-01 M1d was proposed in `docs/notes/m1d-proposal.md`, and the maintainer approved every recommendation of it: the commands `plan export`, `plan check` (exit codes 0, 1 and 2) and `plan dump`, `plan export --xlsx`, the form of the TOML copy and of the dump, and a warning, not an error, for a stale copy at run time, which decides the open question "Two files for one plan".

M1d was implemented on 2026-12-01. "Keeping an Excel plan under version control" names the commands as fixed, and "Risks and open questions" records that a stale copy at run time stays a warning. The example of the dump in the M1d proposal now has the quoting that `plan dump` prints. With the corpus's workbook, workbook, copy, workbook and copy again gave the same bytes.

On 2026-12-01 M1e was proposed in `docs/notes/m1e-proposal.md`, and the maintainer approved every recommendation of it: the runs with Icarus Verilog against `tools/run_regression.py` and with kirimasim against the corpus's run at the same commit, kirimasim through the corpus's own commands as they are (which decides the question left to M1 in "Tests that are runner scripts"), the comparison at `4f29ce63`, and kirimasim's suites and the UVM check left for later.

The acceptance runs of M1e were made on 2026-12-01 on macOS, with the corpus at `2a9aa2f`, Icarus Verilog `ca6b8d376` and kirimasim `4f29ce63`, and are recorded in `docs/notes/m1e-acceptance.md`. With Icarus Verilog the 166 verdicts equal those of `tools/run_regression.py` on the same machine, at `-j 1` and `-j 8` and from the workbook; with kirimasim they equal those of the corpus's run 46333723447 at the same commit, at `-j 1` and `-j 8`, with `local-cordic` the one failure and kirimasim's verifier error as its first error. No process was left. Not confirmed: the newest main of kirimasim, and Linux.

On 2026-12-01 the maintainer accepted M1 on the record of its acceptance runs. Stage L, local GitLab CI, may start, as its approved proposal says. kirimasim's own suites as the first real user wait for a proposal of which suites.

On 2026-12-01 `docs/notes/m1e-suites-proposal.md` proposed which of kirimasim's suites the tool runs as its first real user: kirimasim-tests, one job for each of its 22,773 tests, against its nightly results at the same commits; kirimasim-uvm-tests when it publishes a reference for kirimasim. It awaits the maintainer's approval.

On 2026-12-01 the maintainer approved the M1e suites proposal: kirimasim-tests first, one job for each test from a plan that `examples/kirimasim-tests/make_plan.py` writes, with the `forbid` pattern for `KNOWN`, compared with its nightly at the same commits on this machine.

On 2026-12-01 the tool ran kirimasim-tests at `974102c` on kirimasim `5ae30099`, built on macOS, from the plan of `examples/kirimasim-tests/make_plan.py`, and `docs/notes/m1e-kirimasim-tests.md` records it. All 22,773 tests at `-j 16` (966 s), and chapter 21 at `-j 1`, gave the status of the suite's nightly run 46612025542 on Linux: 17,151 pass, 5,425 unsupported, 197 fail. The run also showed that the report of M2 has to summarize a plan of this size, and that the first error of a failure by exit code is the runner's last line. Not confirmed: the time on Linux.

On 2026-12-02 the maintainer approved 30 days for L2 CI artifacts, 10 GiB for the acceptance archive and a weekly GitLab backup outside the VM. [Local CI proposal](notes/local-gitlab-ci-proposal.md)

On 2026-12-02 L1 passed on GitLab EE 19.6.2 and GitLab Runner 19.6.1. GitHub and GitLab had the same commit `60f56f3` and passed the checks for Linux and macOS with each Python version from 3.11 through 3.15. GitLab pipeline 1 held the ten checks. On the protected test branch, pipeline 3 failed the deliberate licence check and pipeline 4 passed after the correction. GitHub's second attempt ran the two macOS jobs that the hosted runners had not acquired. [GitHub CI](https://github.com/kurochan001/kirimasim-regress/actions/runs/46884801987)

On 2026-12-02 GitLab pipelines 6 to 9 ran the L2 corpus at `94e6c7c` on Ubuntu 24.04.5 arm64 with Python 3.14.10. The corpus was `2a9aa2f`, Icarus Verilog was `ca6b8d376`, and kirimasim was `4f29ce63`. At both `-j 1` and `-j 4`, Icarus passed all 166 configurations and kirimasim passed 165. The only failure was `local-cordic`. All 166 verdicts matched the respective references in all four runs. GitLab displayed the saved JUnit counts and kept the failure, its first error and the full logs with a job exit status of 1. [M1e reference runs](notes/m1e-acceptance.md)

GitLab pipeline 5 displayed the three M1b attempts with the original failure and the passing rerun. The timeout check confirmed that no child survived. The first parallel corpus jobs exceeded the server's 100 MiB artifact upload limit. Raising the local cap to 2 GiB let the retries store their full results. The older pipeline 6 archive was retrieved again by commit and pipeline ID. Its ZIP matched the saved copy by SHA-256.

The first forced cancellation left the regression running after the shell runner's group leader exited. At `2ae6769` the L2 supervisor sends SIGTERM to the regression if that leader exits. A controlled test on Linux checked the signal. After forced cancellation in pipeline 12, six consecutive checks found no process of the job. Pipeline 13 passed all 166 Icarus Verilog cases at `-j 4` with the same commit.

The first weekly backup was exported outside the VM, and both the application and configuration archives were readable. Restore is not confirmed. Check it in a separate VM with the same GitLab version and edition.

On 2026-12-03 the maintainer approved the M2 recommendations for the plan snapshot, the workbook writer and report mapping, the report command, and CI publication. [M2 proposal](notes/m2-proposal.md)

The M2 implementation at `a49fdb8` passed local CI on macOS with Python 3.14.7 and all 97 unit tests, including a separate Linux run with Python 3.11.18. Excel for Mac 16.115.3 reopened both reports generated from workbooks saved by Excel without a repair prompt. The drawing parts of the picture, shape and chart in the default copy were byte-identical, and the original workbook's SHA-256 held. A synthetic 22,773-test run generated reports of 446,924 bytes in the generic layout, 333,757 bytes with a template and 515,305 bytes as a copy of the plan workbook. Each had 21 summary rows and retained the original failed attempt beside the passing diagnostic rerun.

The Linux Runner account ran the L2 corpus command at `-j 2` on Ubuntu 24.04 arm64 with Python 3.14.10 and a temporary local shared directory. Icarus Verilog passed all 166 jobs with exit 0. kirimasim passed 165 jobs and returned exit 1 for `local-cordic`. Both matched their references job by job and published the report with its original provenance. Repeating publication and publishing the older run left `latest.xlsx` unchanged. An injected copy failure left the previous latest available and a retry advanced it. GitLab pipeline execution of the M2 commit and the team's mounted share remain to be checked.

GitLab then ran M2 at `b857738`. In pipeline 16 (job 76), Icarus Verilog passed all 166 tests. In pipeline 17 (job 77), kirimasim passed 165 tests and the job kept exit 1 for the `local-cordic` failure. Both regressions matched their references and archived 166 JUnit cases, the regression evidence and `report.xlsx`. The reports in the two archives matched the corresponding files on the temporary shared directory byte for byte. Republishing both from their archives kept `latest.xlsx` on the second run. GitHub's 10 Linux and macOS checks passed at the same commit. The team's operational shared mount remains to be tested with the same two jobs. [GitHub CI](https://github.com/kurochan001/kirimasim-regress/actions/runs/46980920272)

On 2026-12-04 the maintainer approved the M3a proposal for named goals from test logs, including the case manifest, eligibility, saved results and corpus comparison. [M3a proposal](notes/m3a-proposal.md)

M3a was implemented on 2026-12-04. The Icarus Verilog evidence in GitLab job 76 at corpus revision `2a9aa2f` covered 135 examples with requirements catalogs and 162 regression test configurations. The log comparison matched 317 of 318 internal coverage configurations. The runner for `local-irq-cdc` credits `x/propagation-detected` from a diagnostic case. M3a retains the observation and gives it zero counted hits. The `local-video-async` runner derives coverage from passing scenarios and counter checks, so its 15 goals remain unmeasured by the named-log collector. The comparison command reports both exceptions and returns 1. [Reproduce the comparison](../examples/lsi-verification-handbook/README.md#compare-named-goals-from-saved-logs)

A corpus-sized report fixture regenerated a 241,891-byte workbook in 1.8 seconds on Linux. The Log coverage goals sheet held 6,283 goals, with 6,267 reached, one not reached and 15 not measured. Reopening the workbook confirmed the totals, a reached goal and the missed diagnostic goal. The comparison and report check used saved evidence. The corpus simulations were not rerun for M3a.

On 2026-12-04 the maintainer authorized the recommendations for the work that day. This approval applies to `66f1a94`, the Verilator part of M3b. The proposal specifies the two supported versions, the manifest, the functional goal fields, the separate saved evidence and the rules that check a merge. The kirimasim part still needs P5.5 and P10 M2b at `d9d77154`. [M3b Verilator proposal](notes/m3b-verilator-proposal.md)

The Verilator part of M3b reads and reports functional coverage from runner manifests. An original fixture ran with 5.052 and 5.054. Each version's native merge gave one hit for each of two bins and one hit for a cover statement. The reader matched every named counter in 36 saved `local-functional-coverage` cases. There were 24 credited cases and 12 diagnostic cases. Eight saved `local-uvm-random` runs had 24 of 24 bins hit separately in each run. These saved cases were read from Verilator 5.052 evidence for the corpus examples at `2a9aa2f`. [M3b Verilator proposal](notes/m3b-verilator-proposal.md)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `e8c9d4c` for M3c. It specifies native code points, scope goals, exclusions, the merge and the saved result for Verilator 5.052. [M3c proposal](notes/m3c-proposal.md)

M3c read the saved `local-code-coverage` evidence at `2a9aa2f`. For the 8-bit and 16-bit builds, four passing input databases per build gave 159 and 239 identical merged counters. The two exclusions per build reduced the line denominator from 7 to 6 and the FSM arc denominator from 6 to 5. A runner fixture fed those original databases to `run --coverage`. All 12 goals were reached with exit 0, and the Excel report was read back. The corpus simulations were not rerun for this check.

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `3fed65b` for the comparison part of M4. The proposal defines a read-only `diff` command, the same-seed proof and the conditions for coverage comparison. [M4 comparison proposal](notes/m4-diff-proposal.md)

`diff` now compares saved regressions and can output schema `kirimasim-regress.diff/1`. It leaves the archived attempts intact and shows diagnostic disagreements separately. The original fixtures exercise verified and unverified verdict changes and differences in coverage points, denominators, exclusions and tools. The synthetic corpus history at `2a9aa2f` provided a separate check. Comparing c05 and c06 detected the two verdict changes for seed 21 without enough provenance to call them same-seed discrepancies. It kept six functional and six code coverage records in separate groups. [M4 comparison proposal](notes/m4-diff-proposal.md)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `9568582` for replay. The proposal selects the original failed pairs, verifies the plan and recorded settings hashes, and keeps the older regression intact. [M4 replay proposal](notes/m4-rerun-proposal.md)

`run --rerun` replays the non-passing primary test and seed pairs from a verified earlier regression and writes to a new directory. The test fixture first ran two tests with random seeds, one unseeded test that encountered an input error and one planned skip. The replay ran the two original failed seeds and the unseeded attempt. A passing diagnostic result in the earlier regression did not replace the failed seed. The saved source results hash and Excel's replayed seed lists were checked. A changed plan digest and changed settings contents were rejected before creating an output directory. [M4 replay proposal](notes/m4-rerun-proposal.md)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `e2c5826`. The proposal records the evidence needed by `diff` to verify an experiment with the same seed. [M4 experiment identity proposal](notes/m4-identity-proposal.md)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `78f06bc`. The proposal runs complete rounds of exploring seeds within the plan's budget and saves which rounds ran. [M4 seed exploration proposal](notes/m4-exploration-proposal.md)

The exploration fixture ran the same two rounds at one and four job places. It checked the round, seed and elapsed-time limits, interception of SIGINT, the first failure after later passes, and report regeneration. With an original covergroup on Verilator 5.054, the first seed reached one bin and the second reached the other. The native merge reached 2 of 2 bins and stopped at the second round. The fixture runner mapped its inputs to the positive native seed range. [M4 seed exploration proposal](notes/m4-exploration-proposal.md)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `40ce509`. The proposal defines the `seeds` command and the conditions for offering a short-regression candidate. [M4 saved-seed ranking proposal](notes/m4-seeds-proposal.md)

`seeds` ranked the hand-calculated fixture's two depth contributors by the two hits and the one hit they supplied. The candidate retained both and the fixed stress run. Removing a required goal from the saved evidence suppressed the candidate. A passing diagnostic attempt left its primary failure in the failure list. The command also ranked the two actual Verilator 5.054 attempts and used saved RTL counts after the native databases were removed from the test fixture. A reviewed RTL point contributed only in the build where it was applicable. [M4 saved-seed ranking proposal](notes/m4-seeds-proposal.md)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `27149d8`. M5a uses Ubuntu 24.04's Slurm packages in a dedicated Linux VM and checks the CLI transport before integrating it with the regression. [M5a proposal](notes/m5a-slurm-proposal.md)

M5a exercised Slurm 23.11.4 on the dedicated VM. The CLI transport verified successful, nonzero and cancelled array elements, a 128 MiB memory request, and serial execution under a single synthetic licence token. It preserves both grouped accounting evidence and cancellation without an element index. [M5a acceptance](notes/m5a-slurm-proposal.md#acceptance-record)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `c19c046`. M5b connects the regression coordinator to optional Slurm arrays. [M5b proposal](notes/m5b-slurm-backend-proposal.md)

M5b implemented `run --backend slurm`. The local and Slurm reference workloads agreed on eight build and attempt records and two seed-exploration rounds. The dedicated Linux node verified CPU limits, queue timeout, SIGINT and descendant cleanup, and the report for a scheduler node failure. Multi-node operation remains to be checked. [M5b acceptance](notes/m5b-slurm-backend-proposal.md#acceptance-record)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `33c61c2`. M6a groups equivalent failure symptoms and adds the groups to the Excel report. [M6a proposal](notes/m6a-failure-signatures-proposal.md)

M6a grouped three native Icarus Verilog failures into two symptoms and regenerated an Excel report with the same groups. The fixture tests also checked plan rule export, an earlier archived occurrence, a distinct known issue, a passing diagnostic, and one group for a failed build. [Failure signatures](notes/m6a-failure-signatures-proposal.md)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `0a42552`. M6b compares the first observed difference between saved VCD waveforms. [M6b proposal](notes/m6b-wave-diff-proposal.md)

M6b compared native Icarus Verilog dumps at 1 ns and 1 ps resolution. The equivalent pair matched through 10 ns, and both the changed Icarus trace and a native Verilator 5.054 pair showed their first difference at 5 ns. A dump-off interval gave incomplete evidence. Fixture tests checked aliases, same-slot changes, shorter traces and invalid declarations or timestamps. [VCD comparison](notes/m6b-wave-diff-proposal.md)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `9236b33`. M6c opens a saved attempt in a local Surfer viewer using the published WCP interface. [M6c proposal](notes/m6c-surfer-view-proposal.md)

M6c opened an actual Icarus diagnostic waveform in Surfer 0.7.0. The viewer displayed the two requested signals and a marker, and acknowledged the 5 ns cursor and viewport operations. The Excel Waveform cell identified the diagnostic attempt and selected VCD. [M6c acceptance](notes/m6c-surfer-view-proposal.md#acceptance-record)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `40c73e3`. M6d bisects a first-parent Git history with a saved failing pair and detached worktrees. [M6d proposal](notes/m6d-bisect-proposal.md)

M6d found the first failing commit in a native Icarus history at seed 7. It skipped a revision with a syntax error and retained the original checkout's local edits. [M6d acceptance](notes/m6d-bisect-proposal.md#acceptance-record)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `e5515e1`. M6e opens the compared waveforms in two local Surfer viewers at the first observed difference. [M6e proposal](notes/m6e-paired-surfer-proposal.md)

M6e opened actual Icarus VCD files with 1 ns and 1 ps precision in two Surfer 0.7.0 viewers. Both displayed the changed bus and its mirror with a marker and acknowledged cursor and viewport requests at 5 ns. [M6e acceptance](notes/m6e-paired-surfer-proposal.md#acceptance-record)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `47f4ba4`. M6f compares saved FST through the optional GTKWave decoder. [M6f proposal](notes/m6f-fst-comparison-proposal.md)

M6f found a 5 ns difference in native Icarus and Verilator FST, retained dump-gap evidence, and opened the original Icarus FST files in separate Surfer 0.7.0 viewers. [M6f acceptance](notes/m6f-fst-comparison-proposal.md#acceptance-record)

The upstream specifications at kirimasim `90d23767` describe an initial `kirimasim.coverage/1` model and a merge rule. The public writer option and final file details remain pending. The UVM suite now publishes 124 trials across a 31-test short set, with two seeds and two tiers. This gives the first reproducible comparison target for a kirimasim UVM integration check. [Upstream coverage specification](https://github.com/kurochan001/kirimasim/blob/90d23767/docs/spec/ASSERTION_COVERAGE_SPEC.md#the-json-format-of-coverage) · [UVM reference](https://github.com/kurochan001/kirimasim-uvm-tests/blob/9c1ebf9f/docs/kirimasim-stages.md#december-4-development-short-sets)

The GitLab backup rehearsal restored the exact backed-up revision and retrieved a byte-identical L2 regression artifact from an isolated GitLab EE 19.6.2 VM. [Backup restore rehearsal](notes/local-gitlab-ci-proposal.md#backup-restore-rehearsal)

The native Verilator triage corpus passed 14 checks. Its RTL mutation and reference-error examples shared one failure symptom, while `wave-diff` reported the first observed RTL difference at 45 ns. [Triage corpus acceptance](notes/m6a-failure-signatures-proposal.md#corpus-acceptance)

M5b used two Linux guests sharing NFSv4.2. Both executed an Icarus build produced on one node. The eight verdicts matched local execution. A stopped worker VM produced `NODE_FAIL` and an incomplete report while the other two attempts passed. A new job completed on the restarted peer. [Two-node acceptance](notes/m5b-slurm-backend-proposal.md#two-node-shared-storage)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `4f69d79`. The corpus example generator will offer explicit seed recording with `--record-seed`. [Seed proposal](notes/m1e-corpus-seed-proposal.md)

With kirimasim `90d23767`, the corpus runner and the two generated plans matched all 166 verdicts. The explicit plan recorded seed 17 on every attempt and successfully replayed the original failing pair. [Seed acceptance](notes/m1e-corpus-seed-proposal.md#acceptance-record)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `a8072a0`. The plan may select a log line for a runner exit-code failure. [Runner error proposal](notes/m1e-runner-error-proposal.md)

The optional `first_error_pattern` selected `CHECK_FAIL TRIAGE_COMPARE` for both native Verilator runner failures and gave them a shared symptom in the saved results and Excel. Both retained their failing exit code 1. [Runner error acceptance](notes/m1e-runner-error-proposal.md#acceptance-record)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `6d63032`. Maintain the progress counts as each result is written. [Progress count proposal](notes/m1e-progress-counts-proposal.md)

The regression recorder counted each completed result as it wrote the row. The diagnostic and parallel timeout checks passed, and the progress totals agreed with the file totals for 22,773 synthetic rows. [Progress count acceptance](notes/m1e-progress-counts-proposal.md#acceptance-record)

An Ubuntu 24.04 arm64 VM ran all 22,773 tests through kirimasim-regress `d079260`. The test identities and individual verdicts matched the nightly, with 17,151 passes, 5,425 unsupported cases and 197 fails. Both the JUnit and Excel reports retained all 22,773 records. [Linux acceptance](notes/m1e-kirimasim-tests.md#linux-acceptance)

With kirimasim `90d23767`, M6f found the first difference between two native FST files at 5 ns and opened both files at that time in Surfer 0.7.0. The earlier FST also agreed with kirimasim's VCD on the same digital design. [kirimasim FST acceptance](notes/m6f-fst-comparison-proposal.md#kirimasim-fst)

The kirimasim UVM short set passed on both `d9d77154` and `90d23767` with 124 source trials per build. The two seeds and two tiers agreed with the reference by verdict and input hash. The generated JUnit files recorded all 124 passes and Excel displayed both successful seeds per test and tier. [kirimasim UVM acceptance](notes/m1e-uvm-acceptance.md#kirimasim-short-set)

M7 proposes a generic runner measurement manifest with unit-checked decimal ranges and tolerances and a report from saved evidence. [M7 measurements proposal](notes/m7-measurements-proposal.md)

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `b970b26`. M7 will judge optional runner measurements using the versioned manifest and decimal limits. [M7 measurements proposal](notes/m7-measurements-proposal.md)

M7 recorded `t50` and `tphl` from the pinned ngspice runner. Nominal limits passed, a tightened tolerance failed, and mismatched units gave an error. Excel kept all six observations and JUnit kept the three attempt verdicts. [M7 acceptance](notes/m7-measurements-proposal.md#acceptance-record)

On Ubuntu, kirimasim `90d23767` ran all 22,797 tests of suite `2400911`. The comparison with the public result for `5ff8a0ed` found 137 new passes, no lost passes and 31 cases from chapter 18 now classified as failures. JUnit and Excel preserved every result. [Linux follow-up](notes/m1e-kirimasim-tests.md#linux-follow-up-on-kirimasim-040)

The 1,000-input UVM source run at `90d23767` matched the published verdicts and input hashes across the full selected set. This includes four factory replays with the same diagnostic runner correction used by the reference. The run evidence contained 735 runtime matches, 52 expected compiler rejections, 136 failures and 77 unsupported cases. [UVM source comparison](notes/m1e-uvm-acceptance.md#1000-input-source-comparison)

On 2026-12-07, at the maintainer's request, a review of the kirimasim series renamed the acceptance corpus in the current text of this plan and the repository: lsi-verification-method is now lsi-verification-handbook, the same repository under a new name, checked at its commit `17d4e53`, and `examples/lsi-verification-method/` is now `examples/lsi-verification-handbook/`. The corpus revision `2a9aa2f` and the acceptance records are unchanged; this review record and the notes keep the old name. The generated plans now name the corpus by its new name. [Handoff](notes/claude-code-handoff-2026-12-07.md)

On 2026-12-13 the maintainer approved the M8 proposal for formal verification results with its recommended choices: runners write a versioned formal manifest that the plan judges by rules, a bounded result passes only where a rule allows it with `min_depth`, a sheet `Formal` reports each check, and a script in this repository converts the corpus's formal summaries. [M8 formal proposal](notes/m8-formal-proposal.md)

M8 judges the formal checks that runners write to a versioned manifest. With the corpus's pinned YoWASP tools, 27 formal jobs passed, and the statuses of their 384 checks agreed with the runners' summaries. `-j 1` and `-j 2` gave the same statuses. Rules on real SBY results of `local-equivalence` passed, failed and gave an error as written. [M8 acceptance](notes/m8-formal-proposal.md#acceptance-record)

On 2026-12-24, at the maintainer's request, the repository was reviewed at `ee3f6af` for its use with kirimasim-uvm-template `1c39c8a` and kirimasim-vscode `cbd4c20`, with kirimasim 0.7.1 (`e7a1e0c8`). The review has 14 findings on this tool and led to 6 issues in the template and 5 in the extension. The current text of this plan now describes what is implemented. `seeds.toml`, the order by earlier times and the removal of waveforms were described and do not exist, so the text says so. No code and no rule changed. [Review](notes/review-2026-12-24.md) · [Guide](UVM_TEMPLATE.md)

On 2026-12-24 the maintainer asked for a proposal for F1 to F3 of that review. It covers the first error of a UVM failure, the groups of `triage`, the time in `view`, the exit codes of runners and the commits that `bisect` skips. On the same day the maintainer approved it at `70fe91a` with its recommended choices. [Proposal](notes/uvm-triage-proposal.md)

The steps T1 to T3 of that proposal were implemented on 2026-12-24. `bisect` skips a commit that kirimasim or a runner cannot build. `triage` groups the 52 failures of ten planted bugs into ten groups with nine signatures. `view` finds the time of a failed assertion and of a UVM error. The verdicts of 2,046 saved runs stayed the same. A window of Surfer was not opened. [Acceptance record](notes/uvm-triage-proposal.md#acceptance-record)

On the same day the small findings F5, F11, F12 and F13 were corrected at the maintainer's request. The totals of `junit.xml` count its elements. `summary.md` calls an item `not selected` when none of its tests was selected, as the Excel report does; the table under "Judging" said "Not run" before. A failed build has one reason, `build failed`. The tests take a zombie for an ended process. `tools/kirimasim_shims.py` follows the corpus at `7293e38` as well as at `2a9aa2f`; all 166 configurations of both passed on kirimasim 0.7.1. In the smoke regression of the template the summary now has the words and the counts of the template's own summary: 108 items not selected and 3 without a test not run. [Review](notes/review-2026-12-24.md)

For F9 the maintainer approved a proposal at `840f0a2` on the same day, and it was implemented in `5133ed7`. `triage/1` names each regression with `plan_digest` and `results_sha256`, and `diff/1` has `results_sha256` for both sides. [Proposal and record](notes/triage-identity-proposal.md)

On the same day the maintainer approved the proposal for the coverage of kirimasim (F4, A4) at `b5c0c29`. Its step K1 was implemented in `0816bc0`: covergroups and cover statements of runner scripts count as goals of the plan. Rule 10 of "How coverage is counted" now chooses the files of kirimasim by the number of their format. [Proposal and record](notes/kirimasim-coverage-proposal.md)

Step K2 followed on the same day in `bd6f010`: the code coverage of kirimasim in the six kinds of the plan, the field `sources` of a code goal, exclusions and a shorter Excel sheet. The numbers equal those of the template's own report. The example of an exclusion above had a point in a form that the tool refuses, and it now has an identifier as the report gives it. [Proposal and record](notes/kirimasim-coverage-proposal.md)

Step K3, the last one, followed on the same day in `54edc86`: a build that the plan gives to kirimasim needs no runner for its coverage. A small FIFO plan reaches its goals in rounds of seeds, with the same seeds for `-j 1` and `-j 2`. This closes F4 of the review and item A4 of the handoff, apart from a whole regression of the template with a manifest of its own. [Proposal and record](notes/kirimasim-coverage-proposal.md) · [Example](../examples/fifo-coverage/README.md)

On 2026-12-24 the maintainer approved the [proposal for the paths in the summary and the report](notes/report-paths-proposal.md) with its recommended choices. It is implemented in `84029e6`: `summary.md`, `junit.xml` and the Excel report write names in place of absolute paths, `regression.json` has the field `places`, and `root` and `out` are kept for the tool under `[paths]`. The sentence that a path of the configuration is recorded as it is written there was wrong and is corrected.

On 2026-12-31 the maintainer approved the [first release proposal](notes/release-0.1.0-proposal.md) at `a8bfebc`. Version 0.1.0 uses the annotated Git tag `v0.1.0` and a GitHub Release. Security fixes cover the latest release and the tip of `main`. Development resumes at `0.1.1.dev0` after publication.
