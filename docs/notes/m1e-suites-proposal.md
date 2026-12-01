# Proposal for M1e: kirimasim's own suites as the first real user

[日本語](m1e-suites-proposal.ja.md) · [M1e proposal](m1e-proposal.md) · [Design plan](../PLAN.md#milestones)

The English text is the original. Proposed on 2026-12-01. On 2026-12-01 the maintainer approved it, with the items of "Approvals this proposal needs". The M1e proposal left for later which of kirimasim's suites the tool runs as its first real user. This note proposes the suite, the form of its plan, its reference and its record.

## The suites

kirimasim's tests are in two repositories of their own, both under Apache-2.0.

| Suite | Commit read | Tests | How it runs kirimasim | A reference for kirimasim |
| --- | --- | --- | --- | --- |
| kirimasim-tests | `5de2d090` | 22,773 non-formal tests in the latest nightly, in 40 directories by chapter | `tools/run_kirimasim.py --kirimasim <binary> [test ...]`: each test is `kirimasim <test>.sv` in a temporary directory, with 120 s for each test | Every night, at the newest main of kirimasim, the result of each test, on the `results` branch. The latest: kirimasim `5ae30099` on Linux with GNU 13.3, suite `974102c`, run 46612025542: 17,151 pass, 5,425 unsupported, 197 fail |
| kirimasim-uvm-tests | `8d22fb4c` | 2,817 inputs | `tools/run_kirimasim.py` after `tools/fetch_uvm.py`, which downloads the pinned UVM library | None published. The README gives local results of kirimasim 0.2.1: 99 expected rejections, 2,642 unsupported, 76 failures |

## Choices

1. kirimasim-tests, one job for each test (recommended). A script of this repository, `examples/kirimasim-tests/make_plan.py`, writes the plan: one item for each chapter directory, one test for each test file that the runner selects, and the command `python3 tools/run_kirimasim.py --kirimasim {kirimasim} <test>`. The runner exits with 0 when the test matches and with 1 when it fails or is unsupported, and prints a `FAIL` or `UNSUPPORTED` line, which becomes the first error. So each job compares with one test of the nightly. A test that the runner reports as `KNOWN` exits with 0; a `forbid` pattern for that line keeps it from counting as a pass.
2. kirimasim-tests, one job for each chapter directory. 40 jobs, but the tool reads no JSON of the runner, so it could compare only chapters, not tests.
3. kirimasim-uvm-tests as well, now. It has no published reference for kirimasim, and most of its inputs are still unsupported, so its comparison would not say much yet.

The recommendation is 1. It compares 22,773 tests one by one with a published reference, and it is a real load for the tool: a plan of that size, the writing of results and reports for it, and many short jobs. kirimasim-uvm-tests waits until it publishes a reference for kirimasim.

## The run

- kirimasim at the commit of the newest nightly when the run is made, built on this machine with its release preset. The suite at the commit of that nightly.
- `-j 16` on this machine, and a second run of a part, one chapter, at `-j 1`.
- A limit of 300 s for each job, more than the runner's 120 s, so that the runner's own timeout is what a slow test meets.
- The comparison: pass where the nightly has pass, and fail where it has fail or unsupported, with the reason of the runner's line. A test whose verdict differs is listed with its cause. The nightly runs on Linux and this machine is macOS, so a difference may come from the system; such a test is run again on its own to tell it from a fault of the tool.
- After the run, no process with the mark of one of its jobs is left.

## The record

`docs/notes/m1e-kirimasim-tests.md` and its Japanese version give the machine, the versions and commits, the limits, the commands, the numbers by class, the time, and every test whose verdict differs from the nightly, with its cause.

## Approvals this proposal needs

1. kirimasim-tests first, and kirimasim-uvm-tests when it publishes a reference for kirimasim.
2. One job for each test, with a plan written by `examples/kirimasim-tests/make_plan.py`, and the `forbid` pattern for `KNOWN`.
3. The reference: the nightly at the same kirimasim commit and suite commit; a run on this machine; differences listed with their causes.

## Not confirmed

- The time of the run on this machine. The nightly's time on GitHub's runner was not read.
- The time to build kirimasim at the commit of the nightly.
- How many tests give another verdict on macOS than on Linux.
- Whether the plan's script can call the runner's own selection, `simulation_tests(suite_results.find_tests())` in `tools/run_kirimasim.py`, without starting anything. It was read, not tried.

## Sources checked

On 2026-12-01: the README of kirimasim-tests at `5de2d090` ("Running the suite", "How a test is judged", "Nightly results"), its `tools/run_kirimasim.py` (options and exit code) and `.github/workflows/nightly.yml`; the file `latest/kirimasim.json` of its `results` branch; the README of kirimasim-uvm-tests at `8d22fb4c` ("Running the suite", "Current results"); the licences of both repositories on GitHub.
