# Using it with kirimasim-uvm-template

[日本語](UVM_TEMPLATE.ja.md) · [Project README](../README.md) · [FAQ](FAQ.md) · [Design plan](PLAN.md)

[kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) is a UVM verification environment to copy. It holds the item table, the testbench and the runners. kirimasim-regress runs and judges its regressions. [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) shows the saved results. This page says who does what, and how to go from a failure to its fix.

Everything here was tried on 2026-12-24, unless a line says otherwise: template `1c39c8a`, kirimasim-regress `ee3f6af` and, for `triage`, `bisect` and `view`, `ea9b493`, kirimasim 0.7.1 (`e7a1e0c8`), Python 3.13 and Ubuntu 24.04 with two CPUs. UVM was 2020.3.1 (`78c0654` of accellera-official/uvm-core), as the pinned 2020.3.2 was not reachable from that workspace. Repeat the steps with it.

[Who does what](#who-does-what) · [Run a regression](#run-a-regression) · [From a failure to its fix](#from-a-failure-to-its-fix) · [Group the failures](#group-the-failures) · [Look at the results in VS Code](#look-at-the-results-in-vs-code) · [What is missing](#what-is-missing)

## Who does what

![The template gives the item table and the runners. kirimasim-regress checks the plan, starts the jobs and judges their evidence. dv.py, CI, Excel and kirimasim-vscode read the saved results.](images/uvm-template-roles.svg)

| Task | Template | kirimasim-regress | kirimasim-vscode |
| --- | --- | --- | --- |
| What to verify | The item table in Excel and its TOML copy | Checks the copy (`plan validate`, `plan check`) | - |
| Building the testbench | `sim.py`, once for all tests that share a build | - | - |
| Running | The runners start kirimasim, UVM and the checkers | Seeds, `-j`, time limits, ending every process | - |
| Judging one simulation | `scripts/verdict.py` reads the log and the result file, and writes `junit.xml` | Takes the exit code and `junit.xml` | - |
| Judging limits and formal checks | The runner writes `measurements.json` and `formal.json` | Applies the limits and rules of the table | - |
| Coverage | `dv.py cov-report` adds it up. `evidence.py` judges it | Reads covergroups, cover statements and code coverage from the case files saved by the simulation runner | Opens the file of one simulation |
| Triage | Prints the command that repeats a run | `triage`, `run --rerun`, `bisect`, `diff`, `view` | Lists the attempts, shows `output.log` |
| Reports | One summary, the sign-off record | `report.xlsx`, `junit.xml`, `summary.md` | - |

## Run a regression

The template has a command of its own, which calls this tool. Clone kirimasim-regress into the directory that `KIRIMA_TOOLS` names, as the template's [user manual](https://github.com/kurochan001/kirimasim-uvm-template/blob/main/docs/manual/USER_MANUAL.md#set-up) says.

```sh
python3 scripts/dv.py regress --tag smoke --out work/regress/first
```

It ran 11 simulations in 36 s, the build included. `--evidence` and `--formal` add two more regressions, so the directory has up to three parts:

| Directory | Content | Read it with |
| --- | --- | --- |
| `first/summary.md`, `summary.json` | The verdicts of all parts, the failures, the coverage and the versions | A person, `dv.py signoff`, `triage --parts` |
| `first/sim/` | The regression of the simulations | Every command of this page |
| `first/evidence/` | The items that rest on assertions, covers and covergroups | `triage`, `report` |
| `first/formal/` | The items that rest on a formal target | `triage`, `report` |
| `first/coverage/` | The merged coverage of the passing runs | A person, `dv.py unr` |

I checked the development command `triage --parts` on 2027-01-01. Give it the directory where the template wrote `summary.json`. With `v0.1.0`, use a child such as `triage work/regress/first/sim`. In the second command, `next` is the later regression.

```sh
kirimasim-regress triage --parts work/regress/first
kirimasim-regress triage --parts work/regress/next --earlier work/regress/first --json
```

For each parent, compare `summary.json` and `sim/regression.json` before replay. The [master seed check](notes/uvm-master-seed-proposal.md) accepts zero. A conflict in the current or earlier run returns 2 without a verdict. A missing simulation file gives 1 and leaves verified siblings visible.

If both headers agree but a row names an [unexpected seed](notes/snapshot-seeds-proposal.md), inspect the saved plan, the selection and the original results together. The replay list overrides a count in the plan. Exploration supplies one list per round. If an artifact is incomplete, restore a copy from the original worker and repeat the read.

In the [trial](notes/uvm-parts-proposal.md#acceptance-record), all 11 jobs in `sim` passed. In `evidence`, 22 of 27 jobs failed in 21 groups. The selection omitted `formal`. Start with the example in `evidence`. The log path is relative to the parent. A diagnostic rerun appears beside its original verdict. Only the first attempt counts as a job.

`--earlier` compares a part with its namesake when the plan digests match. In JSON, `parts[].triage` holds that part's single-directory result. Identify a group by the part name and `groups[].id` together. `diagnostics` gives both log paths. Jobs, plan items and simulations have separate counts.

The response schema is `kirimasim-regress.triage-parts/1`. The entries of `parts` are `sim`, `evidence` and `formal`, in that order. Their `state` is `complete`, `unselected`, `missing`, `unfinished` or `interrupted`. A null `triage` means the number of groups is unknown. Groups from unfinished or interrupted parts are provisional. Use `summary_sha256` to identify the parent summary and `triage.regression.results_sha256` for a child's results.

Exit `0` means every declared part was checked, even when a test failed. Missing inputs and interruptions give `1` with the readable parts. An inconsistent schema, path, plan, count or reference order gives `2` with the reason on standard error. Give `diff` and `report` the individual child directory.

The tool can also run the item table directly. Then there is no merged coverage and no common summary:

```sh
kirimasim-regress run vplan/cmd_dma_items.toml --root . --tag smoke --out work/direct
```

## From a failure to its fix

![Five steps: group with triage, look with run --rerun and view, find the change with bisect, confirm with run --rerun and diff, and keep the failed seed in the plan.](images/failure-to-fix.svg)

For the trial, the bug `crc_lost_term` of the template's `mutants/` was one commit among harmless ones. Set `KIRIMASIM` and `UVM_HOME` to absolute paths first. `bisect` works in work trees of its own, where `third_party/uvm` is missing.

```sh
P=vplan/cmd_dma_items.toml
N=work/regress/night/sim

kirimasim-regress triage $N
kirimasim-regress bisect $P --repo . --good <commit> --bad HEAD --failed $N \
    --test t_smoke --seed 1 --out ../bisect-1
kirimasim-regress run --rerun $N --root . --out work/confirm
kirimasim-regress diff $N work/confirm
```

| Step | Result of the trial | Limit today |
| --- | --- | --- |
| `triage` | One group for the 9 failures of `smoke` | Two assertions of one module make one group. See the next section |
| `run --rerun ... --wave-rerun` | Repeats the failure with its seed | No waveform until the runner takes `--waves` ([#1](https://github.com/kurochan001/kirimasim-uvm-template/issues/1)) |
| `view` | Not tried with a window. In a scratch copy whose runner took `--waves`, it gave 8435 ns and the scope for a failed assertion, and 595 ns for a UVM error | A UVM error has no scope, so name the signals in `wave_signals` or with `--signal`. With `$timeformat`, let the testbench print the unit |
| `bisect` | The right commit among five, with 4 trials in 29 s | The template needs an exit code of its own for a failed build ([#4](https://github.com/kurochan001/kirimasim-uvm-template/issues/4)) and `build_exit_codes` in the plan. Until then, a commit that does not build counts as failing |
| `run --rerun` after the fix | Ran the two failed jobs alone. Both passed | It uses the plan that was saved with the regression |
| `diff` | Named both verdicts that changed | The tests that did not run again show as `missing`. All changes are `unverified` until the runner writes `experiment.json` ([#3](https://github.com/kurochan001/kirimasim-uvm-template/issues/3)) |

After the fix, give the failed seed a row in the item table with the seed in brackets, such as `[2476748179]`. It then runs in every regression. A rerun that passes never replaces the failure in the first results.

## Group the failures

`triage` puts failures into one group when their first errors are the same after numbers, times and paths have been replaced. Where the first error comes from, in this order:

| Source | Example | What it gives |
| --- | --- | --- |
| The first error in the result file of kirimasim, when the simulator failed | `tb_top.u_dut.u_wr: Assertion failed` | The scope and the message of an assertion or of `$error` |
| The message in the JUnit file, without the name of the test | `UVM_ERROR tb/env/cmd_dma_scoreboard.svh(96) @ 595000: ...` | The message of UVM |
| The last line of the log | `sim.py: not run: the UVM release is not here` | Why the test could not run |

The first row is there because the runner reports a failed assertion only as `the exit code is 1`. A trial with 24 planted bugs shows the effect. Ten of them failed a test of `smoke`, with 52 failures:

| Groups made from | Groups, added up over the ten regressions | Different signatures of the ten bugs |
| --- | ---: | ---: |
| The text of the runner alone, before step T2 | 33 | 15 |
| The sources above | 10 | 9 |

The plan needs no `signature_rules` for this. Two of the ten bugs have the same signature: they break two assertions of one module, and kirimasim does not name the assertion. The line `At` of the group then shows more than one position, as in this group of a regression with both bugs:

```text
- d4bd77810f96 fail, 6 — tb_top.u_dut.u_cq: Assertion failed
  Simulator: tb_top.u_dut.u_cq: Assertion failed (rtl/cmd_dma_cq.sv:151, 20305 ns)
  At rtl/cmd_dma_cq.sv:150 (5), rtl/cmd_dma_cq.sv:151 (1)
```

One group means one symptom, and not one cause: read the representative run before you decide.

## Look at the results in VS Code

Open one part, such as `work/regress/first/sim`, with `Open Results…` of kirimasim-vscode. The table comes from its reader at `cbd4c20`. VS Code itself was not started.

| What you want | Today | Requested |
| --- | --- | --- |
| Open the directory of `dv.py regress` | Refused: `manifest.json does not exist`. Open one part | [vscode #3](https://github.com/kurochan001/kirimasim-vscode/issues/3) |
| The messages of UVM | The preview shows `output.log`, four lines of the runner. Open `out/run.log` in the editor | [vscode #4](https://github.com/kurochan001/kirimasim-vscode/issues/4) |
| The source line and the waveform of the first error | By hand | [vscode #4](https://github.com/kurochan001/kirimasim-vscode/issues/4) |
| Failures by symptom, and what is new | In the terminal: `triage`, `diff` | [vscode #5](https://github.com/kurochan001/kirimasim-vscode/issues/5) |
| Run a failure again | In the terminal: `run --rerun` | [vscode #6](https://github.com/kurochan001/kirimasim-vscode/issues/6) |
| Measured values and formal checks | In `results.jsonl` and `report.xlsx` | [vscode #7](https://github.com/kurochan001/kirimasim-vscode/issues/7) |

Do not judge a UVM test by its `result.json` alone. kirimasim does not count a `UVM_ERROR` as an error, so the file of a failed test shows exit code 0 and no error.

## What is missing

The [review of 2026-12-24](notes/review-2026-12-24.md) has the findings on this repository, F1 to F14. The other repositories have issues:

| Gap | Where | Reference |
| --- | --- | --- |
| Waveforms in a diagnostic rerun | Template | [#1](https://github.com/kurochan001/kirimasim-uvm-template/issues/1) |
| The groups in the summary of `dv.py regress` | Template | [#2](https://github.com/kurochan001/kirimasim-uvm-template/issues/2) |
| Evidence that two runs are the same experiment | Template | [#3](https://github.com/kurochan001/kirimasim-uvm-template/issues/3) |
| A run that could not start looks like a failed test. The fields `error_exit_codes` and `build_exit_codes` are here since step T1 of the [proposal](notes/uvm-triage-proposal.md) | Template | [#4](https://github.com/kurochan001/kirimasim-uvm-template/issues/4) |
| Paths from the summary to the evidence | Template | [#5](https://github.com/kurochan001/kirimasim-uvm-template/issues/5) |
| The steps of this page in the template's manual | Template | [#6](https://github.com/kurochan001/kirimasim-uvm-template/issues/6) |
| The runner now writes the manifest. [Functional regression with the native files](notes/kirimasim-coverage-proposal.md#the-templates-own-case-files-on-macos) | Template | [#9](https://github.com/kurochan001/kirimasim-uvm-template/issues/9) |
| Check the [current rule](https://github.com/kurochan001/kirimasim-uvm-template/blob/e7a39e116419bd72f56842a022d79b0103d083a4/docs/manual/REFERENCE.md#L451) for a `default` bin when reading an older report | Template | [#8](https://github.com/kurochan001/kirimasim-uvm-template/issues/8) |

The [functional regression and evidence jobs](notes/kirimasim-coverage-proposal.md#the-templates-own-case-files-on-macos) ran on macOS with UVM 2020.3.2. Still to check on that machine are formal jobs, the workflow of this guide on a failing template case, and the positions in a pair of viewer windows.
