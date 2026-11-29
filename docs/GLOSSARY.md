# Glossary

[日本語](GLOSSARY.ja.md) · [Project README](../README.md) · [FAQ](FAQ.md) · [Design plan](PLAN.md)

The example generator already writes verification plans. The terms for running tests, judging results and reporting coverage describe the proposed runner.

[Plans and tests](#plans-and-tests) · [Runs and results](#runs-and-results) · [Coverage](#coverage) · [CI and scheduling](#ci-and-scheduling) · [kirimasim phases and terms](#kirimasim-phases-and-terms)

## Plans and tests

| Term | Meaning in kirimasim-regress |
| --- | --- |
| Verification plan | Describes what to verify, which tests to run and how to judge them. The example generator writes this plan as JSON or TOML. |
| <a id="verification-item"></a>Verification item | A requirement or behavior with its own ID and verdict. For example, `FIFO-001` can group several tests that check FIFO ordering. |
| Test | A named way to exercise an item. It identifies the build or runner script, its arguments and any seeds. One test can produce several runs. |
| Build | A named configuration that identifies the simulator, design sources, top and options. Several tests can share it. |
| Adapter | The part of the runner that knows how to invoke a simulator and interpret its exit code and output. |
| Runner script | An existing program that drives a test. The plan identifies the script, its arguments and the JUnit XML file it writes. |
| Source registry / parameter matrix | The example generator reads `tools/regressions.json`. A matrix lists choices for each parameter. For example, three FIFO depths and two widths produce six named tests. |
| <a id="plan-root"></a>Plan root | Base directory for script paths in a plan. The proposed runner uses the plan file’s directory by default. Set `--root` to the corpus checkout when the plan is stored elsewhere. |
| Workbook mapping | Identifies the sheet, header row and columns in a team’s Excel workbook. The planned reader uses the mapping to turn the team’s column names into plan fields. |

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

## CI and scheduling

| Term | Meaning in kirimasim-regress |
| --- | --- |
| GitLab Runner | The agent that executes a GitLab CI job. The proposal has one CI job start one regression. A runner script inside the plan drives an individual test. |
| <a id="cpu-budget"></a>Job pool / CPU budget | On one machine, `-j N` gives the pool N CPU slots. A job requesting `cpus = 2` occupies two slots while it runs. Shared builds also consume slots. |
| Backend | The part of the regression tool that schedules work. It can use the local pool or submit work to a cluster. The simulator adapter handles how each test runs and how to read its result. |
| Slurm / job array | Slurm is the selected workload manager for M5 on Linux. An array submits several jobs with the same initial resource request. In `--array=0-15%4`, the indices identify 16 jobs and the limit allows four to run together. |
| CI artifact | A file or directory retained by CI after a job ends. L2 plans to retain logs and machine-readable results even for a completed failing job. The commit SHA and pipeline ID identify the run. |

[Local GitLab milestones](PLAN.md#milestones) · [Slurm decision and proposed mapping](notes/m5-workload-manager-proposal.md#mapping-the-local-plan-to-slurm)

## kirimasim phases and terms

| Term | Meaning in kirimasim-regress |
| --- | --- |
| Phase / milestone | kirimasim divides its work into phases P0 to P11, and a phase into milestones such as P10 M1. This tool's own milestones are M0 to M6, with L1 and L2. |
| P5 / P5.5 | kirimasim's planned testbench phase: constrained randomization, concurrent assertions and coverage. P5.5 is its coverage milestone. M3b reads functional coverage from it and from P10 M2. |
| P8 | Design introspection, proposed: the design hierarchy and a saved design database. Its milestone P8 M1b gives the design fingerprint. Until then the tool uses the SHA-256 of the input files. |
| P9 | Control of a simulation from Python, proposed. M6 uses it to open a failing run for interactive debugging. |
| P10 | Stable outputs for regression tools. M1, the result file of `--result=<file>` and `--fail-on-error`, is on kirimasim's main. M2, the coverage JSON and its merge rule, and M3, the fingerprint in the result file, are proposed. |
| P11 | Checkpoints, snapshots and a per-slot state digest, proposed. M6 uses them to rerun around a failure and to find where two runs first differ. |
| P12 | A phase this project proposes to kirimasim for code coverage of the design. kirimasim has no plan for it yet. [What this tool asks of it](PLAN.md#what-this-tool-asks-of-a-code-coverage-in-kirimasim) |
| Tier 1 / tier 2 | kirimasim's execution tiers. Tier 1 runs the design on its VM. Tier 2 runs C++ generated for eligible RTL, with `--tier=native`. The plan expects the same result file from both and asks the same of coverage counts. |
| Latest main | The newest commit on kirimasim's main branch. The tool targets it, because the 0.3.0 release has no P10 M1. The project version of main is still 0.3.0, so record the commit that `kirimasim --version` prints. |

[kirimasim phases](https://github.com/kurochan001/kirimasim/blob/5e41c1d1/README.md#phases) · [What this tool needs from kirimasim](PLAN.md#what-this-tool-needs-from-kirimasim)
