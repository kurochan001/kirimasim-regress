# kirimasim-regress

[日本語](README.ja.md)

[Development progress](#development-progress) · [Why regression testing is needed](#why-regression-testing-is-needed) · [What it will do](#what-it-will-do) · [How a team will use it](#how-a-team-will-use-it) · [An example of operation](#an-example-of-operation) · [Generate an example plan](#generate-an-example-plan) · [What a plan looks like](#what-a-plan-looks-like) · [Where settings come from](#where-settings-come-from) · [How a regression will work](#how-a-regression-will-work) · [Requirements](#requirements) · [Roadmap](#roadmap) · [Repository contents](#repository-contents) · [Design plan](docs/PLAN.md) · [Glossary](docs/GLOSSARY.md) · [FAQ](docs/FAQ.md)

[![CI](https://github.com/kurochan001/kirimasim-regress/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kurochan001/kirimasim-regress/actions/workflows/ci.yml?query=branch%3Amain)
[![Runner: proposed](https://img.shields.io/badge/runner-proposed-875400)](docs/PLAN.md)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-326487?logo=python&logoColor=white)](#generate-an-example-plan)
[![Target platforms: Linux and macOS](https://img.shields.io/badge/target-Linux%20%2F%20macOS-40556B)](docs/PLAN.md#where-it-runs)
[![License: Apache-2.0 WITH LLVM-exception](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

kirimasim-regress is a proposed tool for rerunning a SystemVerilog verification plan after a design or testbench change. It will report which requirements still pass and link each failure to its log and the command that reproduces it. A plan can include directed tests with fixed inputs, tests that reproduce past bugs, and randomized tests where varying the stimulus is useful.

The `kirimasim-regress` command checks a verification plan (`plan validate`), writes it as JSON (`plan export --json`), and runs it with runner scripts, Icarus Verilog and kirimasim (`run`). It generates Excel reports from saved regression results (`report`). Teams keep their plans and report templates in their own workspaces. [kirimasim simulator](https://github.com/kurochan001/kirimasim) · [Design plan](docs/PLAN.md)

## Development progress

![As of 2026-12-13, M0 is implemented, M1 is accepted, L1 and L2 met their exit criteria, and M2 Excel reports were verified on a temporary share. M3a and Verilator's functional and RTL coverage are implemented. The kirimasim part of M3b awaits the public coverage writer. M4 has regression comparison, replay, bounded seed exploration and advice on shorter regressions. M5 has a Slurm backend verified on two Linux nodes sharing NFS. M6 groups failure symptoms, compares VCD and FST in Surfer, and bisects failures in Git. M7 records runner measurements and checks decimal limits. M8 judges formal checks that runners record.](docs/images/development-progress.svg)

[Verification record](docs/PLAN.md#review-record) · [M3a proposal](docs/notes/m3a-proposal.md) · [M3b Verilator proposal](docs/notes/m3b-verilator-proposal.md) · [M3c proposal](docs/notes/m3c-proposal.md)

## Why regression testing is needed

A change that fixes one thing can break another. A bug fix, an optimization for timing or area, a new feature, or a new version of a simulator or library can change how parts behave that nobody touched. Rerunning the tests that used to pass after every change finds such a break right after the change that caused it, when the cause is easiest to narrow down.

- The effect of a change can show up far from where it was made, for example in a block that shares a bus or a parameter with the edited one.
- A fixed bug can come back. A test that reproduces it stays in the plan and catches it if it returns.
- Before a decision such as a release or a tape-out, a team has to show which requirements pass on the current version, not on an older one.
- With hundreds of tests and seeds, rerunning them by hand and collecting the results takes long and misses some, so the runs and the verdicts have to be automated.

## What it will do

- Read the verification plan from an Excel workbook, as teams write it. A workbook in a team's own layout is read through a mapping, and CSV, TOML and JSON are read into the same plan. A TOML copy generated beside the workbook lets git show what changed, and a team that does not use Excel can write the plan in TOML alone (M1).
- Check the plan before anything runs, and report every error with its sheet and cell, or its line (M1).
- Run the selected tests in parallel within a CPU budget (`-j N`, `cpus`), with a time limit for each job, end each job with every process it started, and show the progress in the terminal (M1).
- Judge each run by written rules only: the accepted exit codes, the required and forbidden log patterns, and the JUnit file of a runner script. Skipped tests, known failures and partial runs are shown as what they are and never counted as passes (M1).
- Take what differs between machines, such as where a simulator is, from a configuration file, so that a plan holds no path of one machine (M1).
- Record what it takes to reproduce each run: the command line, the seed, the simulator and tool versions, the times and a fingerprint of the design (M1).
- Write the results into a copy of the plan's workbook or a team's report template, which CI places in a shared folder (M2), count coverage from passing runs only and kind by kind (M3), and explore new seeds until the goals are met (M4).

It does not change any simulator, and it does not measure coverage, make stimulus or sign anything off: simulators and testbenches do the measuring, and people approve the results. [Out of scope](docs/PLAN.md#out-of-scope)

## How a team will use it

![A loop of six steps: edit the plan, export and commit, CI checks and runs, results, share and review, act, and back to editing.](docs/images/team-workflow.svg)

The figure follows one change through the tool. A person edits the plan and commits the workbook with its TOML copy. CI checks that the two agree, runs the regression and keeps the results. The report goes to the folder that the team shares, and people decide what to do about each failure. The tool does not hide a failure: a seed that failed stays failed until its cause is fixed, and a passing rerun does not replace it. [Keeping an Excel plan under version control](docs/PLAN.md#keeping-an-excel-plan-under-version-control) · [Report](docs/PLAN.md#report)

## An example of operation

This is a proposal of how a team can run its verification with the tool, from a new test to sign-off. The tool itself is at the proposal stage, and the times and numbers below are an example. A step that needs a later milestone names it; until then, people do that step by hand, for example by comparing two summaries.

![Six steps. Write the test on a branch, judge it ready, review and approve it, and merge it into main. Every night until the freeze, a GitLab schedule runs the plan with new seeds, the morning report follows, and people triage each failure; fixes and failed seeds go into the plan for the next night. At the freeze date, the plan runs on the frozen commit and people sign off. After the freeze, the plan stays: random and jitter tests run every night with new seeds until a date that the team set, and the whole plan runs again for each ECO.](docs/images/operation-lifecycle.svg)

1. Write the test. On a branch, the author adds the item and its test to the plan and writes the testbench. `run plan.xlsx --test fifo_wrap --out try-1` runs that test alone, with all its seeds. One person edits the workbook at a time, as git cannot merge two workbooks.
2. Judge it ready. A test is ready when it passes with every seed on the current design, and when its `require` patterns show that it checked something, such as the number of compared transactions. It must also fail on a design with a fault planted on purpose; many of the corpus's runners plant such faults with `--demo-bug`. From M3, the coverage goals of its item are reached too, or the gap is written in the Notes column.
3. Review and approve. The author opens a merge request. A reviewer reads the diff of the TOML copy and of the testbench, and approves it. The merge into main puts the test into the regression, and the approval stays in the record of the merge request.
4. Run every night. CI runs the short tests on each commit, and the whole plan every night from a pipeline schedule of GitLab (see the commands below). In the morning the report is in the shared folder (M2), and GitLab shows the JUnit results.
5. Triage each failure the next morning, as the second figure shows.
6. Continue until the freeze. At the date that the team set, for example the RTL freeze, the plan runs on the frozen commit. Sign-off needs every item to pass, every required coverage goal to be met with its exclusions approved (M3), and every known failure to be fixed or accepted with its reason. The tool gives the evidence, and people sign off. After the freeze the plan stays, and the regression runs again for each change, such as an ECO. Random tests, and tests that add random jitter, may still run every night with new seeds until a later date that the team sets (see the part on random verification after the freeze, below).

What CI runs, with the draft names of the commands:

```sh
kirimasim-regress run plan.xlsx --tag smoke --out smoke-<commit>         # on each commit
kirimasim-regress run plan.xlsx --random-seeds --out nightly-2027-01-15  # at 01:00 every night
```

The nightly run gives new seeds to the tests that have a count of seeds, and keeps the lists of fixed seeds as they are. Items of priority 1 run first, so that their results are ready first. When the run no longer fits into the night, raise `-j`, or move it to a cluster with Slurm (M5).

![The triage of one failure. Read the report, reproduce the failure with the same command and seed, and find its cause: the design, the testbench, the environment or the simulator. A failure fixed now has its fix merged after review and its failed seed added to the plan. A failure not fixed yet is named in the Known issue column and counted apart. The next night confirms. A rerun never replaces a failure.](docs/images/operation-triage.svg)

- Read. `summary.md` and the report list the failures by item. From M4 they show first the tests that newly fail, apart from those that failed the night before and from known failures. From M6, failures with the same signature come in one group.
- Reproduce. Each failure has the command that runs it again with the same seed. A rerun with waveforms (M1) and `view`, which opens the waveform at the first error in Surfer (M6), show what happened.
- Find the cause. The owner of the item, or the person on duty that day, decides which of four it is: the design, the testbench, the environment (a missing tool, a full disk, or a time limit too close to the test's time), or the simulator.
- Act. A fix goes through a merge request like any other change. The failed seed joins the plan as a fixed seed, so that it runs every night (`seeds.toml`, M4). A failure that cannot be fixed now gets its issue in the Known issue column: it is then counted apart from new failures, and never as a pass. A fault of the simulator goes to its developers; the failure of `local-cordic` on kirimasim is such a case (kirimasim issue 144).
- Confirm. The next night shows whether the fix works. When a test with a known issue passes, the report says so, and the entry is removed.

A rerun never replaces a failure: the first failure stays in the results, and a failing test is not taken out of the plan. A test that cannot run is switched off only with a reason in the Skip column, which a review accepts.

Random verification after the freeze. A freeze stops the changes to the design, not the search for faults. Until a later date that the team sets, for example the hand-off of the netlist or the tape-out, the team may keep running its random tests every night with new seeds. The passes on the freeze date show that the seeds tried so far found no fault; a new seed can still find one. While the RTL does not change, a test with fixed inputs gives the same result every night, so the nightly run can be limited to the random tests:

```sh
kirimasim-regress run plan.xlsx --tag random --random-seeds --out after-freeze-2027-03-20  # every night until the date the team set
```

- What continues. Constrained-random tests, and tests that add random jitter, for example to the half periods of the clocks or to the waits of a handshake. The testbench or its runner script makes the jitter from the seed; the tool passes the seed and the arguments and records them, as for any random test. In the corpus, the runners of `local-async-fifo` and `local-cdc-handshake` make, from `--seed`, a random part in which each half period of the clocks varies by −1, 0 or +1 tick.
- Selecting. The tests that continue carry a tag in the plan, such as `random`. The tests that are not selected stay in the results as not run, with the reason "not selected", and the report says at its top that the run was partial, so that it is not mistaken for the sign-off run.
- What it runs on. The frozen commit, with the fixes merged after the freeze.
- When a run fails. Triage is as before the freeze, and the failed seed joins the plan as a fixed seed. For a fault of the design, the team decides whether and how to fix it, for example by a fix of the RTL or by an ECO. After a change to the design, the whole plan runs again, and sign-off is confirmed again on that version.
- Stopping. At the date that the team set, the schedule is stopped. The numbers of nights, seeds and hours show how much was explored; they are not criteria of completion.

Jitter added in an RTL simulation does not replace the structural analysis of clock domain crossings, or timing analysis.

An example of twelve weeks, and after:

| Weeks | The team | The regression |
| --- | --- | --- |
| 1–4 | Writes the tests of each block, and approves each test when it is ready | Smoke tests on each commit. Nightly from the first approved test |
| 5–9 | Writes the tests of the remaining items, and triages each morning | Nightly with new seeds. Failed seeds join the plan as fixed seeds |
| 10 | Freezes the RTL. After this, only fixes are merged | Nightly continues |
| 11–12 | Closes the last failures and coverage gaps, and reviews the known failures | Sign-off run on the frozen commit. Random and jitter tests continue nightly with new seeds |
| 13 to the date set | Triages each morning, and decides how to fix a fault of the design | Random and jitter tests nightly with new seeds. After a change to the design, the whole plan runs again |

[Seeds](docs/PLAN.md#seeds) · [Judging](docs/PLAN.md#judging) · [Random verification](docs/PLAN.md#random-verification) · [Report](docs/PLAN.md#report) · [Triage](docs/PLAN.md#triage)

## Generate an example plan

From the root of this repository, use Git and Python 3.11 or later. The generator writes the plan as an Excel workbook, which needs openpyxl, and runs without a simulator. The following commands install openpyxl in a virtual environment, create a fresh checkout of the example collection, pin it to the revision used for acceptance and write the workbook.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install openpyxl
git clone https://github.com/kurochan001/lsi-verification-handbook.git ../lsi-regress-example
git -C ../lsi-regress-example switch --detach 2a9aa2f
.venv/bin/python examples/lsi-verification-handbook/make_plan.py \
    --lsi ../lsi-regress-example --out lsi-smoke.xlsx
```

```text
139 examples, 166 tests -> lsi-smoke.xlsx
```

The generator reads `tools/regressions.json`, selects simulation examples that use only `iverilog` and `vvp`, and expands each parameter combination into a named test. Three entries from the pinned registry show how 139 examples become 166 tests. [Source registry at 2a9aa2f](https://github.com/kurochan001/lsi-verification-handbook/blob/2a9aa2f/tools/regressions.json)

| Example | Parameters in the registry | Tests in the plan |
| --- | --- | --- |
| `local-fifo` | Depth 1, 3 or 8 × width 8 or 16 | 6, including `local-fifo-depth3-width8` |
| `local-apb` | Wait cycles 0, 1 or 3 | 3, including `local-apb-wait0` |
| `local-cordic` | One configuration | 1, named `local-cordic` |

Open `lsi-smoke.xlsx` in Excel. The sheet `plan` has one row per test, and a row with an empty ID belongs to the item above it:

| ID | Title | Test | Script | Args |
| --- | --- | --- | --- | --- |
| local-apb | | local-apb-wait0 | examples/local-apb/run.py | --profile smoke --seed 17 --wait 0 |
| | | local-apb-wait1 | examples/local-apb/run.py | --profile smoke --seed 17 --wait 1 |
| | | local-apb-wait3 | examples/local-apb/run.py | --profile smoke --seed 17 --wait 3 |

The sheet `defaults` holds what every test shares, such as `out_arg` and `junit`, and the sheet `about` records the source commit and the registry's SHA-256. For this collection, the generator passes `--profile smoke` and `--seed 17` by default. Use `--out lsi-smoke.toml` or `--out lsi-smoke.json` to write the same plan as text; those two need only the Python standard library. Add `--headings ja` to write the workbook with the Japanese headings (ID, 項目, テスト, スクリプト, 引数); both sets of headings name the same columns. [Example guide](examples/lsi-verification-handbook/README.md) · [Generator](examples/lsi-verification-handbook/make_plan.py)

The generator's unit tests run from this repository alone. With the Python of the virtual environment they include the tests of the workbook, which are skipped without openpyxl.

```sh
.venv/bin/python -m unittest discover -s tests
```

## What a plan looks like

A team writes its plan in an Excel workbook: one row per test in the sheet `plan`, where a row with an empty ID belongs to the item above it.

| ID | Title | Priority | Test | Build | Args | Seeds | Timeout | Pass exit codes | Forbid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FIFO-001 | FIFO keeps order under back-pressure | 1 | fifo_order | fifo_tb | +N=1000 | 20 | 10m | 0 | ^ERROR; ^UVM_ERROR(?! :); ^UVM_FATAL(?! :) |
| | | | fifo_overflow | fifo_tb | +N=50 | 5 | 5m | 0 | ^ERROR |

In TOML, the same plan reads as below. `plan export` writes such a copy beside the workbook, so that git can show what changed. A lost workbook is restored from git, and `plan export --xlsx` can also write one again from the TOML, without its formatting.

```toml
[plan]
name = "example"

[[item]]
id = "FIFO-001"
title = "FIFO keeps order under back-pressure"
priority = 1

  [[item.test]]
  name = "fifo_order"
  build = "fifo_tb"
  args = ["+N=1000"]
  seeds = 20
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

[[build]]
name = "fifo_tb"
simulator = "kirimasim"
files = ["-f", "fifo_tb.f"]
top = "tb"
```

An item is one thing to verify, with an ID and a priority. Each of its tests names a build or a runner script, the arguments, the seeds, a time limit and the pass rules. Here a run of `fifo_order` passes when it exits with code 0 and its log has no line that starts with `ERROR` and no UVM error or fatal message. A Seeds value of 20 runs the test 20 times, with seeds 1 to 20. The build `fifo_tb` stands in the sheet `builds`. A test can also name its settings files, such as a register settings file; the tool gives them to the test and records their SHA-256. A workbook in a team's own layout is read through a mapping. The schema is a draft. [Verification plan](docs/PLAN.md#verification-plan) · [Glossary](docs/GLOSSARY.md#plans-and-tests)

A team that does not use Excel can write this TOML alone, by hand. The TOML file is then the plan itself: it is reviewed in git like code, and there is no workbook to keep in step with it. [Excel and TOML compared](docs/PLAN.md#a-plan-without-excel)

![With Excel, people edit plan.xlsx, plan export generates the TOML copy whose diff git shows, and plan check in CI keeps the two in step. plan export --xlsx writes a workbook back from the TOML when git cannot restore one. Without Excel, people edit plan.toml by hand. Either way, run reads one plan.](docs/images/excel-toml.svg)

## Where settings come from

![The plan, a configuration file and arguments feed the run. Arguments override the personal configuration file, which overrides the project's. Each test gets its arguments, its seed and its settings file, in an argument or as a copy. regression.json records the settings in effect, and results.jsonl the SHA-256 of each settings file.](docs/images/settings-places.svg)

Settings come from three places, by what they are. The plan says what to verify. A configuration file says how one environment runs it, and arguments say what this run does. The tool records the settings that a run used, each with the place it came from.

| Kind of setting | Examples | Where it is given |
| --- | --- | --- |
| What to verify and how to judge it | Tests, arguments, parameters, seeds, time limits, pass rules, settings files | The plan |
| How this environment runs it | Where a simulator is, the backend, the default `-j`, the grace period | A configuration file |
| This run only | The selection of tests, `-j`, `--out` | Arguments |

A project commits one configuration file, and a person or a machine can override it with one that is not committed. So a plan holds no path of one machine, and the same plan runs in another environment.

A test often has values and a settings file of its own, such as a mode number and a register settings file. The plan has a column for each:

| ID | Test | Build | MODE | BAUD | REGFILE |
| --- | --- | --- | --- | --- | --- |
| UART-003 | uart_loopback_mode3 | uart_tb | 3 | 115200 | regs/uart_mode3.hex |
| | uart_loopback_mode5 | uart_tb | 5 | 9600 | regs/uart_mode5.hex |

The plan also says how each reaches the test. A value goes in an argument such as `+MODE=3`. A file goes in an argument such as `+REGFILE=<path>`, or as a copy under a fixed name in the run's directory. The testbench reads an argument with `$value$plusargs`. A test whose file is missing is not started, and each attempt records the SHA-256 of the file it used, so that a changed file is not taken for the same test. [Settings files of a test](docs/PLAN.md#settings-files-of-a-test) · [How the testbench receives them](docs/PLAN.md#how-the-testbench-receives-them) · [Settings of an environment](docs/PLAN.md#settings-of-an-environment)

## How a regression will work

The proposed runner will read Excel, CSV, TOML or JSON into one plan. It will run selected tests in parallel, then check each run's exit code and required or forbidden log patterns. For a runner script it will also check the JUnit result. The report will group the outcomes by verification item. [Plan formats](docs/PLAN.md#verification-plan) · [Judging rules](docs/PLAN.md#judging)

![The proposed runner reads the verification plan, runs the selected tests and turns their exit codes and logs into regression results and reports.](docs/images/regression-flow.svg)

For example, a directed FIFO test writes A and then B, reads twice, and checks that A comes out before B. With no seed configured, the runner will run this test once per regression. The same plan can add a randomized FIFO test that varies reads and writes to exercise more sequences. For that test, the result will include the seed so a failure can be replayed. [Seed settings](docs/PLAN.md#seeds) · [Example verdict across three seeds](docs/images/seed-verdict.svg)

| Planned output | What it answers | Milestone |
| --- | --- | --- |
| `plan.json` | What verification plan was executed? | M2 |
| `results.jsonl` | Which test ran, what command was used, how did it end, and where is its log? | M1 |
| `summary.md` | Which items need attention, and was the regression partial or interrupted? | M1 |
| `junit.xml` | Which runs should the CI system show as failed? | M1 |
| Progress in the terminal | How far has the regression got, and what has failed so far? | M1 |
| `report.xlsx` | How did each verification item fare? Results appear beside the plan rows or in a copy of the team's template. | M2 |

Run `kirimasim-regress report out/nightly` to create a workbook from a saved run. Text plans use the generic layout. For a copy of the plan workbook, give the original with `--plan`. Use `--generic` if the original workbook is unavailable. [Reporting](docs/PLAN.md#report) · [Example template](examples/report-template/README.md)

## Requirements

| Software | What it is for | From |
| --- | --- | --- |
| Python 3.11 or later, Git | The example generator and its unit tests, and later the runner | Now |
| openpyxl | Writing the example workbook today. Later, reading plans from Excel workbooks and writing Excel reports; the runner needs it from the start | Now |
| Icarus Verilog | The Icarus Verilog adapter and the acceptance corpus | M1 |
| kirimasim, latest main | The kirimasim adapter, which reads the result file of P10 M1 | M1 |
| Verilator | The Verilator adapter, which also measures code coverage | M3 |

Excel itself is not needed to run a plan, and a plan written in TOML needs no Excel at all. The runner targets Linux and macOS. Windows is not supported at first. [Where it runs](docs/PLAN.md#where-it-runs) · [Which kirimasim](docs/FAQ.md#which-kirimasim-will-the-runner-need)

## Roadmap

![The milestones from M0 to M6 in order, with what each waits for: kirimasim P10 M1 for M1, kirimasim P5.5 and P10 M2b for M3b, Verilator for M3c, Slurm for M5, and kirimasim P9 and P11 for M6.](docs/images/milestones.svg)

| Milestone | Planned scope |
| --- | --- |
| M0 | Package layout, contributor rules and CI on Linux and macOS. The project license is in place. Implemented on 2026-12-01. Formal completion approval is unrecorded. [M0 proposal](docs/notes/m0-proposal.md) |
| M1 | Plans read from Excel workbooks and text files, plan validation, local parallel runs, judging, and acceptance against the reference runner. M1a, reading and checking plans, M1b, running runner-script tests, M1c, judging and the adapters of Icarus Verilog and kirimasim, and M1d, the TOML copy of a workbook, were implemented on 2026-12-01, and the acceptance runs of M1e agree job by job with the corpus's reference runner ([record](docs/notes/m1e-acceptance.md)); the maintainer accepted M1 on 2026-12-01. The tool also runs kirimasim's own suite, kirimasim-tests, one job for each of its 22,773 tests, with the result of its nightly for each ([record](docs/notes/m1e-kirimasim-tests.md)). [M1a](docs/notes/m1a-proposal.md) · [M1b](docs/notes/m1b-proposal.md) · [M1c](docs/notes/m1c-proposal.md) · [M1d](docs/notes/m1d-proposal.md) |
| L1 and L2 | The local GitLab checks matched GitHub on Linux and macOS. The Linux acceptance regressions matched their references and kept the JUnit results and full artifacts. [Local GitLab CI plan](docs/PLAN.md#milestones) |
| M2 | Excel reports and regeneration from saved results are implemented. GitLab keeps reports for completed regressions and can publish to a mounted share. [M2 proposal](docs/notes/m2-proposal.md) |
| M3 | `run --coverage` collects named log goals (M3a), Verilator functional coverage (M3b) and Verilator 5.052 RTL code coverage (M3c). The kirimasim functional adapter awaits the public coverage writer. [Coverage in the plan](docs/PLAN.md#coverage-and-random-verification) |
| M4 | `diff` compares saved results, `run --rerun` replays failed pairs, `run --until-goals` explores seeds within a budget, and `seeds` suggests a short regression from saved coverage. [Comparison](docs/notes/m4-diff-proposal.md) · [Replay](docs/notes/m4-rerun-proposal.md) · [Exploration](docs/notes/m4-exploration-proposal.md) · [Seed advice](docs/notes/m4-seeds-proposal.md) |
| M5 | `run --backend slurm` runs builds and tests in Slurm arrays. The backend matched local verdicts across two Linux nodes sharing NFS with Slurm 23.11.4. Worker loss and recovery were checked. [M5a command transport](docs/notes/m5a-slurm-proposal.md) · [M5b acceptance](docs/notes/m5b-slurm-backend-proposal.md#acceptance-record) |
| M6 | `triage` groups failure symptoms. `wave-diff` finds the first observed difference in VCD or FST and can open both files in Surfer at that time. `view` opens a saved failure, and `bisect` finds where it began in Git history. [M6a failure groups](docs/notes/m6a-failure-signatures-proposal.md) · [M6b VCD comparison](docs/notes/m6b-wave-diff-proposal.md) · [M6c Surfer](docs/notes/m6c-surfer-view-proposal.md) · [M6d bisection](docs/notes/m6d-bisect-proposal.md) · [M6e paired views](docs/notes/m6e-paired-surfer-proposal.md) · [M6f FST comparison](docs/notes/m6f-fst-comparison-proposal.md) |
| M7 | Runner-script measurements support unit checks, decimal bounds and absolute tolerances. JUnit records the verdicts and Excel records the values and rules. [ngspice acceptance](docs/notes/m7-measurements-proposal.md#acceptance-record) |
| M8 | Runner scripts record formal checks in a versioned manifest. Rules judge their statuses and ask a least depth of a bounded result. JUnit records each rule, and Excel lists each check. [Acceptance on corpus formal examples](docs/notes/m8-formal-proposal.md#acceptance-record) |

The design plan gives the acceptance criteria for each milestone. openpyxl is required from M1a to read Excel plans, and M2 also uses it for Excel reports. The plan's "Approvals this plan needs" lists pending decisions, including contributor rules. [Milestone criteria](docs/PLAN.md#milestones) · [Approvals](docs/PLAN.md#approvals-this-plan-needs)

## Repository contents

| Path | Content |
| --- | --- |
| `docs/PLAN.md` | The design plan: inputs, running, judging, coverage, outputs, milestones and the approvals it needs |
| `docs/GLOSSARY.md`, `docs/FAQ.md` | Terms and frequent questions |
| `docs/notes/` | Proposals, one for each decision: M0, M1a to M1e, local GitLab CI and the M5 workload manager |
| `docs/images/` | The diagrams of the documents, in English and Japanese |
| `examples/lsi-verification-handbook/` | The generator of the acceptance plan, and its guide |
| `examples/kirimasim-tests/` | The generator of the plan of kirimasim-tests, one job for each test, and its guide |
| `tests/` | Unit tests of the command, the generator and the checks |
| `src/kirimasim_regress/` | The package and its command `kirimasim-regress` (M0) |
| `tools/` | `check_docs.py`, the checks of the documents, and `local_ci.py`, every check before a push |
| `.github/workflows/` | CI, which runs `tools/local_ci.py` on Linux and macOS |
| `CONTRIBUTING.md`, `AGENTS.md`, `CLAUDE.md` | The rules for contributors and AI assistants |
| `HANDOFF.md` | Where the work stands and what comes next, for an AI assistant that takes it over |

Every document is written in English, with a Japanese version beside it (`X.ja.md`); where they differ, the English one applies. The rules for contributors are in [CONTRIBUTING.md](CONTRIBUTING.md).

## The kirimasim series

This repository is part of the kirimasim series. [kirimasim's README](https://github.com/kurochan001/kirimasim#related-repositories) shows how the repositories relate, and [Revisions run together](https://github.com/kurochan001/kirimasim/blob/main/docs/COMPATIBILITY.md) lists the revisions that have been run with each other.

| Repository | What it is |
| --- | --- |
| [kirimasim](https://github.com/kurochan001/kirimasim) | The SystemVerilog simulator |
| [kirimasim-tests](https://github.com/kurochan001/kirimasim-tests) | Conformance tests of IEEE 1800-2023 for simulators |
| [kirimasim-uvm-tests](https://github.com/kurochan001/kirimasim-uvm-tests) | Conformance tests of IEEE 1800.2-2020 (UVM) for simulators |
| [kirimasim-regress](https://github.com/kurochan001/kirimasim-regress) | Regression testing from a verification plan, with Excel reports (this repository) |
| [kirimasim-bench](https://github.com/kurochan001/kirimasim-bench) | Speed comparisons of SystemVerilog simulators by one written method |
| [kirimaspice](https://github.com/kurochan001/kirimaspice) | The sister project: a SPICE circuit simulator |
| [kirimasim-ams](https://github.com/kurochan001/kirimasim-ams) | The VPI bridge for mixed-signal simulation with kirimaspice |
| [kirimasim-fmi](https://github.com/kurochan001/kirimasim-fmi) | An FMI 3 co-simulation master |
| [lsi-verification-handbook](https://github.com/kurochan001/lsi-verification-handbook) | A handbook of LSI verification whose runnable examples also check kirimasim |
| [kurochan001/slang](https://github.com/kurochan001/slang) | The fork of slang that kirimasim builds its front end from |

## License

kirimasim-regress is licensed under the Apache License 2.0 with LLVM Exceptions (`Apache-2.0 WITH LLVM-exception`). [License text](LICENSE)
