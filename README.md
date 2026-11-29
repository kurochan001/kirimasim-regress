# kirimasim-regress

[日本語](README.ja.md)

[Generate an example plan](#generate-an-example-plan) · [How a regression will work](#how-a-regression-will-work) · [Roadmap](#roadmap) · [Design plan](docs/PLAN.md) · [Glossary](docs/GLOSSARY.md) · [FAQ](docs/FAQ.md)

[![Runner: proposed](https://img.shields.io/badge/runner-proposed-875400)](docs/PLAN.md)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-326487?logo=python&logoColor=white)](#generate-an-example-plan)
[![Target platforms: Linux and macOS](https://img.shields.io/badge/target-Linux%20%2F%20macOS-40556B)](docs/PLAN.md#where-it-runs)
[![License: Apache-2.0 WITH LLVM-exception](https://img.shields.io/badge/license-Apache--2.0%20WITH%20LLVM--exception-blue)](LICENSE)

kirimasim-regress is a proposed tool for rerunning a SystemVerilog verification plan after a design or testbench change. It will report which requirements still pass and link each failure to its log and the command that reproduces it. A plan can include directed tests with fixed inputs, tests that reproduce past bugs, and randomized tests where varying the stimulus is useful.

As of 2026-11-29, you can generate an example plan and inspect the exact tests it contains. The runner, simulator adapters and report generation are at the proposal stage. The first planned adapters will drive the latest main of kirimasim and Icarus Verilog as external commands. Teams will keep their verification plans and report templates in their own workspaces. [kirimasim simulator](https://github.com/kurochan001/kirimasim) · [Design plan](docs/PLAN.md)

## Generate an example plan

From the root of this repository, use Git and Python 3.11 or later. The generator uses the Python standard library and runs without a simulator. The following commands create a fresh checkout of the example collection and pin it to the revision used for acceptance.

```sh
git clone https://github.com/kurochan001/lsi-verification-method.git ../lsi-regress-example
git -C ../lsi-regress-example switch --detach 2a9aa2f
python3 examples/lsi-verification-method/make_plan.py \
    --lsi ../lsi-regress-example --out lsi-smoke.json
```

```text
139 examples, 166 tests -> lsi-smoke.json
```

The generator reads `tools/regressions.json`, selects simulation examples that use only `iverilog` and `vvp`, and expands each parameter combination into a named test. Three entries from the pinned registry show how 139 examples become 166 tests. [Source registry at 2a9aa2f](https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f/tools/regressions.json)

| Example | Parameters in the registry | Tests in the plan |
| --- | --- | --- |
| `local-fifo` | Depth 1, 3 or 8 × width 8 or 16 | 6, including `local-fifo-depth3-width8` |
| `local-apb` | Wait cycles 0, 1 or 3 | 3, including `local-apb-wait0` |
| `local-cordic` | One configuration | 1, named `local-cordic` |

Open `lsi-smoke.json` and look for a test name to find its runner script and arguments. For this collection, the generator passes `--profile smoke` and `--seed 17` by default. Use `--out lsi-smoke.toml` to write the same plan as TOML. Both forms record the source commit and the registry's SHA-256. [Example guide](examples/lsi-verification-method/README.md) · [Generator](examples/lsi-verification-method/make_plan.py)

The generator's unit tests run from this repository alone.

```sh
python3 -m unittest discover -s tests
```

## How a regression will work

The proposed runner will read Excel, CSV, TOML or JSON into one plan. It will run selected tests in parallel, then check each run's exit code and required or forbidden log patterns. For a runner script it will also check the JUnit result. The report will group the outcomes by verification item. [Plan formats](docs/PLAN.md#verification-plan) · [Judging rules](docs/PLAN.md#judging)

![The proposed runner reads the verification plan, runs the selected tests and turns their exit codes and logs into regression results and reports.](docs/images/regression-flow.svg)

For example, a directed FIFO test writes A and then B, reads twice, and checks that A comes out before B. With no seed configured, the runner will run this test once per regression. The same plan can add a randomized FIFO test that varies reads and writes to exercise more sequences. For that test, the result will include the seed so a failure can be replayed. [Seed settings](docs/PLAN.md#seeds) · [Example verdict across three seeds](docs/images/seed-verdict.svg)

| Planned output | What it answers | Milestone |
| --- | --- | --- |
| `results.jsonl` | Which test ran, what command was used, how did it end, and where is its log? | M1 |
| `summary.md` | Which items need attention, and was the regression partial or interrupted? | M1 |
| `junit.xml` | Which runs should the CI system show as failed? | M1 |
| `report.xlsx` | How did each verification item fare? Results appear beside the plan rows or in a copy of the team's template. | M2 |

## Roadmap

| Milestone | Planned scope |
| --- | --- |
| M0 | Package layout, contributor rules and CI on Linux and macOS. The project license is in place. |
| M1 | Plan validation, local parallel runs, judging, and acceptance against the reference runner |
| L1 and L2 | Local GitLab CI is approved to start after M1e. L1 repeats the GitHub checks on Linux and macOS runners. L2 keeps JUnit results and artifacts from the acceptance regression locally. [Local GitLab CI plan](docs/PLAN.md#milestones) |
| M2 | Excel reports from a verification workbook or a team's template |
| M3 | Named goals from logs, functional coverage and RTL code coverage |
| M4 | Compare regressions and rerun failed tests. For randomized tests, replay recorded seeds or explore new ones for unmet goals. |
| M5 | Slurm selected for cluster regressions on Linux. Backend planning follows M4. [Scheduler decision](docs/notes/m5-workload-manager-proposal.md) |
| M6 | Investigate failures with waveforms, checkpoints and comparisons between runs |

The design plan gives the acceptance criteria for each milestone. The maintainer approved openpyxl for Excel plans in M1d and Excel reports in M2. The plan's "Approvals this plan needs" lists pending decisions, including contributor rules. [Milestone criteria](docs/PLAN.md#milestones) · [Approvals](docs/PLAN.md#approvals-this-plan-needs)

## License

kirimasim-regress is licensed under the Apache License 2.0 with LLVM Exceptions (`Apache-2.0 WITH LLVM-exception`). [License text](LICENSE)
