# Proposal for M1b: running a regression

[日本語](m1b-proposal.ja.md) · [Design plan](../PLAN.md#milestones) · [Running](../PLAN.md#running) · [Outputs of a regression](../PLAN.md#outputs-of-a-regression) · [Open points for the proposals](../PLAN.md#open-points-for-the-proposals)

The English text is the original. Proposed on 2026-12-01. On 2026-12-01 the maintainer approved every recommendation of this note, the items of "Approvals this proposal needs" among them. It fixes how a regression runs and what it writes, and decides the four open points of M1b.

## Purpose

M1b runs the selected tests of a plan in parallel, ends each job with every process it started, and writes the results. The plan's milestone table asks for this:

| Milestone | Content | Exit criteria |
| --- | --- | --- |
| M1b · Execution | Select tests, list jobs with `run --list`, and schedule parallel jobs within the CPU budget. Write run and build records, the Markdown summary and JUnit results. Rerun a failed attempt with waveforms in the same regression. Show the progress in the terminal. Give each test its parameters and settings files. Record the settings in effect. | `-j 1` and `-j N` give the same classifications. Record timeouts and interrupts. On Linux and macOS, small scripts test both: a stop handler starts a child in a new session and exits at once, and the child records its PID and ignores SIGINT. The child is gone before the slot is reused or the interrupt returns. While one job times out, a parallel job keeps running. A same-seed rerun keeps the logs and result rows of both attempts, each with a new output directory. The progress lines give the counts by class, and each failure as soon as it is known. `junit.xml` holds the three attempt names of the JUnit check in "Outputs of a regression", at `-j 1` and at `-j N`. A test whose settings file is missing is recorded as error without being started; both ways of giving a file to a test are tested, a parameter reaches the test through `param_arg`, and each attempt records the parameters and the file's SHA-256. `regression.json` and `run --list` give the settings in effect with the place each came from. |

## What M1b runs, and what waits for M1c

- M1b runs runner-script tests from start to end: it starts them, ends them, and judges them by the written rules that need no simulator: the exit codes, the `require` and `forbid` patterns, and the JUnit file. The acceptance corpus is made of such tests.
- A test that names a build needs the adapter of its simulator, which comes with M1c. Until then, M1b records it as error with the reason "no adapter", without starting it, and the regression does not pass.
- The classes of kirimasim's exit codes, the first error from a result file, and the choices that "Open points for the proposals" gives to M1c stay with M1c: known failures, skipped tests, failed builds and goals of coverage. M1b follows the plan as it is written on them. M1b gives each class its element of JUnit; that of a known failure and of a failed build stays with M1c.

## Ending a job with every process it started

This is the mechanism that the plan left not confirmed on macOS ("A job is ended with every process it started").

- Each attempt starts in a session of its own, with one more variable in its environment: `KIRIMASIM_REGRESS_JOB`, whose value names the regression and the attempt and is new for each. Every process that the job starts inherits it, also one that starts a new session and outlives its parent.
- To end a job, the tool sends its stop signal to the job's process group and to every process that carries the job's mark, waits for the grace period, then kills every process that still carries the mark. It looks again until none is left, and only then releases the job's places.
- The tool finds the marked processes of its own user in `/proc/<pid>/environ` on Linux and with `ps -x -E -ww` on macOS. On 2026-12-01 a test on macOS 27.2.1 (Darwin 27.2.0) found, by its mark, a child that had started a new session, ignored SIGINT and outlived its parent, whose parent was then launchd.
- If a marked process is still there after the last look, the tool records a cleanup error, stops starting jobs, and marks the regression incomplete, as the plan says.
- A process that clears its own environment escapes the mark. This is not confirmed to happen in the corpus, and it is listed under "Not confirmed".
- The stop signal is SIGINT for every job: kirimasim then writes its result file, and a Python runner runs its `finally` blocks. The grace period is `[run] grace` of the configuration, 10 seconds by default.

## The four open points of M1b

| Point | Decision |
| --- | --- |
| A log without end | `[run] log_limit` of the configuration, 1 GiB by default, written as a whole number with `KiB`, `MiB` or `GiB`. An attempt whose log reaches it is ended like a timeout, and is recorded as error with the reason "log limit" |
| CI that cancels a job | The tool treats SIGTERM as it treats Ctrl-C: it stops starting jobs, ends the running ones as above, writes the results so far, and exits with 130. CI's own time to wait before it kills must be longer than the grace period and a few seconds more; the README of a team's CI says so |
| Waveforms of a runner script | A new field, `wave_arg`: the arguments that the diagnostic rerun adds, such as `--wave`. A test without it is rerun unchanged, and its record says that no waveforms were asked for |
| Variables inherited from the shell | `[run] record_env` of the configuration lists the names of variables whose values `regression.json` records, such as `VERILATOR_ROOT`. None by default, as a variable can hold a private path or a secret |

`cpus` above `-j` is an error before any job starts, as M1a decided.

## The command

```text
kirimasim-regress run <plan> --out <directory> [-j N] [--root DIR] [--item ID] [--test NAME]
    [--tag TAG] [--priority N] [--random-seeds] [--master-seed N] [--wave-rerun] [--list]
    [--config FILE] [--map FILE] [--encoding ENC]
```

- `--item`, `--test` and `--tag` may be given more than once; a test is selected when it matches any of them. `--priority N` selects the items of priority 1 to N.
- `--list` prints the settings in effect, each with its place, and each job with its command, and runs nothing. It needs no `--out`.
- `--wave-rerun` reruns each failed attempt once with waveforms, as the next attempt of the same test and seed.
- `--random-seeds` derives each seed of a count from the master seed, the test name and the index: the first 8 bytes of SHA-256 of `<master>:<test>:<index>`, as a number, taken modulo 4294967296. `--master-seed` gives the master; without it, the tool draws one and records it.
- The exit codes are those of "Regression exit codes": 0, 1, 2 and 130.

## Order and places

- Jobs start in the order of item priority (1 first, then items without one), then in the order of the plan. Ordering by earlier times comes when there are earlier regressions to read (M4).
- A job takes `cpus` of the N places. `-j` defaults to `[run] jobs` of the configuration, or else the number of CPUs that the process may use.
- Each attempt has its own directory, `runs/<test>/<seed>/attempt-<n>/`, with `unseeded` for a run without a seed. A runner script gets the new directory `out/` inside it through `out_arg`.

## What a test receives

- The command of a runner script is the script, started with the Python that runs the tool when its name ends in `.py` or with `interpreter`, then `args`, then `out_arg` with the attempt's `out/`, then `timeout_arg` with `command_timeout` in seconds, then `seed_arg` with the seed, then `param_arg` for each parameter, then `input_arg` for each settings file, then `wave_arg` on a diagnostic rerun. Names in braces are filled as M1a says.
- A settings file is given as an absolute path, or copied into the attempt's directory under the name that `input_copy` gives. The record keeps the path relative to the plan's root and the SHA-256 of the file.
- The environment is that of the tool, with `env` and `path` of the test and the mark of the job.

## What a regression writes

| File | Content |
| --- | --- |
| `regression.json` | Schema `kirimasim-regress.regression/1`: the tool's version, Python, the system, the plan's file and digest and the SHA-256 of its file, the selection, `-j`, the settings in effect with their places, the recorded variables, the master seed, the start and end times, and whether it finished or was interrupted |
| `results.jsonl` | Schema `kirimasim-regress.results/1`: one line for each attempt as it ends, with the item, test, seed, attempt, command, class, reason, exit code, first error, times, directory, parameters, and settings files with their SHA-256 |
| `summary.md` | The counts by class, the partial or interrupted state at the top, each item with its verdict, and each failure with its first error and the command that runs it again |
| `junit.xml` | One test case per attempt, `classname` the item ID and `name` `<test>/<seed>/attempt-<n>`. A fail and a timeout are `failure`, an error is `error`, and not run is `skipped`, each with the reason |

- The first error of a run that fails on a pattern is the first line that matches a forbidden pattern, or, for a missing required pattern, the pattern itself. For a runner script, it is the first `failure` or `error` message of its JUnit file, or else the last line of its log.
- Text in these files is UTF-8. The log of an attempt is read as UTF-8 with any byte that does not decode replaced.
- Times are written in UTC as ISO 8601.

## Progress in the terminal

One line when a job starts or ends, and one line for each failure as soon as it is known:

```text
[  12/166  pass 10  fail 1  error 0  timeout 1 | running 4 | 00:03:12] fail local-cordic/unseeded/attempt-1: build failed; see w16-i16-g4-m0-build.log
```

## Exit criteria

The plan's criteria above, with these tests, on Linux and macOS:

- A stop handler that starts a child in a new session and exits at once, with a child that records its PID and ignores SIGINT: the child is gone before the job's places are used again, after a timeout and after an interrupt.
- While one job times out, a parallel job keeps running and passes.
- The JUnit check of "Outputs of a regression", at `-j 1` and `-j 4`, with `--wave-rerun`.
- A missing settings file, `input_arg`, `input_copy` and `param_arg`, each recorded with the SHA-256 or the value.
- A log that reaches `log_limit`; SIGTERM to the tool; `cpus` above `-j`; a test with a build.
- The corpus's plan with `run --list` gives the same commands as `tools/run_regression.py --list`, apart from the output directories.

## What changes in the plan after approval

- "Running", "Tests that are runner scripts", "Outputs of a regression" and "Command line" take the forms above; "A job is ended with every process it started" says how; `wave_arg`, `log_limit` and `record_env` are added.
- The four M1b points of "Open points for the proposals" record their decisions.

## Approvals this proposal needs

1. M1b runs runner-script tests and records a test with a build as error until M1c.
2. The mark of a job in its environment, found in `/proc` and with `ps`, to end every process it started.
3. SIGINT as the stop signal of every job, and 10 seconds of grace by default.
4. `log_limit` (1 GiB), SIGTERM as an interrupt, `wave_arg`, and `record_env`.
5. The options of `run`, among them `--wave-rerun`, and the derivation of random seeds.
6. The files of a regression and their schemas, the mapping of classes to JUnit, and the form of the progress lines.

## Not confirmed

- Whether a process of the corpus clears its environment and so escapes the mark.
- `/proc/<pid>/environ` on the Linux runners of GitHub and of the local GitLab; it is checked by the tests of M1b in CI.
- How long CI's runners wait between their own stop signal and their kill; a team sets it above the grace period.
- Whether `ps -E` shows the whole environment on every macOS version that teams use; the test above used 27.2.1.

## Sources checked

On 2026-12-01: the plan's sections "Running", "Judging", "Outputs of a regression", "Regression exit codes", "Command line", "A job is ended with every process it started" and "Open points for the proposals"; a test of `ps -x -E -ww` on macOS 27.2.1 with Python 3.14.7.

## Local launch checks

On 2026-12-31 the maintainer chose [A](family-integration-proposal.md). On macOS, Python 3.14.7, the two tests in `tests/test_run.py` and one in `tests/test_adapters.py` passed at `09ed30b`. They use small scripts and a stand-in build. A non-executable script and a passing job gave one error and one pass at `-j 1` and in reverse order at `-j 2`. The regression finished with status 1. The attempt log, JSON, summary, JUnit and regenerated workbook agreed. A missing interpreter gave an error with no exit status. A runner that exited 1 failed. Each had one diagnostic attempt with `--wave-rerun`. A build that could not start kept its dependent test from running.

An invalid timeout returned 2. Interrupting a parallel runner after the launch error returned 130 and ended the child it started. The two rows retained the launch error and the interruption. This used the child in `tests/test_run.py`. The [system program case](https://github.com/kurochan001/kirimasim-regress/issues/3) needs a separate check.

I ran `report`, `triage --json` and a self-comparison with `diff --json` on directories from `v0.1.0`, `fc27083` and the correction. The first two ran both tests successfully. The new directory had one failure group. No directory had a verdict change against itself. Compared with each older directory, the new one changed just the verdict of `launch`. The other job passed in all three. The SHA-256 of each `results.jsonl` stayed the same. With the [review pins](family-review-2026-12-31.md), the VS Code reader accepted both attempts and rejected zero rows. The database tool found no simulation in the two script attempts and wrote no database.

The launch checks passed in GitHub CI on Ubuntu 24.04 and macOS 26. Not confirmed: the live editor. Open the two-job directory, find the two attempts and open the log of the one that could not start.

## Leftover children on macOS

[Issue 3](https://github.com/kurochan001/kirimasim-regress/issues/3) showed that a system program can inherit the mark while `ps -E` omits it. The original test with a Python child still passed. On macOS the runner now checks two more things before reporting that a job has ended. It probes the job's group with signal zero. It also takes a shared advisory lock on `output.log` before launch. After closing its own handle it tries a nonblocking exclusive lock through a second open. A child in a new session may still hold the original handle as standard output or standard error.

Only the live leader's group and the marked processes receive stop signals. Neither a group number after the leader ends nor a busy file identifies a process to kill. If the group or lock remains busy at the end of the grace period, the runner reports `cleanup_error`, marks the regression unfinished, stops issuing jobs and returns 1. An interrupt still takes precedence with exit 130. Check the job's children before starting another run.

On 2026-12-31, macOS arm64, I ran the small scripts in `tests/test_run.py` and repeated the issue with `/bin/sleep`. At `846aaba` the cleanup check returned success with three surviving children. At `17ef0fa` all three gave a cleanup error. Their fixtures removed the remaining children. The checks cover a parent that exits, one that waits until interrupted, and a new session with the inherited log. The first two also ran with both output streams redirected. A marked Python child in a new session was stopped. A short sleep that ended within the grace period and a job with no children both gave clean exits.

### A detached child with both output streams redirected

At [issue 10](https://github.com/kurochan001/kirimasim-regress/issues/10), a child in a new session redirected its two outputs, kept standard input and survived a clean result. I reproduced this with a short sleep before `6b494682a`. The local pool and the Slurm worker now use the same launch check. On macOS the job gets immediate end of input from an empty, read-only file. A shared lock stays with the inherited handle. The parent checks a separate handle to the same file after the leader exits. The temporary name goes away at launch. A busy lock only supplies evidence of a survivor. It gives no authority to signal a process.

I ran the six modes of the hidden-child test on macOS. The launcher's immediate exit gave 1, set `cleanup_error`, left the regression unfinished and held back the next job. The timeout gave the same cleanup indication. A keyboard interrupt returned 130 and recorded the error. A separate session kept running in each case. The fixture removed the children it started. A local Slurm worker recorded exit 0 from its leader and `cleanup=false`. Thirty failed launches left the same number of open descriptors. With temporary files disabled, the launcher supplied end of input through the null device.

A child that starts another session, hides its mark and replaces all three standard streams can still escape. I reproduced that limit with a bounded fixture and stopped its child. On a host without temporary files or locking, only the remaining checks work. Not confirmed on a cluster. Repeat the worker test on a real submission host and verify the saved receipt before returning capacity.
