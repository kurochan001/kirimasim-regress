# kirimasim-regress plan

[日本語](PLAN.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Date: 2026-11-29. Status: proposed, not yet approved. Nothing is implemented yet.

## Purpose

kirimasim-regress runs the tests of a verification plan in parallel, as many at a time as the machine allows, judges each run by the rules the plan gives, maps the results to the plan's items, and writes a verification result report in an Excel format the user defines, with a text summary beside it.

It is the tool side of phase P10 of [kirimasim](https://github.com/kurochan001/kirimasim). kirimasim's own P10 only makes its outputs stable for tools like this one ([P10 plan in kirimasim](https://github.com/kurochan001/kirimasim/blob/main/docs/notes/p10-regression-outputs-plan.md)); everything about plans, scheduling and reports lives here.

## Principles

1. Separate from simulators. A simulator is run as an external command, and only its documented outputs are read: exit codes, logs, coverage files, and kirimasim's result file. Nothing here changes how a simulator behaves, and the simulator knows nothing of this tool.
2. Simulator-neutral through adapters. An adapter says how to build and run a test with one simulator and how to read its outputs. kirimasim comes first, then Icarus Verilog and Verilator. Adapters for commercial simulators are not kept in this repository at first; the adapter interface is public, so a user can write one locally. Output of commercial simulators is never committed here: not in tests, examples or documents.
3. The user's formats stay with the user. A company's report template and its verification plans are used where the user keeps them; this repository carries only generic examples.
4. Every result can be reproduced. Each run records its command line, seed, simulator and tool versions, start and end times, and a fingerprint of the design: kirimasim's design database fingerprint (kirimasim P8 M1b) when it is available, otherwise the SHA-256 of the input files.
5. Pass and fail follow written rules only. The plan states, for each test, which exit codes pass, which log patterns are required or forbidden, and which coverage goals apply. Defaults are documented; there are no hidden ones.

## Inputs

### Verification plan

There is one plan schema and four ways to write it. All four are read into the same schema, and the tool can write the plan it read as JSON, so that a team can see exactly what was understood.

| Form | For | Read with |
| --- | --- | --- |
| Excel workbook (`.xlsx`) | The usual way to write and review a verification plan, as a table | openpyxl (a new dependency; approval is needed before M1) |
| CSV (`.csv`) | The same table saved as CSV, read without any dependency | The standard library (`csv`) |
| TOML (`.toml`) | Plans kept as text under version control, where differences are reviewed line by line | The standard library (`tomllib`, Python 3.11 and later) |
| JSON (`.json`) | Plans that tools generate, such as `examples/lsi-verification-method/make_plan.py` | The standard library (`json`) |

#### Excel layout

The generic layout has a sheet `plan` with one row per test:

| ID | Title | Priority | Test | Build | Args | Seeds | Timeout | Pass exit codes | Forbid | Coverage goals | Owner | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FIFO-001 | FIFO keeps order under back-pressure | 1 | fifo_order | fifo_tb | +N=1000 | 20 | 10m | 0 | ^ERROR; UVM_FATAL | fifo_cg 100% | | |
| | | | fifo_overflow | fifo_tb | +N=50 | 5 | 5m | 0 | ^ERROR | | | |

- A row with an empty ID belongs to the item above it, so that merged ID cells read as they look.
- A cell that holds several values separates them with line breaks or `;`.
- A sheet `builds` has one row per build: Name, Simulator, Files, Top, Options. Runner-script tests (below) use a Script column instead of Build.
- An existing plan in a company's own layout is read through a mapping file that names the sheet, the header row, and which column holds which field, by the header's text, so the plan need not be rearranged. Columns the tool does not know are kept and copied to the report.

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
  pass.forbid = ['^ERROR', 'UVM_FATAL']

  [item.coverage]            # from M3
  goals = [{ group = "fifo_cg", percent = 100 }]

[[build]]
name = "fifo_tb"
simulator = "kirimasim"
files = ["-f", "fifo_tb.f"]
top = "tb"
```

The schema is versioned; the example above is a draft.

### Keeping an Excel plan under version control

An Excel workbook can be committed to git, but git treats it as binary: `git diff` shows only that the file changed, and two people's edits cannot be merged. The tool therefore keeps a TOML copy beside the workbook. The command names below are drafts.

| File | Written by | Used for |
| --- | --- | --- |
| `plan.xlsx` | People | Editing and review; the master |
| `plan.toml` | The tool, from the workbook | Reviewing changes in git (on GitHub too) and checking in CI |
| JSON | The tool | Exchange between tools and large generated plans, when needed |

- `kirimasim-regress plan export plan.xlsx` writes `plan.toml`. Its first lines say it was generated, from which workbook, with the workbook's SHA-256, and that it is not to be edited. Before each item it writes a comment with the item's ID and title, so that a change is easy to place in a diff. The Notes column of the workbook is written as `notes = "..."`. Output is deterministic: items in the workbook's row order, keys in a fixed order, values normalized, so that the same workbook always gives the same bytes.
- Both files are committed. Comments written by hand in `plan.toml` are lost the next time it is generated; notes that should last go in the workbook's Notes column.
- `kirimasim-regress plan check plan.xlsx plan.toml` fails when the TOML is not what the workbook gives now. CI runs it, so a stale copy cannot be merged.
- `kirimasim-regress plan dump plan.xlsx` prints the plan one test per line, ordered by item ID, as items, tests, seeds and pass rules rather than cell positions. Set as git's text conversion for workbooks (`*.xlsx diff=kirimasim-plan` in `.gitattributes`, and `git config diff.kirimasim-plan.textconv "kirimasim-regress plan dump"`), it makes local `git diff` and `git log -p` show the plan's changes. This is a local git setting; GitHub shows the TOML's diff instead. General converters such as git-xlsx-textconv do the same at the level of cells.
- Workbooks cannot be merged: one person edits a plan at a time, and a conflict is resolved in the workbook, after which the TOML is generated again. The TOML is never merged by hand.
- A run reads either file and gets the same plan, which the check above ensures.
- A plan's workbook is small, so Git LFS is not needed.

### Tests that are runner scripts

Many verification repositories already have one runner script per test, which builds and runs its own simulations and writes a JUnit file. Such a test is written with `script` instead of `build`: the tool runs the script with `args`, gives it its own output directory through `out_arg` and, when the plan sets a time limit, the limit through `timeout_arg`, then judges the exit code and the JUnit file.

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

Which simulator such a script uses is set by the environment the tool gives it (for example, the commands found first on `PATH`); how kirimasim is put in place of Icarus Verilog for these scripts is decided in M1.

### Report template and mapping

A report is the user's own `.xlsx` template plus a mapping file that says where each result goes: a sheet and starting cell for each table (items, tests, failures, coverage), the column of each field, and single cells for summary values. The tool fills a copy of the template and never changes the template itself.

## Running

- A local job pool runs up to `-j N` jobs at once; the default is the number of CPUs. Each unique build runs once and is reused by its tests.
- Order: higher-priority items first; within a priority, longer tests first when earlier runs give their times.
- Timeouts end a job and record it as a timeout. Ctrl-C ends the running jobs and writes a report of what finished, marked incomplete.
- A failed test can be run again with waveforms on, by the plan's rule, so that the report links to a waveform of the failure.
- Every run goes in its own directory with its log and result files; one results file (JSON Lines) per regression holds all of them. Later milestones read earlier regressions from these files.
- The pool sits behind a backend interface, so that cluster schedulers (LSF, Slurm and the like) can be added (M5).

## Judging

- Each run is classified as pass, fail, error (the simulator or the tool failed, not the design), timeout, or not run.
- The kirimasim adapter reads kirimasim's result file (kirimasim P10). Its exit codes are fixed in kirimasim's CLI.md, section 5: 0 for `$finish`, a quiet end or `$stop`; 1 for `$fatal`; 2 for errors in the input or at run time; 3 for internal errors; 4 to 6 for limits. Other adapters map their simulator's codes and messages in the same way.
- The first failure message, with its simulation time and source position when the simulator gives them, goes into the report.
- The same seed giving different results in two regressions is reported separately, as it points to a bug in the design, the testbench or the simulator.

## Report

- The default report is a copy of the plan's own workbook with result columns added to the right of each test's row (result, passed seeds, failed seeds, first error, rerun command, waveform), and a summary sheet, so that each plan item and its results are read on the same row. The original workbook is never changed. A plan written as CSV, TOML or JSON gets the same report built from the generic layout.
- A company's own report format is filled from its template and a mapping file (see "Report template and mapping").
- Excel is written through openpyxl (MIT licence; a new dependency, the same approval as for reading).
- A Markdown summary from the standard library, for CI logs and pull requests.
- Differences from the previous regression: tests that newly fail, tests that were fixed, and coverage that moved.

## Milestones

| Milestone | Content | Exit criteria |
| --- | --- | --- |
| M0 | Repository basics: licence, rules for contributors and AI assistants, CI with lint and `unittest`, Python 3.11 or later | Approved by the maintainer |
| M1 | The plan in Excel, CSV, TOML or JSON, with `plan export`, `plan check` and `plan dump` for Excel plans under version control; local parallel runs, judging, the results file and the Markdown summary; adapters for kirimasim and Icarus Verilog, and for runner scripts | The same plan run with `-j 1` and `-j N` gives the same classification for every run; interrupts and timeouts are recorded; the acceptance corpus below gives the results stated there; kirimasim's own test suites are run through it as a first real user |
| M2 | Excel reports: the plan's workbook with result columns, and reports from a template and a mapping file; a generic example template | Both reports are correct for a plan with passing, failing, timed-out and not-run tests, and the plan's original workbook is unchanged |
| M3 | Coverage goals per plan item, from kirimasim's coverage file (kirimasim P5 and P10) and from adapters that provide coverage | Coverage merged across seeds matches kirimasim's documented merge rule |
| M4 | History and differences between regressions, and runs that disagree with an earlier result for the same seed | Differences are reported for a constructed pair of regressions |
| M5 | Cluster backends (LSF, Slurm and the like) | Planned after M4 |
| M6 | Triage (see "Triage"): failure signatures, reruns with waveforms around the failure, branch experiments from checkpoints, the first difference between two runs, bisecting RTL commits, and opening a failing run for interactive debugging | Each feature is proposed on its own; those that use kirimasim P11 wait for it, the others can come after M4 |

## Triage

Triage turns a list of failures into a short list of causes. Each feature below records what it ran, so that a person can repeat it.

- Failure signatures. The first error of each failing run is normalized (numbers, times, paths and instance indices replaced by placeholders, by rules the plan can extend) and runs with the same signature are grouped. The report lists the signatures with their counts, first seen, and one run to look at.
- Reruns with waveforms. A failing run is rerun with waveforms on. With kirimasim, the rerun restores a checkpoint taken shortly before the failure (kirimasim P11) and dumps only that window; with other simulators, the whole test is rerun.
- Branch experiments. From one checkpoint, run variants that differ in a forced or deposited value, a plusarg, or the seed of later randomization, in parallel through the job pool, each in its own directory, and report which variants still fail. Variants are written in the plan file, for example:

  ```toml
  [[triage.variant]]
  name = "hold_ready_high"
  force = { "tb.dut.ready" = "1'b1" }

  [[triage.variant]]
  name = "other_seed"
  reseed = 12345
  ```

- The first difference between two runs. For two kirimasim runs (a passing and a failing seed, two RTL versions, or tier 1 and tier 2), compare kirimasim's per-slot state digests (kirimasim P11 M4) to find the first time slot that differs, then rerun both with waveforms around it. For other simulators, compare their waveform files.
- Bisecting RTL commits. For a test that passes at one commit and fails at a later one, build and run it at commits between them, halving the range each time, and report the first failing commit. The repository and build commands come from the plan; the tool only checks commits out in a separate working tree.
- Interactive debugging. Open a failing run, or a checkpoint just before the failure, for interactive debugging through kirimasim P9's Python library.

## Acceptance corpus

The examples of [lsi-verification-method](https://github.com/kurochan001/lsi-verification-method) are the first large regression to run. That repository registers 228 entries in `tools/regressions.json` (188 simulation, 28 formal, 10 aggregate and 2 STA, at its commit `2a9aa2f`), and its `tools/run_kirimasim_examples.py` selects the 139 examples that need only Icarus Verilog, which expand to 166 configurations. One smoke run of these on kirimasim started 1,834 lowerings and 3,559 simulations, in that repository's daily CI ("Kirimasim latest", kirimasim `6b45c57`), whose whole job, building kirimasim included, took about 40 minutes; 165 of the 166 configurations passed, and `local-cordic` failed by a known kirimasim issue (kirimasim #144).

[`examples/lsi-verification-method/make_plan.py`](../examples/lsi-verification-method/make_plan.py) writes a plan of these 166 configurations, one script test each. Their names and arguments are those of that repository's `tools/run_regression.py`, so that results compare job by job; this was checked against `run_regression.py --list` for the same examples (166 of 166 identical).

M1 is accepted on this corpus when:

- with Icarus Verilog, every configuration gets the same classification as that repository's `tools/run_regression.py` on the same commit and the same Icarus Verilog;
- with kirimasim, every configuration gets the same classification as that repository's kirimasim run for the same kirimasim commit, and the report lists `local-cordic` (or whatever fails then) with its first error;
- `-j 1` and `-j N` agree, and a run cut short by a time limit is recorded as a timeout.

Later milestones use more of that repository: `local-plan-traceability` (requirements mapped to verification items) and the `requirements.json` of its SoC examples for M2's plan import, `local-regression-report` (deliberate time-outs and reruns) for M4, and `local-failure-triage` (deliberately mixed RTL, expectation, assertion-setting, missing-tool and time-out failures) for M6.

## What this tool needs from kirimasim

| Need | kirimasim | State |
| --- | --- | --- |
| Exit codes | CLI.md 5 | Exists |
| A result file for each run | P10 M1 (`--result=<file>`) | Proposed |
| The option that makes `$error` fail a run | CLI.md lists its name and default as not decided yet; P10 settles it | Proposed |
| Coverage in JSON, with a merge rule | ASSERTION_COVERAGE_SPEC (the section exists, its content is not written yet), P5 and P10 M2 | Planned |
| Design fingerprint | P8 M1b | Proposed |
| Interactive debugging of a failure | P9 | Proposed |
| Checkpoints, snapshots and branches; per-slot state digests | P11 | Proposed |

## Out of scope

- Adapters for commercial simulators in this repository at first, and any output of commercial simulators.
- Changing any simulator.
- A requirements management system, and a web server or dashboard (a later proposal may add a static HTML report).

## Why it is designed this way

The main decisions of this plan, each with the reason it was made (2026-11-29).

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
- So Excel is read from M1 rather than as a later import, and a company's own layout is read through a mapping file instead of being rearranged.

### A generated TOML copy beside the workbook

- git can store a workbook but treats it as binary: a diff shows only that the file changed, and two people's edits cannot be merged. Reviewing who changed which item's pass rule is part of verification, so a readable diff is needed.
- TOML rather than JSON: one value per line with few brackets and quotes makes the diff easier to review, and the tool can write comments (each item's ID and title) that show at once which item a change belongs to. JSON allows no comments.
- TOML rather than YAML: Python's standard library reads TOML (`tomllib`, Python 3.11 and later), while YAML needs a new dependency, and YAML's implicit typing (`no` read as false, `010` as octal) can change a plan's meaning without anyone noticing.
- The TOML is generated, never edited: a hand edit would make the two files disagree, and a comment written by hand would be lost the next time the file is generated. Notes that should last go in the workbook's Notes column, which the TOML copies.
- Deterministic output, so that a diff shows only real changes and not reordering; the SHA-256 of the workbook in the header, so that the copy names exactly what it was made from.
- `plan check` in CI, because a person can forget to generate the copy again; without the check, the copy reviewed in git could differ from the workbook that is run.
- `plan dump` as git's text conversion, because a generic converter shows cell positions, while this shows items, tests, seeds and pass rules in item order. It is a local git setting and GitHub cannot use it; that is why the TOML copy is committed as well.
- Workbooks are not merged and the TOML is not merged by hand, because neither merge can be checked: the only safe way is to edit the workbook and generate the copy again.
- No Git LFS: a plan's workbook is small, and LFS would add a server-side quota and a client setting for no gain.

### JSON only where tools write plans

- The standard library writes JSON but not TOML, so plans generated in bulk (for example by `examples/lsi-verification-method/make_plan.py`) are written as JSON. TOML is still offered there for people who want to read the generated plan.

### The report as a copy of the plan's workbook

- Putting result columns beside each test's row lets a reader see a plan item and its results on the same line, in the file they already know. The original workbook is never changed, so a run cannot damage the plan.
- A company's own report format is still filled from its template through a mapping file, because report formats are fixed by teams and customers.

### openpyxl, with CSV as the way round

- Reading and writing `.xlsx` with the standard library alone would mean writing an Office Open XML implementation; openpyxl (MIT licence) is the common library for it. It is a new dependency and needs approval; until then, saving the workbook as CSV lets the tool read the plan without it.

### lsi-verification-method as the first corpus

- It is large (166 configurations, thousands of simulations per run), it has a real failure (`local-cordic`, kirimasim #144), and its own runner gives every job's result, so the tool's classification can be compared job by job against a known answer on both Icarus Verilog and kirimasim.

## Approvals this plan needs

1. This plan.
2. The licence of this repository (M0). Not decided yet.
3. The rules for contributors and AI assistants (M0).
4. Each new dependency: openpyxl, needed from M1 to read Excel plans and from M2 to write Excel reports (until it is approved, an Excel plan can be saved as CSV and read that way), and any library for cluster backends.
5. The plan file and the report mapping formats, as each milestone fixes them.
