# M1e: kirimasim-tests run by the tool

[日本語](m1e-kirimasim-tests.ja.md) · [M1e suites proposal](m1e-suites-proposal.md) · [M1e acceptance runs](m1e-acceptance.md)

The English text is the original. The run was made on 2026-12-01 by the AI assistant, as the approved M1e suites proposal says: kirimasim's own suite, kirimasim-tests, one job for each test, compared test by test with the suite's nightly results at the same commits.

## Machine and versions

| What | Version |
| --- | --- |
| Machine | macOS 27.2.1 (Darwin 27.2.0), arm64, 18 CPUs |
| Python | 3.14.7, for the tool and for the suite's runner |
| kirimasim-regress | 0.1.0.dev0, at the commit that adds this note |
| kirimasim-tests | `974102c`, the suite commit of the nightly below |
| kirimasim | 0.3.0 at `5ae30099`, the kirimasim commit of the nightly below, built on this machine with its `release` preset and AppleClang 21.0.0 (122 s) |
| The reference | The nightly run 46612025542 of kirimasim-tests, `latest/kirimasim.json` of its `results` branch (2026-12-01 11:57 UTC): kirimasim `5ae30099` built with GNU 13.3.0 on GitHub's Linux runner, suite `974102c` |

## Plan and commands

- The plan: `python3 examples/kirimasim-tests/make_plan.py --suite <kirimasim-tests> --out plan.json`: 79 directories, 22,773 tests, the same set of tests as the nightly. `plan validate` gave no error and no warning.
- Each job: `python3 tools/run_kirimasim.py --kirimasim {kirimasim} tests/<dir>/<test>.sv` in the root of the suite, with 300 s for the job; the runner's own limit for a test is 120 s. Pass: exit code 0, with the line `^KNOWN ` forbidden.
- The configuration gives `kirimasim` under `[paths]`, the binary built above.
- The runs: `kirimasim-regress run plan.json --config <config> --root <kirimasim-tests> --out <directory> -j 16`, and `--item ch21 -j 1` for one chapter.

## Results

| Run | `-j` | Time | Pass | Fail (unsupported) | Fail (fail) | Error | Timeout | Tests whose result differs from the nightly |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| All 22,773 tests | 16 | 966 s | 17,151 | 5,425 | 197 | 0 | 0 | None |
| Chapter 21, 269 tests | 1 | 58 s | 214 | 46 | 9 | 0 | 0 | None |
| The nightly | | | 17,151 | 5,425 | 197 | | | |

- Each test was compared with the nightly by its status, not only by pass or fail: a failure of the tool is "unsupported" or "fail" by the runner's line in the output of the job. All 22,773 statuses equal those of the nightly, although the nightly ran on Linux with GNU 13.3 and this run on macOS with AppleClang.
- Chapter 21 at `-j 1` gave the same class for each of its 269 tests as the run at `-j 16`.
- No test reported a known difference (`KNOWN`), on either side.
- After both runs, no process that carried the mark of one of their jobs was left.

## What this run showed of the tool

- Size. For 22,773 jobs the output directory took 119 MB: `results.jsonl` 23.5 MB, `summary.md` 3.8 MB, `junit.xml` 3.5 MB. A report of M2 for a plan of this size needs to summarize, not to list every failure in one page.
- The first error. The runner prints its `FAIL` or `UNSUPPORTED` line with the reason, and then a summary line. For a failure by the exit code alone, the report's first error is that last line ("0/1 tests match", or "0/1 tests match; 1 use what kirimasim does not support yet"), which tells unsupported from fail, but not the reason. The reason is in the output of the job. When the exit code fails, the tool takes the last line that is not empty (`src/kirimasim_regress/run/judge.py`), and a plan has no way to name another line. How a plan could do so is left to a later proposal.
- Many short jobs. 22,773 jobs, each a Python process and a kirimasim process, ran at 16 at a time with no error of the tool.

## Linux acceptance

On 2026-12-04, kirimasim-regress `d079260` ran the same suite on an Ubuntu 24.04 arm64 VM. It used Python 3.12.3 and built kirimasim `5ae30099` with GNU 13.3.0 and the release preset. The generated plan validated without errors or warnings and contained 79 items and 22,773 tests.

The run used `-j 4` and took 13 min 2 s. The 17,151 passes, 5,425 unsupported cases and 197 failures each matched the nightly verdict by test name. There were no tool errors or timeouts. The failing simulator verdicts gave the regression exit code 1. The saved JUnit and the Excel Tests sheet each contained 22,773 test records. [Nightly reference](https://github.com/kurochan001/kirimasim-tests/actions/runs/46612025542)

The nightly elapsed time on GitHub's runner was not measured here. The UVM checks have their own record. [UVM acceptance](m1e-uvm-acceptance.md)

## Linux follow-up on kirimasim 0.4.0

On 2026-12-04 the same Ubuntu 24.04 arm64 VM built kirimasim `90d23767` with GNU 13.3.0 and ran suite `2400911` through kirimasim-regress `0577f0c`. The four-place run took 16 min 26 s. The 22,797 test identities matched the published overnight run of kirimasim `5ff8a0ed` with the same suite and compiler version. [Published comparison run](https://github.com/kurochan001/kirimasim-tests/actions/runs/46917455636)

The follow-up had 18,163 passes, 4,391 unsupported cases and 243 failures. Of the published verdicts, 22,629 were unchanged. There were 52 failures and 85 unsupported cases that became passes. All previous passes remained passes. Another 31 cases from chapter 18 moved from unsupported to fail. The runner reported 23 output differences, five output differences with simulator exit 2 and three accepted designs that the suite expected to reject.

There were no regression errors, timeouts or cleanup errors. The failing verdicts gave the regression exit code 1. JUnit and Excel each retained all 22,797 records.

### macOS replay of the 168 changed verdicts

Both macOS Release builds used AppleClang 21 and the same suite `2400911`. At `90d23767`, all 168 verdicts matched the Linux follow-up for those cases. At `f4010fe9`, all 137 passing verdicts remained passes. Another 16 chapter 18 cases passed, leaving 15 failures in this selection. Both runs kept 168 JUnit and Excel records with zero timeouts or errors.

### Full macOS run at f4010fe9

The full `2400911` suite passed 18,179 cases, reported 4,391 as unsupported and failed 227 at `f4010fe9`. The same 16 chapter 18 cases changed from fail to pass compared with `90d23767` on Linux. Every other verdict matched by test name. The four-place Mac run took 49 min at the observed host load. It had no errors, timeouts or cleanup errors, and JUnit and Excel each retained all 22,797 records.
