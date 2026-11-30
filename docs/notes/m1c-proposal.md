# Proposal for M1c: judging, and the adapters of kirimasim and Icarus Verilog

[日本語](m1c-proposal.ja.md) · [Design plan](../PLAN.md#milestones) · [Judging](../PLAN.md#judging) · [Open points for the proposals](../PLAN.md#open-points-for-the-proposals)

The English text is the original. Proposed on 2026-12-01. On 2026-12-01 the maintainer approved every recommendation of this note, the items of "Approvals this proposal needs" among them. It fixes how a test with a build runs on kirimasim and on Icarus Verilog and how its runs are judged, and decides the six open points of M1c.

## Purpose

| Milestone | Content | Exit criteria |
| --- | --- | --- |
| M1c · Judging | Apply pass rules through kirimasim, Icarus Verilog and runner-script adapters. | Exercise each class in the adapter's verdict table and check runner JUnit evidence. Check actual result files against exit codes on the latest main of kirimasim, and check that a kirimasim without P10 M1, such as the 0.3.0 release, gives errors without starting its tests. With the rules for UVM, a log with UVM's summary and no error message passes, one with a `UVM_ERROR` message fails and one without the summary fails; the first error of such a run is the first line that matches a forbidden pattern. |

M1b runs runner-script tests. M1c adds the tests that name a build.

## Adapters

A build names its simulator. The name chooses the adapter, and the configuration says which command the name means (`[simulator.<name>] command`).

| Simulator | Build | Run |
| --- | --- | --- |
| `icarus` | `iverilog -g2012 -o <build>/sim.vvp [-s <top>] <options> <files>`, once for each build, in the plan's root | `vvp -n <build>/sim.vvp <args> <plusargs>` in the attempt's directory; `vvp` is the one beside the `iverilog` command, or else the one in `PATH` |
| `kirimasim` | None: each run compiles from the sources | `kirimasim --top=<top> --result=<attempt>/result.json --fail-on-error [--seed=<n>] [--max-wall-time=<s>] [--wave=<attempt>/wave.vcd] <options> <files> <args> <plusargs>` in the attempt's directory |

- The plusargs are those of `seed_arg`, `param_arg`, `input_arg` and `wave_arg`, as for a runner script. kirimasim takes the seed through `--seed` and needs no `seed_arg`.
- `--fail-on-error` is passed unless the build sets `fail_on_error = false`. `--max-wall-time` is the test's time limit, so that kirimasim ends the run by itself and names the reason; the tool's own limit stays.
- On a diagnostic rerun, kirimasim gets `--wave`. Icarus Verilog has no such option; its rerun adds `wave_arg`, which the testbench reads.
- Builds run first, as jobs of the pool, and their tests after them. Each build has a record in `results.jsonl` and a test case `<build>/build` in `junit.xml`.
- Paths in `files` and `options` are made absolute against the plan's root, as the run is started in the attempt's directory.
- A build with `simulator = "verilator"` waits for the Verilator adapter of M3, and its tests are recorded as error with the reason "no adapter".

## Judging a run of Icarus Verilog

Observed with the corpus's pin, Icarus Verilog 14.0 (devel) at `ca6b8d376`, on 2026-12-01:

| What the test does | Exit code of `vvp -n` | Line |
| --- | --- | --- |
| `$finish` | 0 | `$finish called at ...` |
| `$fatal(1, ...)` | 1 | `FATAL: <file>:<line>: <message>` |
| `$error(...)`, then `$finish` | 0 | `ERROR: <file>:<line>: <message>` |
| `$stop` | 0, as `-n` makes it end | `$stop called at ...` |
| An error in the sources | `iverilog` exits with 1 | `<file>:<line>: error: <message>` |

- So the Icarus adapter has one written rule of its own: a line that starts with `ERROR:` or `FATAL:` fails the run, as `$error` does not change the exit code. It is documented as the adapter's rule, as kirimasim's is `--fail-on-error`.
- A nonzero exit code of `vvp` fails the run. A run ended by a signal is error.
- The first error is the first `ERROR:` or `FATAL:` line, or the first line that matches a forbidden pattern.

## Judging a run of kirimasim

The draft table of the plan stays, with these refinements:

| Exit code | Class | Reason |
| --- | --- | --- |
| 0 | Pass, when the pass rules hold | |
| 1 | Fail | `$fatal`, `$error` with `--fail-on-error`, `$stop` with `--stop=error` |
| 2, stage `elaboration` | Fail | "build" for an error in the sources; "limit" when the first error's kind is `limit` |
| 2, stage `lowering`, kind `unsupported` | Fail | "unsupported" |
| 2, stage `simulation` | Fail | "run-time error" |
| 2, stages `command_line`, `vpi_load`, `sir_load`, `native_build` | Error | The stage |
| 3 | Error | "internal" |
| 4, 5 | Timeout | The reason of the result file |
| 6 | Fail | "resource limit" |
| 130 | Timeout at the tool's deadline; otherwise not run | |
| A signal, or no result file | Timeout at the deadline, not run on an interrupt, otherwise error | |

- The first error comes from the result file: its message, with its file and line, and the time's text when it has one.
- Observed on 2026-12-01 with kirimasim at `4f29ce63`, a commit of main with P10 M1 from a local build: `$finish` gave 0 with the stage `simulation`; `$fatal` gave 1 with the first error of kind `fatal`; `$error` with `--fail-on-error` gave 1 with the kind `error`; an undeclared identifier gave 2 with the stage `elaboration` and the kind `input`.

## A kirimasim without P10 M1

Before any job starts, the tool runs `kirimasim --fail-on-error --result=<file> parse <empty module>`. A kirimasim with P10 M1 exits with 0 and writes the file; one without it rejects the unknown option with 2, as CLI.md section 2 says of options that are not implemented. Then every test on that kirimasim is recorded as error, "kirimasim without P10 M1", without being started. On 2026-12-01 kirimasim at `4f29ce63` passed the probe, and rejected an unknown option with 2 and the line `kirimasim: error: unknown option`.

## The six open points of M1c

| Point | Decision |
| --- | --- |
| Known failures | A new field, `known_error`: a pattern. A run is a known failure only when its class is fail, the test names a `known_issue`, and its first error matches `known_error`. A run of another class, or whose first error does not match, is a new failure. A test with `known_issue` and no `known_error` is a warning of the check, and then every fail of it is known, as before |
| Skipped tests | A skipped test stays "not run" and never counts as a pass. The exit code is 1 with one, unless `run --allow-skipped` is given, as `run --allow-known` does for known failures |
| Failed builds | The tests of a build that failed on an error of the sources are fail with the reason "build failed", as kirimasim's error of elaboration is. A build that could not start, such as a missing command, gives error |
| Goals without `--coverage` | They are not checked, and the summary says that coverage was not collected. The exit code does not change. M3 checks them when coverage is collected |
| JUnit | A known failure is a `failure` whose message starts with "known failure (<issue>)"; with `--allow-known` it is `skipped` with the same message. A failed build is a `failure` of its test case `<build>/build` and of each of its tests |
| The first error of a runner script | The message of the first `failure` or `error` of its JUnit file. When that message names a file with "see <file>" and a file of that name is in the attempt's `out/`, the first line of it that contains "error" is added. For `local-cordic` this gives the error of kirimasim's verifier |

## Exit criteria

- Each row of the two tables above has a test, with small stand-ins of `iverilog`, `vvp` and `kirimasim` that give the exit codes and result files of the row, so that CI needs no simulator.
- `tools/check_simulators.py` runs small designs on the real simulators that it finds and prints each class. Its output, with Icarus Verilog at `ca6b8d376` and kirimasim at the commit of main that is used, goes into the record of M1c.
- The probe for P10 M1 is tested with a stand-in that rejects the option.
- The UVM rules of the plan pass a log with the summary and no error, fail one with a `UVM_ERROR` message, and fail one without the summary; the first error is the first line that matches a forbidden pattern.
- Each of the six decisions has a test.

## Approvals this proposal needs

1. The two adapters, their commands, and the simulator names `icarus` and `kirimasim`.
2. Builds as jobs that run before their tests, with a record and a JUnit test case each.
3. The Icarus adapter's rule on `ERROR:` and `FATAL:` lines.
4. The refined table of kirimasim's classes, and the probe for P10 M1.
5. `known_error`, `run --allow-known` and `run --allow-skipped`, and the other four decisions above.
6. Stand-ins of the simulators in the tests, and `tools/check_simulators.py` for the real ones.

## Not confirmed

- kirimasim at the newest commit of main (`6703a5b0` on 2026-11-30) was not built here; the checks used `4f29ce63`. The checks of M1e run on the latest main of that day.
- The 0.3.0 release was not run; the probe's answer for it rests on CLI.md section 2.
- How Icarus Verilog's messages read in other versions than `ca6b8d376`.

## Sources checked

On 2026-12-01: the plan's "Judging", "UVM tests", "Running", "What this tool needs from kirimasim" and "Open points for the proposals"; kirimasim's CLI.md at `6703a5b0` (sections 1, 2, 2.8 and 5); runs of kirimasim `4f29ce63` and of Icarus Verilog `ca6b8d376` on small modules; the JUnit file of `local-cordic` from the corpus's run 46202819967.
