# Using it with kirimasim-uvm-template

[日本語](UVM_TEMPLATE.ja.md) · [Project README](../README.md) · [FAQ](FAQ.md) · [Design plan](PLAN.md)

[kirimasim-uvm-template](https://github.com/kurochan001/kirimasim-uvm-template) is a UVM verification environment to copy. It holds the item table, the testbench and the runners. kirimasim-regress runs and judges its regressions. [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) shows the saved results. This page says who does what, and how to go from a failure to its fix.

Everything here was tried on 2026-12-24, unless a line says otherwise: template `1c39c8a`, kirimasim-regress `ee3f6af`, kirimasim 0.7.1 (`e7a1e0c8`), Python 3.13 and Ubuntu 24.04 with two CPUs. UVM was 2020.3.1 (`78c0654` of accellera-official/uvm-core), as the pinned 2020.3.2 was not reachable from that workspace. Repeat the steps with it.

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
| Coverage | `dv.py cov-report` adds it up. `evidence.py` judges it | Reads none of kirimasim yet | Opens the file of one simulation |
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
| `first/summary.md`, `summary.json` | The verdicts of all parts, the failures, the coverage and the versions | A person, `dv.py signoff` |
| `first/sim/` | The regression of the simulations | Every command of this page |
| `first/evidence/` | The items that rest on assertions, covers and covergroups | `triage`, `report` |
| `first/formal/` | The items that rest on a formal target | `triage`, `report` |
| `first/coverage/` | The merged coverage of the passing runs | A person, `dv.py unr` |

The commands of this tool take one part, such as `work/regress/first/sim`, and not the directory above it.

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
| `triage` | One group for the 9 failures of `smoke`, with the two rules of the next section | Without the rules, 9 groups |
| `run --rerun ... --wave-rerun` | Repeats the failure with its seed | No waveform until the runner takes `--waves` ([#1](https://github.com/kurochan001/kirimasim-uvm-template/issues/1)) |
| `view` | Not tried with a window. It found the waveform of a scratch copy whose runner took `--waves` | It finds no time for a UVM error, so the cursor stays at the start |
| `bisect` | The right commit among five, with 4 trials in 29 s | The template needs an exit code of its own for a failed build ([#4](https://github.com/kurochan001/kirimasim-uvm-template/issues/4)) and `build_exit_codes` in the plan. Until then, a commit that does not build counts as failing |
| `run --rerun` after the fix | Ran the two failed jobs alone. Both passed | It uses the plan that was saved with the regression |
| `diff` | Named both verdicts that changed | The tests that did not run again show as `missing`. All changes are `unverified` until the runner writes `experiment.json` ([#3](https://github.com/kurochan001/kirimasim-uvm-template/issues/3)) |

After the fix, give the failed seed a row in the item table with the seed in brackets, such as `[2476748179]`. It then runs in every regression. A rerun that passes never replaces the failure in the first results.

## Group the failures

`triage` puts failures into one group when their first errors are the same after numbers, times and paths have been replaced. The messages of the template begin with the name of the test, and its scoreboard prints data without `0x`. Both keep each failure apart. Two rules of the plan help:

```toml
[[triage.signature_rules]]
pattern = '^\w+ seed \d+: '
replacement = ""

[[triage.signature_rules]]
pattern = '\b(?=[0-9a-f]*\d)[0-9a-f]{4}(?:[0-9a-f]{4})?\b'
replacement = "<number>"
```

| Rules | 11 failures, three planted bugs | 9 failures, one planted bug |
| --- | ---: | ---: |
| None | 11 groups | 9 groups |
| The name of the test | 11 groups | 9 groups |
| Numbers without `0x` | 6 groups | 5 groups |
| Both | 1 group | 1 group |

In both regressions every failure had the same symptom, a wrong word 0 in the completion entry. The first one was cut off after 580 s, before the tests that would show the other two bugs. One group means one symptom, and not one cause: read the representative run before you decide.

The two rules do not help when an assertion fails. The runner then reports `the exit code is 1`, and failures of quite different assertions fall into one group. In a later trial of the same day this happened to nine of ten planted bugs. For such a group, read the first error in `out/run.log` or `out/result.json` of each member. The [proposal of 2026-12-24](notes/uvm-triage-proposal.md) is about this.

In a workbook the rules stand in the sheet `about`, as a JSON array in the field `triage.signature_rules`. The template is asked to bring them along ([#2](https://github.com/kurochan001/kirimasim-uvm-template/issues/2)).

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
| Rules that group the failures | Template | [#2](https://github.com/kurochan001/kirimasim-uvm-template/issues/2) |
| Evidence that two runs are the same experiment | Template | [#3](https://github.com/kurochan001/kirimasim-uvm-template/issues/3) |
| A run that could not start looks like a failed test. The fields `error_exit_codes` and `build_exit_codes` are here since step T1 of the [proposal](notes/uvm-triage-proposal.md) | Template | [#4](https://github.com/kurochan001/kirimasim-uvm-template/issues/4) |
| Paths from the summary to the evidence | Template | [#5](https://github.com/kurochan001/kirimasim-uvm-template/issues/5) |
| The steps of this page in the template's manual | Template | [#6](https://github.com/kurochan001/kirimasim-uvm-template/issues/6) |
| The time of a UVM error for `view` | Here | F1 |
| Grouping without rules of the plan | Here | F2 |
| Coverage of kirimasim as goals of the plan | Here | F4 |

Not confirmed: the steps with UVM 2020.3.2, on macOS, and with the parts `evidence` and `formal`; `view` and `wave-diff` with a window of Surfer. Repeat the commands of this page on a machine that has them.
