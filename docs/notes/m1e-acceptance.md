# M1e: the acceptance runs of M1 on the corpus

[日本語](m1e-acceptance.ja.md) · [M1e proposal](m1e-proposal.md) · [Acceptance corpus](../PLAN.md#acceptance-corpus)

The English text is the original. The runs were made on 2026-12-01 by the AI assistant, while the maintainer was away, as the approved M1e proposal says. On 2026-12-01 the maintainer accepted M1 on this record.

## Machine and versions

| What | Version |
| --- | --- |
| Machine | macOS 27.2.1 (Darwin 27.2.0), arm64, 18 CPUs |
| Python | 3.14.7, for the tool and for the corpus's runners |
| kirimasim-regress | 0.1.0.dev0, at the commit that adds this note |
| The corpus | lsi-verification-method at `2a9aa2f`, its main |
| Icarus Verilog | 14.0 (devel) at `ca6b8d376`, the corpus's pin |
| kirimasim | 0.3.0 at `4f29ce63`, a commit of main, built on this machine with AppleClang 21.0.0 as a build for profiling |

## Plans and commands

- The plan: `make_plan.py --lsi <corpus> --out icarus.json`, and `--out icarus.xlsx` for the workbook: 139 examples, 166 tests, with the limits of `tools/run_regression.py` (10800 s for a job; each runner's own for a command).
- The plan for kirimasim: `make_plan.py --lsi <corpus> --out kirimasim-plan.json --job-timeout 900 --command-timeout 70 --child-timeout 900`, the limits of the reference run, with `path = ["{kirimasim_shims}"]` and `env = { KIRIMASIM_ADAPTER_CONFIG = "{kirimasim_adapter}" }` added to its defaults. `tools/kirimasim_shims.py --lsi <corpus> --kirimasim <binary> --out <directory>` wrote the corpus's commands, with their own limit of 60 s as the corpus's script sets it.
- Each run: `kirimasim-regress run <plan> --root <corpus> --out <directory> -j <N>`, with a configuration that names the two paths for kirimasim.
- The reference for Icarus Verilog: `python3 tools/run_regression.py --suite simulation --profile smoke --jobs 8 --out <directory>` with an `--example` for each of the 139 examples, on the same machine.
- The reference for kirimasim: the corpus's "Kirimasim latest" run 46333723447 of 2026-11-30 at kirimasim `4f29ce63`, with 900 s for a job, 70 s for a command and 900 s for a child, on GitHub's runner.

## Results

| Run | `-j` | Time | Pass | Fail | Error | Timeout | Jobs whose verdict differs from the reference |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Icarus Verilog, JSON plan | 1 | 253 s | 166 | 0 | 0 | 0 | None |
| Icarus Verilog, JSON plan | 8 | 38 s | 166 | 0 | 0 | 0 | None |
| Icarus Verilog, workbook plan | 8 | 39 s | 166 | 0 | 0 | 0 | None |
| Reference, `tools/run_regression.py` | 8 | 39 s | 166 | 0 | 0 | 0 | |
| kirimasim, JSON plan | 8 | 105 s | 165 | 1 | 0 | 0 | None |
| kirimasim, JSON plan | 1 | 677 s | 165 | 1 | 0 | 0 | None |
| Reference, run 46333723447 | 2 | | 165 | 1 | | | |

- The one failure on kirimasim is `local-cordic`, as in the reference. Its first error in the report: "w16-i16-g4-boundaries: build failed; see w16-i16-g4-m0-build.log; kirimasim: internal error: SIR verifier: process @19 cordic_tb.dut.g_iteration[0]…", the error that kirimasim issue 144 describes.
- No job of the reference timed out, and none here.
- After every run, no process that carried the mark of one of its jobs was left.
- The reference runner adds a test case of its own, `campaign-integrity`, which checks the record of the whole campaign; the tool has no such case. The reference's kirimasim run also audits each start of kirimasim; the tool does not. In a trial run of three examples, the corpus's commands recorded 14 lowerings of `local-cordic` that ended with code 3, as the reference reports 14 abnormal ends.

## Against the criteria of "Acceptance corpus"

| Criterion | State |
| --- | --- |
| With Icarus Verilog, each configuration passes exactly where `tools/run_regression.py` reports success, and is a timeout exactly where it reports a job timeout | Met on this machine: the same 166 verdicts; no timeout on either side |
| With kirimasim, the same against the corpus's run at the same commit, and the report lists `local-cordic` with its first error | Met at `4f29ce63`, which is not the newest main |
| The plan written as a workbook gives the same jobs and verdicts as its JSON plan | Met: the same 166 verdicts |
| `-j 1` and `-j N` agree; a run cut short by a time limit is a timeout; no process is left | Agree for Icarus Verilog and for kirimasim; no process left. The corpus reached no time limit, so a timeout is shown only by the tests of M1b |

## Not confirmed

- kirimasim at the newest main, `6703a5b0`, which has no run of the corpus and was not built here.
- Linux: every run here is on macOS. CI runs the tests of the tool on Linux after a push.
- kirimasim's own suites as the first real user, and the additional check with UVM, which needs Verilator 5.052.
