# Proposal for the first error of a UVM failure

[日本語](uvm-triage-proposal.ja.md) · [Design plan](../PLAN.md) · [Review of 2026-12-24](review-2026-12-24.md) · [Guide to the UVM template](../UVM_TEMPLATE.md)

Status: approved and implemented (see "Acceptance record"). The macOS check below uses a live viewer with reconstructed examples. Written on 2026-12-24 at `d4695ea`, with kirimasim 0.7.1 (`e7a1e0c8`), kirimasim-uvm-template at `1c39c8a` and lsi-verification-handbook at `7293e38`.

On 2026-12-24 the maintainer approved this proposal at `70fe91a` with its recommended choices.

## Purpose

The review found that a UVM failure is judged rightly and then hard to follow: `view` has no time (F1), `triage` makes wrong groups (F2), and a test that could not run looks like a failed one (F3). The maintainer asked on the same day for one proposal for the three. They share one cause. The tool keeps one line of text as the first error, and that line often says little.

![The error of the simulator, the message of UVM and the output of the runner give one first error, in this order. report, triage and view use it. The exit code of the runner tells an error and a failed build from a failed test, and bisect skips both.](../images/first-error.svg)

Nothing here changes which runs pass. Two new fields turn a fail into an error, or give it the reason `build`, and only where a plan sets them.

## Evidence checked

On Ubuntu 24.04 (x86-64, two CPUs) with Python 3.13 and UVM 2020.3.1. The rules below were tried in a scratch copy, which is not in this repository. Its 167 existing tests passed without a change.

`triage`: the smoke tests of the template ran with 24 planted bugs, one at a time. Ten of them failed a test, with 52 failures.

| Signature made from | Groups, added up over the ten regressions | Different signatures of the ten bugs |
| --- | ---: | ---: |
| The recorded first error, as today | 33 | 15 |
| Without the name of the JUnit case, with hexadecimal words as numbers | 10 | 2 |
| The same, and the simulator's own first error where there is one | 10 | 9 |

- Today one bug makes several groups, and 6 of the 15 signatures are shared by several bugs.
- The second row looks good and is wrong. For nine of the ten bugs an assertion failed, and the runner's first message is `the exit code is 1`. The nine bugs become one signature. The review and the issue 2 of the template recommended these rules after a trial in which every failure was a UVM error.
- The last row has nine signatures for ten bugs. Two bugs break two assertions of the same module, and kirimasim gives both the message `Assertion failed` without the name of the assertion.
- 231 failures of nine examples of the handbook, with 29 planted bugs and three seeds each, have 71 groups today and 26 without the name of the JUnit case. Of the 26, one holds four bugs and one holds two. Their messages are the same.
- A rule for hexadecimal words can hit a name. In 61,572 lines of the handbook's logs the words of 4, 8, 16 or 32 digits were all data. In the sources, `acc0`, `acc1`, `bad0` and `bad1` of the handbook and `add4` of kirimasim-tests are names that look the same.

`view`: a waveform rerun of a failed assertion and of a UVM error, and the time that UVM prints.

| Case | Today | Tried |
| --- | --- | --- |
| Assertion, template, FST | No time, no scope | 8435 ns, `tb_top.u_dut.u_wr` |
| UVM error, template, FST | No time | 595 ns |
| UVM error, kirimasim adapter, VCD | No time | 10 ns |

- UVM prints its time with `%0t`. Without `$timeformat` this is a number of steps of the precision, which `end.time.precision` of the result file gives. With a unit in the text, such as `12.500 ns`, the unit counts. In 12 combinations of three precisions and four formats, 10 gave the right time. The other two set a unit of 1 ns, a finer precision and an empty suffix. The text `13` then means 13 ns, and nothing in it says so.

`bisect`: a history with one commit that does not compile, its correction, and later the bug.

| Plan | Named today | Tried |
| --- | --- | --- |
| A test with a build on kirimasim | The commit that does not compile | The commit with the bug |
| `t_smoke` of the template | The commit that does not compile | The commit with the bug |

The plan says that a commit that cannot be built is skipped. M6d checked this with Icarus Verilog, which has a build of its own. kirimasim compiles in each run and gives a fail with the reason `build`, which `bisect` takes for the failure that it looks for.

## Choices

1. Where the first error of a runner-script test comes from.
   - (a) From the runner's text alone, as today, with more rules. The second row of the table shows the result.
   - (b) From the result file of kirimasim too. When `out/result.json` has the schema `kirimasim.result/1` and a `first_error`, the tool saves it as data in the result row. No new field in the plan. This is the recommendation.
   - (c) As (b), only where the plan names the file in a new field, as for `measurements`. This is more explicit, and each plan has to set it.
2. The name of the JUnit case in the signature.
   - (a) Leave it out, and keep it in the row in a field of its own. This is the recommendation.
   - (b) Replace only the name of the test. In the handbook this changes nothing: 71 groups stay.
