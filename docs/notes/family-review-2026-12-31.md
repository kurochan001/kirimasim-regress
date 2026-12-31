# Review of the development plan against the kirimasim family

[日本語](family-review-2026-12-31.ja.md) · [Proposed order](family-integration-proposal.md) · [Development plan](../PLAN.md) · [Previous review](review-2026-12-24.md)

2026-12-31 · kirimasim-regress [`3216adb35`](https://github.com/kurochan001/kirimasim-regress/commit/3216adb35a86ec4815ed2ba16ab73e823eaf45ae), development version `0.1.1.dev0`. The first release is [v0.1.0](release-0.1.0-proposal.md). This review compares the inputs and outputs in use today with the checks in the plan. The recommendations await approval.

[Priorities](#direction) · [Changes in consumers](#contracts) · [Checks A to F](#probes) · [20 repositories](#inventory) · [Not confirmed](#limits)

<a id="direction"></a>

## What to change first

A launch failure ends the run before other tools see the next test. Fix [issue 6](https://github.com/kurochan001/kirimasim-regress/issues/6) first. Then compare the coverage denominator on the template and the DDR project. Use each saved part of a UVM regression while its parent reader is under discussion.

| Priority | Evidence | Consequence for the plan |
| --- | --- | --- |
| First | [#6](https://github.com/kurochan001/kirimasim-regress/issues/6) reproduced on both revisions below. [#3](https://github.com/kurochan001/kirimasim-regress/issues/3) concerns cleanup of a child on macOS. | Reopen the M1b exit checks for these two cases. Prevent a launch failure from losing other jobs and their reports. Treat cleanup as a separate check. |
| Next | The same pair of readers gives two percentages for the same bins. The template can rerun with waves now. | Test the M3 denominator and the M6 rerun on both consumers' pins. The previous wave request has changed. |
| Next | VS Code accepts the parent directory. The CLI reads a saved plan and regression for each part. | Take F7 in two steps. Start with read-only triage by part. Keep the distinction between one part and one slice of a parallel run. |
| Separate decision | UNR exports a bounded observation. Its proof and the review of a point have a different lifetime. | Keep M8's evidence path and decide the G2 check before changing M3 exclusions. |
| Wait for an interface | The plans for P9 and P11 still say proposed. | Keep whole-test reruns and file comparisons as the M6 baseline. Revisit checkpoint restore after a documented save and restore work on the same build. |

## Working with today's commands

First identify the directory. For the template, check the schema and parts in `summary.json`. Find a child that has `regression.json`, `plan.json` and `results.jsonl`. The example assumes two complete simulation parts called `before/sim` and `after/sim`. Use an earlier directory whose run started first.

```sh
kirimasim-regress triage after/sim --earlier before/sim --json
kirimasim-regress diff before/sim after/sim --json
kirimasim-regress seeds after/sim --json
```

I ran those three commands on two separate copies of the six-seed README example. The readers found one failure group, zero verdict changes and three failed seeds. The input files kept the same contents. This checked the commands on ordinary regressions. The three-part sample is covered by check D.

Keep the original selection, first verdict, seed and attempt number beside the analysis. A replay with only the failures can make a passing seed look missing. Compare like selections to assess a fix. A difference with unverified inputs calls for checking the build and the tool pins. The [FAQ](../FAQ.md#compare-selections) illustrates this with six seeds. For the template's other stages, substitute the appropriate part on both sides.

<a id="contracts"></a>

## Changes since the UVM review

### Producer and version pins

The [template lock](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/tools.lock.json) pins the simulator at `0.7.4` and regress at `ee3f6afd4`. The [DDR lock](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/89c5353630f78b05e8fed2dd3b9474faa325397b/tools.lock.json) pins the simulator at `0.7.5` and regress at `ee3f6afd4`. The two pins of regress precede the first release. Test an unchanged checkout first, then change just one pin in a disposable copy. A passing run at a pin says little about a different combination.

- The template's [item defaults](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/items.py), [simulation runner](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/regress/runners/sim.py) and [driver](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/dv.py) connect `--wave-rerun` to `wave_arg` and `--waves`. The first attempt still decides the verdict. [Template #1](https://github.com/kurochan001/kirimasim-uvm-template/issues/1) was open at review time. The three pieces are present in the inspected tree. Check the workbook used by a copied project separately.
- The [DDR runner](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/89c5353630f78b05e8fed2dd3b9474faa325397b/regress/runners/sim.py) has its own arguments. The [D5 record](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/89c5353630f78b05e8fed2dd3b9474faa325397b/docs/notes/d5-bench.md) reports 105 passing simulations for 46 tests covering 37 of 112 items. Use it as a second consumer. Count uncovered items separately from failed simulations.
- The template [collects the parts](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/regression.py) in `summary.json` (`kirimasim-uvm-template.regression/1`). Its [review on a second design](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/docs/notes/m9-second-design.md) records a collision between the two uses of the name `summary.json`. Dispatch by schema. A coverage summary and a regression summary can live in the same tree.

### Coverage and verdicts

[kirimasim at `bea1b2a81`](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/README.md) names `0.7.5` as the latest release. Its [CLI](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/docs/spec/CLI.md) describes `kirimasim.result/1`. [The coverage specification](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/docs/spec/ASSERTION_COVERAGE_SPEC.md) adds bin names to `kirimasim.coverage/1`. The field is optional for older saved designs. [Issue 205](https://github.com/kurochan001/kirimasim/issues/205) has closed since the [coverage proposal](kirimasim-coverage-proposal.md). The local [reader](../../src/kirimasim_regress/run/kirimasim_coverage.py) still identifies a bin by its ordinal. A bin name would identify a miss in the report. Keep the earlier identifiers stable for saved reports and comparisons.

The template's [judgment](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/sim.py) uses the log and the simulation result. A zero exit from the simulator can accompany a UVM failure. [The runner](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/regress/runners/sim.py) can run several tests in a single job. [Its report](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/cov_report.py) reads `run.json`. The runner still lacks the case manifest requested in [template #9](https://github.com/kurochan001/kirimasim-uvm-template/issues/9). It connects the existing `kirimasim-regress.kirimasim-cases/1` reader to a full K1–K3 trial. Validate one case per simulation, including a failing test whose simulator exited successfully. Only a passing functional case in a passing primary attempt counts.

[Template #8](https://github.com/kurochan001/kirimasim-uvm-template/issues/8) concerns the denominator. The specification retains counts on a default bin and leaves it out of the percentage. The two readers below differ on this rule. First compare ordinary bins of weight one at threshold one. Record thresholds, weights and scope before comparing more general goals.

Use the existing [case manifest](kirimasim-coverage-proposal.md) with schema `kirimasim-regress.kirimasim-cases/1`. Its fields are `configuration, case, kind, result, run`. The path in `run` names the result file relative to the attempt's output directory. In a multi-test job the files can be one level deeper. Check each path and use the UVM verdict together with the outer job's verdict. A successful simulator exit by itself misses some testbench failures.

### Readers and formal checks

The [VS Code guide](https://github.com/kurochan001/kirimasim-vscode/blob/f7f0e2f6974b804d8a077cc5a90b7245d48c4152/README.md) now describes opening a template root, both logs, measurements and formal results, a rerun and saved comparisons. Its issues [3](https://github.com/kurochan001/kirimasim-vscode/issues/3), [4](https://github.com/kurochan001/kirimasim-vscode/issues/4), [5](https://github.com/kurochan001/kirimasim-vscode/issues/5), [6](https://github.com/kurochan001/kirimasim-vscode/issues/6) and [7](https://github.com/kurochan001/kirimasim-vscode/issues/7) are closed. [Issue 8](https://github.com/kurochan001/kirimasim-vscode/issues/8) asks for more error locations. The [December guide](../UVM_TEMPLATE.md) records what was visible on the older revision. Retain the first error for grouping and use the attempt log to look for later messages. When opening a saved comparison, check the digest of the plan and the hash of `results.jsonl` for each side.

[kirima-db](https://github.com/kurochan001/kirima-db/blob/1f43c3a68731e0fb8f6dc807dd38942d31e030c6/docs/USER_MANUAL.md) now reads a regression directly. Its CLI can keep a summary of a passing attempt and the waveform of a failing diagnostic attempt. [Database issue 1](https://github.com/kurochan001/kirima-db/issues/1) concerns resolving evidence later. It is a different check from making a database. Keep the test, seed and attempt directory together. A runner with several simulations also needs the subdirectory of each case.

[UNR](https://github.com/kurochan001/kirimasim-unr/blob/8c8b3824141ae08a6872e928c204e53fd5b22c81/kirimasim_unr/regress.py) already writes `kirimasim-regress.formal/1` through `analyze --regress-out`. [G1 and G2](https://github.com/kurochan001/kirimasim-unr/blob/8c8b3824141ae08a6872e928c204e53fd5b22c81/docs/development-priorities.ja.md) still ask how to describe a proof and how to name its point and evidence. Keep the depth of a search in M8. The [UNR proposal](unr-review-proposal.md) leaves an exclusion to a person. A trace can guide a new test. Count its hits after that test passes in a primary simulation.

### Two dependencies that affect the order

- [The template M9 trial](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/docs/notes/m9-second-design.md) and the DDR work now give two ways to check reuse. A launch failure at the script boundary comes before the template can distinguish a test failure (1) from a job that could not run (3). Record a start error in regress and keep the runner's declared rules for codes it actually returns.
- The [P9](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/docs/notes/p9-simulation-control-plan.md) and [P11](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/docs/notes/p11-checkpoint-triage-plan.md) documents still say proposed. The name of a bin already has a specification. A display change can therefore be tested separately from interactive control.

<a id="probes"></a>

## Checks on these revisions

Python 3.14.7 on macOS. The probes used new temporary directories. They read the pinned files below and wrote no data to the other repositories.

| Check | Observed | How to repeat it |
| --- | --- | --- |
| A. Local launch | With one worker, validation returned 0 and `run` returned 1 on both [`3216adb35`](https://github.com/kurochan001/kirimasim-regress/commit/3216adb35a86ec4815ed2ba16ab73e823eaf45ae) and `v0.1.0`. The first job raised `PermissionError`. The second never started. `regression.json` said `finished=false`. There was no `results.jsonl`, `summary.md` or `junit.xml`. | Use the two-test plan below. Check for each file separately. The shell code alone hides the lost verdict. With both files executable, both versions returned 0, completed the run and wrote all three files. |
| B. Wave request, F8 | The first failure and its diagnostic attempt both failed. The second had `wave=true` in both trials. Only the trial with `wave_arg` passed `--waves` and created the marker under attempt 2. | Use a failing Python runner with `out_arg = "--out"`. Create the directory it names. Write a marker there only on `--waves`. Run with `--wave-rerun` twice in new directories, with and without `wave_arg = "--waves"`. This checks arguments only. The flag records a request. Check the artifact before offering to open a waveform. |
| C. Same bins, different totals | Our reader counted 1/2 for each of 0, 1 and 41 default hits. The template summary gave 1/3, 2/3 and 2/3. Changing just a regular bin's name left our points and counts identical. | Use [the reader fixture](../../tests/test_kirimasim_coverage.py) with one instance, hits `[1, 0]` and one default. Feed the same data to the local group evaluator and the template's `summarize` with its `_bins` and `_code` functions in isolation. Leave the code coverage section empty. The inputs were synthetic. |
| D. Three parts, F7 | On the [editor fixture](https://github.com/kurochan001/kirimasim-vscode/tree/f7f0e2f6974b804d8a077cc5a90b7245d48c4152/docs/example/uvm-regression), `triage` at the root returned 1 for missing `regression.json`. Each child returned 2 for missing `plan.json`. | Copy the summary, metadata and result rows of the three parts. Run `triage <directory> --json` on each directory. A trial on real output also needs the plans. |
| E. Database | On the [database fixture](https://github.com/kurochan001/kirima-db/tree/1f43c3a68731e0fb8f6dc807dd38942d31e030c6/samples/material/regression), `kirima-db regress` produced four databases, one with a waveform. Seed 2 kept distinct attempts 1 and 2. `triage` found one group. A self-comparison found zero verdict changes and two diagnostic rows. | Copy the example to a temporary directory. Run the three commands below. Compare the attempt keys against the four lines of `results.jsonl`. |
| F. Formal evidence | The UNR writer and the [M8 reader](../../src/kirimasim_regress/run/formal.py) agreed on `unreached`. With `min_depth = 16`, depth 8 failed and depth 16 passed. | Use the synthetic observation below with the two depths. This checks a rule on a saved search answer. Neither checker nor a solver ran. |

### A. A job that cannot start

Use a fresh directory on a file system that honours the executable bit. Save the plan as `plan.toml`. Give `a.sh` and `b.sh` each a `#!/bin/sh` line followed by `exit 0`. Set modes 0644 and 0755 respectively. Run `kirimasim-regress plan validate plan.toml` and `kirimasim-regress run plan.toml -j 1 --out results` separately.

```toml
[plan]
name = "launch"
[defaults]
timeout = "1m"
[[item]]
id = "RUN-1"
title = "Launch one"
[[item.test]]
name = "launch"
script = "a.sh"
[[item.test]]
name = "later"
script = "b.sh"
```

### C.1. Bin names in old and new inputs

At `794a6c686` I used the [coverage specification at ae8da52db](https://github.com/kurochan001/kirimasim/blob/ae8da52db880ebe3291d71e5735296683cb8374c/docs/spec/ASSERTION_COVERAGE_SPEC.md#L249) and the [local fixture](../../tests/test_kirimasim_coverage.py). I named two instances `read` and `write`. Each had two regular bins and a default. The regular hits per instance were 1 and 0 for seed 1, then 0 and 0 for seed 2. The goal stayed at 2/4. With 41 default hits per instance, the first saved case began with the counts `[1, 0, 41, 1, 0, 41]`.

I tried six inputs. I left names out, added `empty` and `full`, reversed the names, reused `empty` twice and changed just the default counts from 0 to 1 and 41. I removed the raw result copies from each temporary run before regenerating the report. The point sets, goal verdicts and Functional coverage cells agreed. Each comparison to the older input said `same`. Seed advice agreed after removing its regression location. The observations still contained the distinct file hashes and counts.

The misses were `top.watch::seen#read.value[1]` and `top.watch::seen#write.value[1]` in every workbook. That distinguishes instances and preserves identity. It also explains why [issue 9](https://github.com/kurochan001/kirimasim-regress/issues/9) is open. Not confirmed: displaying the source names, carrying an exclusion forward or judging data from a new simulator build. Repeat the six checks on that build and check the same point ID before reusing any exclusion.

### C.2. One real simulation result and a pair

I used regress `b3d46b11c` with the [template runner at a7fa60452](https://github.com/kurochan001/kirimasim-uvm-template/blob/a7fa6045258e94b196212ff7196c9342c1a094e7/regress/runners/sim.py) and Accellera UVM `2020.3.2` on macOS arm64. I verified the [template's simulator archive and library tree](https://github.com/kurochan001/kirimasim-uvm-template/blob/a7fa6045258e94b196212ff7196c9342c1a094e7/tools.lock.json). I repeated the trial using the installed simulator identified by the [DDR tool lock at 8e4f3f11d](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/8e4f3f11db22d4e67bdd0e28b7679819205ed4eb/tools.lock.json). For this second executable I checked the version and commit it printed. The original release archive was unavailable. The [coverage specification at ba3ac92a1](https://github.com/kurochan001/kirimasim/blob/ba3ac92a1bf53382cd2ba72ad0336c95d40e13d1/docs/spec/ASSERTION_COVERAGE_SPEC.md#L249) includes zero-hit regular bins and separates the default count.

In a temporary checkout of the template, run the script with the plan's `--seed` and `--out` arguments. Use the following values with seed 1 and two job slots. Both jobs passed. The two entries in the second row belong to one job.

| Arguments | Result paths relative to the attempt output | Native case manifest |
| --- | --- | --- |
| `--test t_smoke` | `result.json` | absent |
| `--test t_smoke t_commands` | `t_smoke/result.json` and `t_commands/result.json` | absent |

I copied each output to a fresh directory. I wrote the [existing case manifest](kirimasim-coverage-proposal.md) there by hand. Its rows used configuration `cmd_dma`, each test name, kind `functional`, verdict `pass` and the paths above. I checked the result file and coverage SHA-256 for each row. I set a 1% item goal on `tb_top.u_dut.u_state_checker.cg_arbiter` and ran `run --coverage` on the copies.

| Case evidence | Points reached | Verdict on the goal |
| --- | ---: | --- |
| Smoke alone | 0/19 | not reached |
| Both cases | 4/19 | reached |
| Change only t_commands to a failure or a diagnostic | 0/19 | not reached |
| Mark every case failed or every case diagnostic | no eligible case | not measured |
| Remove the manifest, point outside the output or append a space to the coverage file | no valid measurement | not measured |

The two builds gave the same table. Both yielded 952 points per result, with 720 bins eligible across the groups. Each had one default record with zero hits. The saved count stayed out of the goal. The [nonzero example above](#c1-bin-names-in-old-and-new-inputs) checks the other case. The coverage input for version `0.7.4` had no bin names. At `0.7.5` the input had 721 nonempty names, including 300 regular coverpoint bins. No name appeared in the saved point set. [Issue 9](https://github.com/kurochan001/kirimasim-regress/issues/9) remains open. All original result files and coverage files retained their SHA-256 digests.

The manifest in this trial came from the fixture. [Template issue 9](https://github.com/kurochan001/kirimasim-uvm-template/issues/9) tracks the writer. Repeat with its own file and its own verdicts when it lands. Until then a clean simulation proves only the runner's pass. The goal still needs the manifest.

### D. What the three directories mean

The [writer](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/regression.py) names the parts `sim`, `evidence` and `formal`. The sample in the editor contains 4, 1 and 1 attempt rows respectively. It omits the plan snapshots. Preserve the item, job and simulation counts independently. A template job can run two tests with their own seed, log and result, while contributing a single primary verdict. Each reader must retain the part as well as the attempt key.

### D.1. Two summaries with complete plan snapshots

At `445270bd3` I used the [template writer](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/scripts/regression.py) and the [editor reader](https://github.com/kurochan001/kirimasim-vscode/blob/f7f0e2f6974b804d8a077cc5a90b7245d48c4152/service/kirimasim_reader/uvm_regression.py) on copies of independent script results. Each part had its own `plan.json`, `regression.json` and `results.jsonl`. The parts reused the same test name and seeds. I used the template's `gather` and `write` with a small item verdict supplied by the fixture. The editor service read six attempts from the earlier parent and ten from the later one.

| Part | Earlier jobs | Later jobs | Later attempts | Groups | Failed seeds |
| --- | --- | --- | ---: | ---: | ---: |
| sim | 2 passes | 1 failure, 1 pass | 3 | 1 | 1 |
| evidence | 1 failure, 1 pass | 1 failure, 1 pass | 3 | 1 | 1 |
| formal | 2 passes | 2 launch errors | 4 | 1 | 2 |

For each part I ran the three [commands above](#working-with-todays-commands). For `diff` I compared each part with its counterpart. The later simulation of seed 7 failed first and passed on the diagnostic attempt. Its original failure stayed in the group. The two failures to launch in the formal directory produced four errors with diagnostics. Only the first two counted toward the verdict. I hashed every original file before and after reading. All hashes matched.

I changed one thing at a time in fresh copies. The editor service reported `PART_UNREADABLE` for a missing results file, `SUMMARY_MISMATCH` for a changed job count and `PART_NOT_LISTED` for an existing part omitted from the summary. It rejected an unknown schema. With `finished=false` it kept the part and showed that flag. A missing plan and a swapped plan each gave exit 2 from `triage` on that part. A later reference run also gave exit 2. Keep the earlier run's actual time.

The template uses fixed names. Extra `directory` fields pointing to a sibling part or outside the root had no effect on the reader. A repeated test name alone cannot identify the job. Retain the part, test, seed and attempt together. The [trial with the workbook](wave-rerun-proposal.md#counting-attempts-in-a-template-report) checks item counts separately. Not confirmed: UVM execution or formal verification in this probe. Repeat it with real per-case records and the pinned template's small plan.

### D.2. Opening a fresh simulation part

At `b3d46b11c` I used the [template driver](https://github.com/kurochan001/kirimasim-uvm-template/blob/a7fa6045258e94b196212ff7196c9342c1a094e7/scripts/dv.py) at `a7fa60452` in a temporary tree. I ran `python scripts/dv.py regress --tag smoke --jobs 2 --out work/trial --wave-rerun`. On the first run all 11 jobs passed. The summary step refused a source checkout that differed from the simulator lock and returned 3. I set up a fresh directory with the [locked merge tool](https://github.com/kurochan001/kirimasim/blob/52b90da9e71db162c4394e8cb304a5aff1f72f81/tools/merge_coverage.py) and repeated the command. The second driver run returned 0 and produced a summary and a workbook. There were zero warnings about wave arguments.

The writer marked the selection partial. It listed just `sim`, with 11 jobs, 11 passes and no failure or diagnostic. I ran `triage`, a self-comparison with `diff` and `seeds` on `work/trial/sim` with `--json`. All returned 0. There were zero groups, zero verdict changes and 11 ranked seeds. The SHA-256 of `results.jsonl` matched before and after each read. Evidence and formal checks were outside the selection. This checks a real part. Use D.1 to test a three-part folder before attempting to combine results.

### D.3. Where the first failure occurs

I repeated D.2 in a fresh directory with `--evidence`. I used the template's own summary and the [editor service at 3702485c3](https://github.com/kurochan001/kirimasim-vscode/blob/3702485c3667a5ddff7551bec6cba7c36c3f84fa/service/kirimasim_reader/uvm_regression.py). The driver returned 1. The only change to the request was asking for dependent evidence on the smoke selection.

| Directory | Jobs | Pass | Fail | Groups | Failed seeds |
| --- | ---: | ---: | ---: | ---: | ---: |
| `sim` | 11 | 11 | 0 | 0 | 0 |
| `evidence` | 27 | 5 | 22 | 21 | 22 |

The reader opened both parts, found both finished and returned no warning. The summary kept `partial=true`. The 22 failures were evidence jobs on a limited selection. Calling them simulation failures would misdirect the investigation. The driver requested waveform reruns only for simulation. I found 38 logs and zero diagnostic rows.

The same three commands as in D.2 returned 0 on each part. A self-comparison found zero changes on each side. I checked every input under the parent after each command. The hashes stayed the same. `triage work/trial --json` at the parent returned 1 for missing `regression.json`. To repeat the investigation today, run `kirimasim-regress triage work/trial/evidence --json` and compare the failed goals with the selection in `work/trial/sim/regression.json`. Keep the original summary with both parts.

### E. One database per attempt

Use the directory containing the example copy named `regression`. Start with a fresh destination for `databases`.

```sh
kirima-db regress regression --out databases
kirimasim-regress triage regression --json
kirimasim-regress diff regression regression --json
```

### F. A search with a depth limit

Pass the following synthetic outcome for check `p` to `manifest` with one tool named `fixture` at version `1`. Use an empty timings table. Write the returned JSON to `out/formal.json` of an attempt. Call `formal.collect` with that file and the rule `check = "p"`, `expect = ["unreached"]`, `min_depth = 16`. The depth belongs to the search. A passing rule for a bounded result confers no exclusion.

```json
{"verdict":"UNREACHABLE","reason":"EXAMPLE","search":{"verdict":"INCONCLUSIVE","reason":"NOT_REACHED_WITHIN_DEPTH"},"backends":{"native":{"status":"NOT_REACHED"}}}
```

<a id="inventory"></a>

### G. Sharing a test and dividing a run

For [issue 4](https://github.com/kurochan001/kirimasim-regress/issues/4) and [issue 5](https://github.com/kurochan001/kirimasim-regress/issues/5) I used two items and the runner of the [diagnostic trial](wave-rerun-proposal.md#what-the-trial-showed) at `794a6c686`. Both items used seeds 7 and 8. Reusing the test name gave exit 2. Giving the second test another name ran the same workload twice. The two original failures kept their verdicts after two passing diagnostic attempts.

With two places and `--wave-rerun`, a full run saved four primary rows and two diagnostics. Each `--item` selection had two primary rows, one diagnostic and one unselected item. All three runs had the same plan digest. I compared the multisets of test, seed, attempt and class. The two complementary selections together matched the full run. Repeating the first selection would duplicate two primary jobs and leave two others out. The digest alone cannot establish completeness.

The check used separate local directories. Not confirmed: a shared-test verdict, a combined report or independent machines. Check the full set of selected jobs before trying to combine results. Keep the first attempt and its diagnostic together.

## Roles of the 20 repositories

The table gives one use of each project. A row is an idea for a check unless the evidence above says it ran. Keep each tool's own judgment with its inputs.

On 2026-12-31 we fetched `main` of each project and read the README at the revision linked below. Issue states are from GitHub on that date.

| Role | Revision read | What the pinned revision supplies | Next check |
| --- | --- | --- | --- |
| Simulator | [kirimasim `bea1b2a81`](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/README.md) | 0.7.5 specifies the name of a bin. | Pair the [result file](https://github.com/kurochan001/kirimasim/blob/bea1b2a813c31581822bb3e5feb744c9fef34df5/docs/spec/CLI.md) with coverage from the same run. Try bin names on the pinned version and the release. Keep the two files for a failed run. |
| Language tests | [kirimasim-tests `1d0b6db03`](https://github.com/kurochan001/kirimasim-tests/blob/1d0b6db0367e8bebaeac642648a938e52f56af17/README.md) | The inventory separates simulations from formal cases. | Select one repeatable simulation and one expected rejection by stable test ID. Check the stage and reason of the rejection. |
| UVM tests | [kirimasim-uvm-tests `13817ca9c`](https://github.com/kurochan001/kirimasim-uvm-tests/blob/13817ca9c9abfeb67f3e2293bf797a4fa0d18e94/README.md) | The suite separates runs from designs that must be rejected. | Compare the same pinned subset before increasing its size. Record unsupported and timed-out cases with their seeds. |
| UVM template | [kirimasim-uvm-template `55ec4bfe2`](https://github.com/kurochan001/kirimasim-uvm-template/blob/55ec4bfe2ed9bcbec9ee26702ca7c55c459ee820/README.md) | Waveform reruns and reproducible randomization now reach the script. | Use one single-case job and one job with several cases. Track the build, test and actual seed from each run. |
| Editor | [kirimasim-vscode `f7f0e2f69`](https://github.com/kurochan001/kirimasim-vscode/blob/f7f0e2f6974b804d8a077cc5a90b7245d48c4152/README.md) | The editor opens the template summary and checks the hash of saved results. | Open the three parts and follow a failure to the source, log and waveform. Change one result row in a copy and check that the old comparison is refused. |
| UNR | [kirimasim-unr `8c8b38241`](https://github.com/kurochan001/kirimasim-unr/blob/8c8b3824141ae08a6872e928c204e53fd5b22c81/README.md) | The formal writer is available. Exclusion handoff is in U5. | Check a bounded result and an expired approval separately. Keep the original hit count available for both. |
| Formal checker | [kirimasim-formal `5869a35d3`](https://github.com/kurochan001/kirimasim-formal/blob/5869a35d344e6f073806e178faa0c42323472db1/README.md) | The checker writes a verdict per property in `report.json`. | Read the checker’s own verdict and trace through a runner. Preserve the engine, version and depth for M8. |
| Second checker | [kirimasim-formal-native `179ed5d0b`](https://github.com/kurochan001/kirimasim-formal-native/blob/179ed5d0b443d22682fdeb1bf351408bf21f216a/README.md) | A second checker can examine synchronous designs independently. | Compare the same property, assumptions and depth. Record backend disagreement explicitly. |
| Formal corpus | [kirimasim-formal-tests `5d70122c9`](https://github.com/kurochan001/kirimasim-formal-tests/blob/5d70122c9d6ea34392c8ad28f2825f62fa137cb5/README.md) | The shared suite records bounded checks, witnesses and replays. | Select one witness and one bounded miss from the shared cases. Track the replay separately. |
| Mixed signal | [kirimasim-ams `21c351a15`](https://github.com/kurochan001/kirimasim-ams/blob/21c351a15f5821734bab2e35362e0c6b9c181777/README.md) | The bridge couples digital signals to a transient simulation through VPI. | Let a runner capture one sampled value with its unit and sampling time. M7 checks a declared limit. |
| Co-simulation | [kirimasim-fmi `3b7c22a5f`](https://github.com/kurochan001/kirimasim-fmi/blob/3b7c22a5ff609fdacad8dda705753950dd321ad3/README.md) | The Python master coordinates FMI 3 co-simulation units. | Record the communication step next to the value and unit. Compare two step sizes before setting a tolerance. |
| Circuit simulation | [kirimaspice `9228bdf65`](https://github.com/kurochan001/kirimaspice/blob/9228bdf65e300d76a12ef0b58ffaf91ca4285536/README.md) | The project records a tested build and the result of its own suite. | Choose a small circuit with an analytic answer and check the units of its measurement through M7. |
| Performance | [kirimasim-bench `5f289163a`](https://github.com/kurochan001/kirimasim-bench/blob/5f289163a4140beb12f3c6d1f2d9530581017456/README.md) | Benchmarks include UVM cases with pinned inputs. | Keep a case ID, configuration and elapsed time together. Apply an M7 limit only under a repeatable measurement procedure. |
| Handbook | [lsi-verification-handbook `48f8f32cd`](https://github.com/kurochan001/lsi-verification-handbook/blob/48f8f32cd9064c42273941537047b823cafa6f2b/README.md) | The handbook has a nightly run and a corpus for acceptance. | Retain the pinned acceptance set as a reference. Record added and missing case IDs separately on a trial of a newer revision. |
| Coordination | [kirima-meta `5ec859462`](https://github.com/kurochan001/kirima-meta/blob/5ec8594628741fb5c9db0ab0d8a2f6cb452d67be/README.md) | The pin check and the minimal regression already exist. | Keep the [minimal regression](https://github.com/kurochan001/kirima-meta/blob/5ec8594628741fb5c9db0ab0d8a2f6cb452d67be/tests/smoke/regress_min/run.py) small. Include the writer and reader commits when comparing its rows. |
| Project generator | [kirimasim-uvm-builder `8ba36c23b`](https://github.com/kurochan001/kirimasim-uvm-builder/blob/8ba36c23b0be555961ab9ba8241a76b6499dca56/README.md) | A generated ZIP includes a test and editor tasks. | Generate a fresh table and compare the defaults with an existing workbook. Record the template revision behind the generated project. |
| DDR design | [kirimasim-uvm-ddr `89c535363`](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/89c5353630f78b05e8fed2dd3b9474faa325397b/README.md) | D5 has a regression record. D6 and the remaining goals are still ahead. | Use D5 to test a second runner and a partially filled verification plan with a different simulator pin. |
| UVM library | [kirima-uvm `9c4ed797e`](https://github.com/kurochan001/kirima-uvm/blob/9c4ed797e6c548fa7c8fb445095e44477062c0c8/README.md) | The template selects this library at a fixed revision. | Record the selected library and commit per build. A changed library requires a fresh comparison of the inputs. |
| Run database | [kirima-db `1f43c3a68`](https://github.com/kurochan001/kirima-db/blob/1f43c3a68731e0fb8f6dc807dd38942d31e030c6/README.md) | The regression reader writes a database per attempt. | Keep both attempts of the same seed, then locate the original data from the diagnostic record. Check the nested and flat layouts. |
| Lint | [kirima-lint `311664d5c`](https://github.com/kurochan001/kirima-lint/blob/311664d5c7bab270b93756996c5854c45d525a8d/README.md) | The reporter can write SARIF 2.1.0. | Try a separate script job with a clean example and one intentional finding. Keep its rule ID and source location apart from simulation errors. |

<a id="limits"></a>

## Not confirmed

Repeat the full plan with the template’s approved tools and include its other parts. Check the same plans with one pin changed at a time. Exercise a new copy and an existing workbook on macOS and Linux. Compare the three cursor locations in [the UVM record](uvm-triage-proposal.md) with Surfer. See [the macOS job checks](m1b-proposal.md#leftover-children-on-macos) for issues 3 and 10. A real Slurm submission, distributed CI, live VS Code, a full database evidence lookup, proof checking and the remaining projects’ examples were not run here. The [proposal](family-integration-proposal.md) gives the next checks.
