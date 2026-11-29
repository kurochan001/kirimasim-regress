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

The plan is a TOML file, which Python reads with its standard library (`tomllib`, Python 3.11 and later), so a plan can be kept under version control and reviewed as text. Importing a plan from an Excel sheet or a CSV file is added in M2 for plans that are kept that way today.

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

- Excel through openpyxl (MIT licence; adding it is a new dependency and needs approval). Sheets of the generic example: summary, items, tests, failures, coverage.
- A Markdown summary from the standard library, for CI logs and pull requests.
- Differences from the previous regression: tests that newly fail, tests that were fixed, and coverage that moved.

## Milestones

| Milestone | Content | Exit criteria |
| --- | --- | --- |
| M0 | Repository basics: licence, rules for contributors and AI assistants, CI with lint and `unittest`, Python 3.11 or later | Approved by the maintainer |
| M1 | TOML plan, local parallel runs, judging, the results file and the Markdown summary; adapters for kirimasim and Icarus Verilog | The same plan run with `-j 1` and `-j N` gives the same classification for every run; interrupts and timeouts are recorded; kirimasim's own test suites are run through it as a first real user |
| M2 | Excel reports from a template and a mapping file; a generic example template; plan import from Excel and CSV | The example template is filled correctly for a plan with passing, failing, timed-out and not-run tests |
| M3 | Coverage goals per plan item, from kirimasim's coverage file (kirimasim P5 and P10) and from adapters that provide coverage | Coverage merged across seeds matches kirimasim's documented merge rule |
| M4 | History and differences between regressions, and runs that disagree with an earlier result for the same seed | Differences are reported for a constructed pair of regressions |
| M5 | Cluster backends and failure triage: rerun with waveforms, and opening a failing run for interactive debugging through kirimasim P9 | Planned after M4 |

## What this tool needs from kirimasim

| Need | kirimasim | State |
| --- | --- | --- |
| Exit codes | CLI.md 5 | Exists |
| A result file for each run | P10 M1 (`--result=<file>`) | Proposed |
| The option that makes `$error` fail a run | CLI.md lists its name and default as not decided yet; P10 settles it | Proposed |
| Coverage in JSON, with a merge rule | ASSERTION_COVERAGE_SPEC (the section exists, its content is not written yet), P5 and P10 M2 | Planned |
| Design fingerprint | P8 M1b | Proposed |
| Interactive debugging of a failure | P9 | Proposed |

## Out of scope

- Adapters for commercial simulators in this repository at first, and any output of commercial simulators.
- Changing any simulator.
- A requirements management system, and a web server or dashboard (a later proposal may add a static HTML report).

## Approvals this plan needs

1. This plan.
2. The licence of this repository (M0). Not decided yet.
3. The rules for contributors and AI assistants (M0).
4. Each new dependency: openpyxl for M2, and any library for cluster backends.
5. The plan file and the report mapping formats, as each milestone fixes them.