3. Hexadecimal words without `0x`.
   - (a) Built-in rules for literals such as `32'hdead_beef`, and for words of 4, 8, 16 or 32 digits with at least one letter and one decimal digit. Literals with X or Z stay as they are, since an unknown value is a symptom. This is the recommendation.
   - (b) Rules in each plan only.
4. How a runner says that a test could not run.
   - (a) Two fields, `error_exit_codes` and `build_exit_codes`. The first gives the class error. The second gives a fail with the reason `build`, as the adapters do since M1c when the sources are at fault. This is the recommendation.
   - (b) One field, and the class error for both. A syntax error would then be a fail with an adapter and an error with a runner.
   - (c) No field: a missing JUnit file is always an error. This changes verdicts of existing plans.
5. What `bisect` skips.
   - (a) Every commit whose result has the reason `build`, `unsupported` or `limit`, with an adapter or a runner. This is the recommendation.
   - (b) As today, only a failed build of its own.
6. A UVM time without a unit.
   - (a) Take it as steps of the precision, and let `view` print the time and where it came from. `--time-fs` overrides it. This is the recommendation.
   - (b) Give no time. This is safe, and nearly every testbench would have none.

## Recommended interface

### The result row

`kirimasim-regress.results/1` gains two optional fields. Older files stay valid, and `first_error` stays as it is, so that `known_error` finds what it found before.

| Field | Content |
| --- | --- |
| `simulator_error` | `message`, `scope`, `file`, `line`, `time` and `kind` of the simulator's first error |
| `first_error_case` | The name of the JUnit case that stands before the message in `first_error` |

One case of `first_error` changes. When the exit code is not accepted and the JUnit file is missing, it is the last line of the log that is not empty, and no longer `the JUnit file junit.xml was not written`. The [runner error proposal](m1e-runner-error-proposal.md) already asked for this. `first_error_pattern` still comes first.

`summary.md` and the failure list of the Excel report show the simulator's error beside `first_error`, when the row has one.

### Judging

```toml
[defaults]
error_exit_codes = [3]   # a tool is missing
build_exit_codes = [4]   # the testbench does not build
```

- Both are for runner scripts, in a test or in the defaults. In Excel and CSV the columns are `Error exit codes` and `Build exit codes`.
- A code can stand in only one of `pass.exit_codes`, `error_exit_codes` and `build_exit_codes`. Another plan is an error of `plan validate`.
- Without the fields the verdicts stay as they are.

### Grouping

- The signature is `<scope>: <message>` of the simulator's error when the row has one. Otherwise it is `first_error` without the name of the case. The rules of the plan and the built-in rules follow as before.
- Each group gets `positions`, the different `file:line` of its members with their counts, in the JSON and in the text. Two assertions of one module in one group are then visible. The line is not part of the signature, because it moves with every edit above it.
- For a row without the new fields, `triage` reads the result file and the JUnit file of the attempt, when they are still there. So `--earlier` works with older regressions.
- The IDs of the groups change. A saved `triage/1` keeps its old ones.

### Opening a waveform

- `view` takes the first of these that exists: the simulator's error with its time and scope, the time of a UVM message, and today's rules for a VCD. This is the same order as in `triage`.
- The precision comes from the result file beside the waveform, when that file names the waveform. This gives an FST its scale, so `--time-fs` works too.
- `view` prints one line with the time and its source, such as `first error at 595 ns, from the UVM message`.

## What it changes in the plan

"Judging" gets the two fields, "Tests that are runner scripts" the result file, "Outputs of a regression" the two fields of the row, and "Triage" the new signature, the order of `view` and the reasons that `bisect` skips. The text of the plan changes with the implementation.

## Steps

| Step | Content | Accepted when |
| --- | --- | --- |
| T1 | The two fields, the last line of the log, `bisect` | `bisect` names the commit with the bug in both histories above, and a unit test holds the first of them. Without the fields, the verdicts of the corpus stay the same. A plan with the fields goes through Excel and back |
| T2 | The two fields of the row, the signature, `positions` | The ten bugs give the last row of the table. The 231 failures give at most 26 groups. Two assertions of one module show two positions. An older regression groups as a new one when its files are there |
| T3 | `view` | The three cases of the table open at their time in Surfer. The 12 formats give the right time or are named here as the limit |

T1 comes first, because `bisect` can name a wrong commit today. Each step is a commit of its own with its documents in both languages.

## Requests to other repositories

None of these is filed yet.

- kirimasim-uvm-template: correct the issue 2. The rules alone hide failed assertions behind `the exit code is 1`. With T2 the template needs no rules. Set the two fields once its runner has a code for a failed build (issue 4).
- kirimasim: give the name of a failed assertion in `first_error`. In the sources of the template every assertion has one.

## Not confirmed

