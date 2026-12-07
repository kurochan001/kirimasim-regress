# Glossary

[日本語](GLOSSARY.ja.md) · [Project README](../README.md) · [FAQ](FAQ.md) · [Design plan](PLAN.md)

The example generator already writes verification plans. The terms for reading and checking plans, running tests, judging results and reporting coverage describe the proposed runner.

[Plans and tests](#plans-and-tests) · [Runs and results](#runs-and-results) · [Coverage](#coverage) · [CI and scheduling](#ci-and-scheduling) · [kirimasim phases and terms](#kirimasim-phases-and-terms)

## Plans and tests

| Term | Meaning in kirimasim-regress |
| --- | --- |
| Verification plan | Describes what to verify, which tests to run and how to judge them. The example generator writes this plan as a workbook, JSON or TOML. |
| <a id="verification-item"></a>Verification item | A requirement or behavior with its own ID and verdict. For example, `FIFO-001` can group several tests that check FIFO ordering. |
| Test | A named way to exercise an item. It identifies the build or runner script, its arguments and any seeds. One test can produce several runs. |
| Build | A named configuration that identifies the simulator, design sources, top and options. Several tests can share it. |
| Adapter | The part of the runner that knows how to invoke a simulator and interpret its exit code and output. |
| Runner script | An existing program that drives a test. The plan identifies the script, its arguments and the JUnit XML file it writes. |
| Source registry / parameter matrix | The example generator reads `tools/regressions.json`. A matrix lists choices for each parameter. For example, three FIFO depths and two widths produce six named tests. |
| <a id="plan-root"></a>Plan root | Base directory for script paths in a plan. The proposed runner uses the plan file’s directory by default. Set `--root` to the corpus checkout when the plan is stored elsewhere. |
| Workbook mapping | Identifies the sheet, header row and columns in a team’s Excel workbook. The planned reader uses the mapping to turn the team’s column names into plan fields. The generic layout is the built-in mapping. |
| Plan defaults | Values that apply to every test that does not set its own, such as the time limit, the pass rules and the first seed. They stand in the sheet `defaults` or the TOML table `[defaults]`. Every default that the plan does not set is documented; there are no hidden ones. |
| Priority / tag | `priority` is a whole number for an item: 1 starts first, and items without one start after those with one. `tags` are names on a test, such as `smoke` or `nightly`, and `--tag` selects tests by them. |
| Skip | A test with a `skip` reason is not run, and the report shows the reason apart from the passes. It is the only way to switch a test off: hidden rows, filtered rows and hidden sheets are read like any others. |
| Plan validation | `plan validate` reads a plan in any of its four forms and reports every problem with its sheet and cell, or its line. An error stops a run, for example a test name used twice or an invalid pattern. A warning does not, for example a test without a time limit. `run` makes the same check first. |
| TOML copy / plan digest | `plan export` writes `plan.toml` beside a workbook, so that git shows a plan's changes line by line. Its header holds the SHA-256 of the plan as normalized JSON, which does not change when an unchanged plan is saved again. `plan check` fails when the copy is stale. A TOML plan without a workbook is not a copy: it is the plan itself, edited by hand. `plan export --xlsx` writes a workbook back from a TOML plan, without the original formatting. |
| Acceptance corpus / reference runner | The examples of lsi-verification-handbook at `2a9aa2f`, on which M1 is accepted. That repository's `tools/run_regression.py` and its "Kirimasim latest" workflow are the reference: M1e compares each job's verdict with theirs. |
| Settings file | A file that one test reads, most often a register settings file. The plan names it by kind, such as `REGFILE`, and says how it reaches the test: in an argument, or as a copy under a fixed name. Each attempt records its SHA-256. |
| Parameter | A named value of one test, such as a mode number or a baud rate, written in a column of its own and passed by a rule such as `+{name}={value}`. A parameter that is fixed when the design is built is a build, not one of these. |
| Configuration file | A TOML file that says how one environment runs a plan: which command a simulator's name means, the backend, the default `-j`, the grace period. A project commits one, and a person or a machine can override it. It is apart from the plan, which says what to verify, and from a test's settings file. |
| Named path | A path that differs between machines, such as where the UVM library is. The configuration file gives it a name, and the plan writes the name in braces, as in `{uvm_home}`. |

## Runs and results

| Term | Meaning in kirimasim-regress |
| --- | --- |
| Regression | One execution of the selected part of a verification plan. Its results record which tests and seeds were selected. |
| Seed / master seed | A seed selects a random sequence for a test. When exploring new seeds, the runner uses one recorded master seed to derive the individual test seeds. |
| <a id="run-attempt"></a>Run / attempt | A run is one test with one seed, or with no seed specified. Repeating that test with the same seed creates another attempt with its own log and output directory. |
| Job | The unit that the scheduler starts and times. Both a build and a test run can be jobs. |
| Verdict | The outcome assigned to a run or item. The planned classes are pass, fail, error, timeout and not run. An item's verdict combines the selected runs and, from M3, its required coverage goals. |
| JUnit XML | A test result format read by CI. A runner script supplies JUnit results to the regression tool. The tool in turn writes a regression-wide JUnit file with one case per attempt. The case name includes the test name, seed (or `unseeded`) and attempt number. |
| `results.jsonl` | The proposed results file. Each line is a JSON record for one build or one attempt. An attempt record includes the command, seed, verdict and path to its logs. |
| Pass rule | Conditions for one run. The plan lists accepted exit codes. It can also require a log pattern with `require` or reject a pattern with `forbid`. |
| Known failure | A failing test linked to an issue through `known_issue`. The report counts these failures separately and flags a linked test that starts passing. |
| Partial regression | A regression over a chosen subset, for example one tag. Tests outside the selection keep the reason “not selected”. The summary identifies the subset even if every selected test passes. |
| Design fingerprint | Identifies the design inputs used for a run. When comparing repeated seeds, check the fingerprint, plan and simulator version so that the two runs describe the same experiment. |
| `regression.json` | Planned record for the whole regression. It stores the selection, versions, seed settings and completion status. Use it alongside the per-attempt rows in `results.jsonl`. |
| Timeout / command timeout | `timeout` limits a whole job in wall-clock time, with every process it started. `command_timeout` is passed to a runner through `timeout_arg` and limits each command inside it. A job can reach its timeout while a command still has time left. |
| Not run / incomplete | Not run is a verdict with a reason: not selected, skipped, blocked by a failed build, or cut off by an interrupt. An interrupted regression starts no new job, writes the results so far and is marked incomplete. |
| First error | The first failure message of a run, with its simulation time and source position when the simulator gives them. The report shows it for each failing run, and kirimasim's result file holds it as data (`first_error`). |
| Diagnostic rerun | A rerun of a failed attempt with waveforms, as the next attempt in the same regression. It has its own log, output and result row. The first failure stays, even when the rerun passes. |
| Surfer | An open-source waveform viewer (EUPL-1.2) that reads VCD, FST and GHW and runs on Linux, macOS and Windows. M6 opens a failure's waveform in it with `view`. |
| WCP | The Waveform Control Protocol, through which another tool tells a waveform viewer what to show: load a file, add signals, move the cursor, add markers. The viewer is the host. |
| Regression exit code | The one code that CI receives for a whole regression. 0: every selected test and applicable required goal passed. 1: a selected test did not pass, or cleanup failed; in the M1 draft also when only known failures fail. 2: the command line or the plan is invalid. 130: interrupted. |
| Result file (`kirimasim.result/1`) | The JSON file that kirimasim writes for a run given `--result=<file>` (P10 M1). The adapter reads from it the stage where the run ended, the reason and the first error. Readers ignore fields they do not know. |
| Fixed seeds / exploring seeds | Fixed seeds are a list: those of the short regression and every seed that once failed. Exploring seeds are new at each regression (`--random-seeds`) and are derived from the master seed. The plan and the report keep the two apart. |
| Round / budget | From M4, exploring seeds run in rounds. The seeds of a round are fixed before it starts. Another round starts only while goals are open and the plan's budget of rounds, seeds or time remains. |
| Settings in effect | The settings that a run used, after arguments, the personal configuration file and the project's file were applied in that order of precedence. `run --list` prints them and `regression.json` records them, each with the place it came from. |

## Coverage

| Term | Meaning in kirimasim-regress |
| --- | --- |
| Named log goal | A condition the testbench reports under a name, for example `COVER reset/empty`. M3a counts matching log entries for each verification item. |
| <a id="functional-coverage"></a>Functional coverage | Tracks which behaviors required by the specification occurred, such as a FIFO reaching full. M3b reads simulator measurements from covergroups and assertion cover statements. |
| Coverpoint / bin / cross | A coverpoint samples a value or expression. A bin groups values or transitions to count. A cross tracks combinations, such as FIFO occupancy and operation. |
| Function coverage | Records which functions were called. A call to a FIFO write function alone does not show whether the FIFO reached full. |
| <a id="code-coverage"></a>RTL code coverage | Measures which parts of the design were exercised, such as lines, branches and signal toggles. M3c reports it for a chosen design scope within a build. |
| Hit | One recorded occurrence of a coverage goal. Only hits from passing runs with compatible build and measurement settings count toward the merged result. |
| Unreached / unmeasured | An unreached point was measured and received zero hits. An unmeasured point has no measurement, for example when the simulator cannot report that metric. |
| Exclusion | A reviewed decision to remove a coverage point from the denominator. The plan records the reason, evidence and approver. The report shows the figures before and after exclusions. |
| Merge | Adding up the counts of the same points over several runs. Only passing runs with the same build, design fingerprint, measuring options, simulator version and exclusions are merged, and the merged counters must equal the sum of the runs' counters. |
| Goal scope (`over`) | What a goal is judged over: all passing runs of the item (the default), the runs of one test, or each passing run by itself (`over = "run"`). Goals are checked for each build. |
| `coverage_goal_unmet` | The reason an item fails, from M3, when every selected run passed but a required goal was missed or not measured. The report gives the goal, its target, and the measured value or "not measured". |
| Line / branch / expression / toggle / FSM | The kinds of code coverage: which lines, branches and expressions ran, which signals toggled, and which states and transitions of an FSM occurred. What counts as one of each differs between tools and versions. |

## CI and scheduling

| Term | Meaning in kirimasim-regress |
| --- | --- |
| GitLab Runner | The agent that executes a GitLab CI job. One CI job starts one regression. A runner script inside the plan drives an individual test. |
| <a id="cpu-budget"></a>Job pool / CPU budget | On one machine, `-j N` gives the pool N CPU slots. A job requesting `cpus = 2` occupies two slots while it runs. Shared builds also consume slots. |
| Backend | The part of the regression tool that schedules work. It can use the local pool or submit work to a cluster. The simulator adapter handles how each test runs and how to read its result. |
| Slurm / job array | Slurm is the selected workload manager for M5 on Linux. An array submits several jobs with the same initial resource request. In `--array=0-15%4`, the indices identify 16 jobs and the limit allows four to run together. |
| CI artifact | A file or directory retained by CI after a job ends. L2 plans to retain logs and machine-readable results even for a completed failing job. The commit SHA and pipeline ID identify the run. |
| L1 / L2 | The local GitLab CI stages between M1e and M2. L1 runs the M0 checks on Linux and macOS Runners and compares them with GitHub at the same SHA. L2 runs the M1e acceptance on the Linux Runner and keeps its JUnit and artifacts. |
| Source of record | GitHub, which holds the published commits and the public merge and release checks. The local GitLab supplies acceptance evidence. The same commit is pushed to GitHub first, then to GitLab. |

[Local GitLab milestones](PLAN.md#milestones) · [Slurm decision and proposed mapping](notes/m5-workload-manager-proposal.md#mapping-the-local-plan-to-slurm)

## kirimasim phases and terms

| Term | Meaning in kirimasim-regress |
| --- | --- |
| Phase / milestone | kirimasim divides its work into phases P0 to P13, and a phase into milestones such as P10 M1. This tool's own milestones are M0 to M6, with L1 and L2. |
| P5 / P5.5 | kirimasim's planned testbench phase: constrained randomization, concurrent assertions and coverage. P5.5 is its coverage milestone. M3b reads functional coverage from it and from P10 M2b. |
| P8 | Design introspection, proposed: the design hierarchy and a saved design database. Its milestone P8 M1b gives the design fingerprint. Until then the tool uses the SHA-256 of the input files. |
| P9 | Control of a simulation from Python, proposed. M6 uses it to open a failing run for interactive debugging. |
| P10 | Stable outputs for regression tools. M1, the result file of `--result=<file>` and `--fail-on-error`, is on kirimasim's main. M2a, the coverage file with the kinds of code coverage and its merge rule, M2b, which adds the functional kinds, and M3, the fingerprint in the result file, are proposed. |
| P11 | Checkpoints, snapshots and a per-slot state digest, proposed. M6 uses them to rerun around a failure and to find where two runs first differ. |
| P12 | kirimasim's phase for code coverage of the design, proposed on 2026-11-30 at the maintainer's request. Its place is chosen: M1 after P4's exit and P8 M1, with P10 M2a. Until it is done, M3c uses Verilator. [What this tool asks of it](PLAN.md#what-this-tool-asks-of-a-code-coverage-in-kirimasim) |
| P13 | Working with the Surfer waveform viewer, approved on 2026-11-30 and not started. `view` needs none of it; with P9, its M3 and M4 let Surfer follow a paused run or show it live. [P13 plan](https://github.com/kurochan001/kirimasim/blob/main/docs/notes/p13-waveform-viewer-plan.md) |
| Tier 1 / tier 2 | kirimasim's execution tiers. Tier 1 runs the design on its VM. Tier 2 runs C++ generated for eligible RTL, with `--tier=native`. The plan expects the same result file from both and asks the same of coverage counts. |
| Latest main | The newest commit on kirimasim's main branch. The tool targets it, because the 0.3.0 release has no P10 M1. The project version of main is still 0.3.0, so record the commit that `kirimasim --version` prints. |

[kirimasim phases](https://github.com/kurochan001/kirimasim/blob/6703a5b0/README.md#phases) · [What this tool needs from kirimasim](PLAN.md#what-this-tool-needs-from-kirimasim)