- A window of Surfer. The time, the scope and the scale were compared with the result files, and no window was opened. Open the three cases of the table.
- UVM 2020.3.2, macOS, Icarus Verilog and Verilator. The scale of an FST of Verilator is still unknown to `view`.
- Rows that run several tests in one job. Their result files stand one directory deeper. The recommendation leaves them with the message of the runner. Look at how many failures of a nightly run come from them.
- Fourteen of the 24 bugs failed none of the smoke tests. The whole regression of the template would show them.

## Approval

The answer "おすすめで" approves the choices 1 (b), 2 (a), 3 (a), 4 (a), 5 (a) and 6 (a), the names of the fields, and the steps T1 to T3.

## Acceptance record

On 2026-12-24 the steps were implemented: T1 in `a6f55bc`, T2 in `e7a9bcd` and T3 in `ea9b493`. The checks ran on Ubuntu 24.04 (x86-64, two CPUs) with Python 3.13, kirimasim 0.7.1 (`e7a1e0c8`) and UVM 2020.3.1.

| Step | Checked | Result |
| --- | --- | --- |
| T1 | `bisect` in both histories, with a build on kirimasim and with `t_smoke` of the template, whose runner was changed to end with 4 for a failed build | Both name the commit with the bug. Unit tests hold both forms, and they fail with the code before T1 |
| T1 | The class and the reason of 2,046 saved runs without the fields, by the old and the new code: 166 configurations of the handbook, 231 runs of it with planted faults, 1,391 tests of kirimasim-tests (`92f5cbe6`) and 258 runs of the template | All are the same. Five first errors differ: they now show the last line of the log and not the missing JUnit file |
| T1 | A plan with the fields as TOML, CSV and Excel with English and Japanese headings | The same plan each time |
| T2 | The 52 failures of the ten bugs | 10 groups and 9 signatures, as in the table |
| T2 | The 231 failures of the handbook | 26 groups |
| T2 | Two bugs of one module in one regression | One group of 6 with the positions `rtl/cmd_dma_cq.sv:150` (5) and `rtl/cmd_dma_cq.sv:151` (1). `--earlier` finds the group in a regression from before T2 |
| T3 | The three cases of `view` | 8435 ns with the scope, 595 ns and 10 ns, by reading the saved files. A stand-in for the viewer got the right positions |
| T3 | The 12 formats of the UVM time | 10 are right. The other two are those named above |

- `dv.py regress --tag smoke` of the template ran with the new code, without a change of the template, and gave one group for the six failures of the bug `wr_data_stops`. The reader of kirimasim-vscode at `cbd4c20` opened the regression with the new fields.
- All 166 configurations of the handbook at `7293e38` passed on kirimasim 0.7.1, `local-cordic` among them. The settings file of `tools/kirimasim_shims.py` had to be completed by hand for this: the handbook now also asks for the identity of the binary. The acceptance at `2a9aa2f` is not affected.

Details that the proposal left open, and how they were settled:

- The first error of the simulator counts only when the simulator itself ended with another code than 0. A build with `fail_on_error = false` accepts its `$error` messages, and they do not become the symptom. `view` follows the same rule.
- A run that failed only by its measurements or formal checks keeps no error of the simulator.
- A line that `first_error_pattern` selected makes the signature before anything else, as the plan names it on purpose.

## Local viewer check on macOS

On 2027-01-01, `kirimasim-regress view` at `3ac38773f` returned 0 on all three calls with separate Surfer 0.7.0 processes on macOS arm64. The [paired viewer setup](m6e-paired-surfer-proposal.md) gives each instance a working directory, a local WCP listener and a port of its own. Use a new instance on each trial. On the first trial a second load in one process timed out.

The original failure directories were unavailable. I used a small signal with edges around the three positions. kirimasim 0.7.5 (`6ea14ad05`) wrote FST and VCD at 1 ps precision. For the FSTs, the [test runner](../../tests/test_viewer.py) pattern supplied a failed JUnit case and a simulator result on a diagnostic retry. For the VCD a direct build printed a UVM error at 10 ns. A log rule made that test fail.

| Input of the check | Time from the failure | Tick sent to the viewer | Reader output in fs |
| --- | --- | ---: | ---: |
| Assertion with scope `tb_top.u_dut.u_wr`, FST | 8435 ns | 8435000 | 8435000000 |
| UVM message with 595000 steps, FST | 595 ns | 595000 | 595000000 |
| UVM message with an explicit unit, VCD | 10 ns | 10000 | 10000000 |

The viewer acknowledged the cursor, marker and viewport requests. A second check on the same WCP connection as each positioning request listed two items for the scoped assertion and one each for the two messages. In this count the marker is an item. A separate inspection request for the details of the marker closed its connection. I then repeated the three ordinary commands above with no inspection request. The pixel positions in the windows and the exact original failure files still need a visual comparison.
