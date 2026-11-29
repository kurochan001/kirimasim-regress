# FAQ

[日本語](FAQ.ja.md) · [Project README](../README.md) · [Glossary](GLOSSARY.md) · [Design plan](PLAN.md)

[Getting started](#getting-started) · [Runs and verdicts](#runs-and-verdicts) · [Coverage goals](#coverage-goals) · [CI and cluster execution](#ci-and-cluster-execution)

## Getting started

### What can I run today?

You can generate a verification plan with Git and Python 3.11 or later. Follow the README example, then open `lsi-smoke.json` and search for `local-fifo-depth3-width8` to see its runner script and arguments. Plan generation uses only the Python standard library. Running the plan is proposed for M1 and writing an Excel report for M2. [Generate an example plan](../README.md#generate-an-example-plan)

### Why does the example produce 166 tests from 139 examples?

At the pinned revision `2a9aa2f`, the generator selects 139 simulation examples and writes one test for each parameter combination. For `local-fifo`, three depths and two widths yield six tests. The count of 166 describes what the plan contains. [Examples and parameters](../README.md#generate-an-example-plan)

### Will my team need Excel or openpyxl?

The generator writes JSON or TOML with the standard library. The proposed runner will also read CSV. For teams using Excel, openpyxl is approved for reading plans in M1d and writing reports in M2. A mapping will identify the sheet, header row and columns in an existing workbook. [Plan formats and workbook layout](PLAN.md#verification-plan)

### Which kirimasim will the runner need?

The planned kirimasim adapter targets the latest main of kirimasim. It reads the result file of `--result=<file>` and passes `--fail-on-error`, which kirimasim added in P10 M1 on 2026-11-29. The 0.3.0 release of 2026-11-26 has neither, and the tool will not start tests on such a kirimasim. The project version on main is still 0.3.0, so tell builds apart by the commit that `kirimasim --version` prints. Plan generation needs no simulator. [kirimasim adapter](PLAN.md#judging) · [kirimasim phases](GLOSSARY.md#kirimasim-phases-and-terms)

### How can I generate a nightly plan and check which inputs it used?

After the README checkout step, run this command from the root of this repository. It writes a new TOML plan with seed 23.

```sh
python3 examples/lsi-verification-method/make_plan.py \
    --lsi ../lsi-regress-example --profile nightly --seed 23 --out lsi-nightly.toml
```

Open `lsi-nightly.toml`. Under `[plan]`, look for `profile = "nightly"` and `seed = 23`. Under `[plan.source]`, `commit` identifies the corpus checkout and `registry_sha256` identifies the exact registry bytes. The commit field is empty for an exported directory without Git metadata. [Generator and source fields](../examples/lsi-verification-method/README.md)

### What if the script path in the generated plan is missing from this repository?

For the README example, look under `../lsi-regress-example`. A path such as `examples/local-fifo/run.py` is relative to that corpus checkout. The planned M1 run command takes `--root ../lsi-regress-example` when the plan file is saved here. [Plan root](GLOSSARY.md#plan-root) · [Corpus example](../examples/lsi-verification-method/README.md)

### Our plan is an Excel workbook. Which file should we edit when a test changes?

In the M1d design, edit the workbook and regenerate the TOML copy. Commit both files together. Review the TOML diff to see which test or pass rule changed. The proposed `plan check` command detects when the two files disagree. [Versioning an Excel plan](PLAN.md#keeping-an-excel-plan-under-version-control)

## Runs and verdicts

### If two seeds pass and one times out, what happens to the item?

Under the proposed rules, the item times out. Each selected run keeps its own verdict. If several kinds of unsuccessful outcome occur, the item takes the first applicable verdict in the sequence fail → error → timeout → not run. An item with no selected tests is marked not run. [FIFO verdict example](PLAN.md#judging)

### Where will I find the evidence for a failed seed?

Look up the test and seed in the proposed `results.jsonl`. The record gives the command, first error and attempt directory. For example, `runs/fifo_order/2/attempt-1/` holds the first attempt for seed 2. Repeating it with the same seed creates `attempt-2/`, so both logs remain available for comparison. [Result files](PLAN.md#outputs-of-a-regression) · [Run and attempt](GLOSSARY.md#run-attempt)

### Why can a job time out while its current command still has time left?

`timeout` covers the whole job, including probes, compilation and simulation. `command_timeout` gives the runner a limit for each command. If simulation starts 35 seconds into a 60-second job, shutdown starts at second 60 even if the simulation has a 30-second allowance of its own. [Timeout diagram](PLAN.md#job-and-command-time-limits)

### The script exited with code 0. Why would the test still fail?

In M1, the plan checks the exit code, the log and the runner script’s JUnit file. These examples assume code 0 is allowed, the script finished in time and all other checks passed.

| Evidence from the attempt | Planned verdict |
| --- | --- |
| JUnit lists at least one case and every case passed. | Pass |
| A JUnit case contains `<failure>` or `<error>`. | Fail |
| A JUnit case was skipped. | Fail by default. The plan can allow skips with `junit_skipped = "allow"`. |
| The expected JUnit file is missing or unreadable. | Error |
| JUnit passed, but the log lacks a required pattern or contains a forbidden one. | Fail |

[Runner-script checks](PLAN.md#tests-that-are-runner-scripts) · [Pass rules](PLAN.md#judging)

### How do I reproduce the same seeds at a different parallelism?

For an ordinary planned run, `seeds = [4, 9]` runs seeds 4 and 9. With `defaults.first_seed = 10`, a count of `seeds = 3` runs 10, 11 and 12. In exploration mode, retain the master seed as well as the plan, design fingerprint and simulator version. Individual seeds are derived from the master, test name and seed index, so both runs use the same seeds in rounds they both reach. A wall-clock limit can change how many rounds fit. To repeat the exact tests and seeds from a timed run, use the seeds in its saved results. [Seed rules](PLAN.md#seeds) · [Random verification](PLAN.md#random-verification)

### A waveform rerun passed. What happens to the original failure?

The planned report preserves the failed attempt and links the diagnostic rerun beside it. Compare the two logs for the same test and seed. If the test has a `known_issue`, its failure is still visible and counted separately. By default, the M1 draft gives the regression exit code 1 even when all failures are known. [Rerun policy](PLAN.md#running) · [Regression exit codes](PLAN.md#regression-exit-codes)

## Coverage goals

### Which coverage tells me whether the FIFO reached full?

Reaching full is a functional coverage goal for the verification item. In M3a the testbench can report it by name in the log. In M3b a simulator can record it in a covergroup bin. Function coverage tells you whether a function such as `write` was called. M3c reports RTL code coverage, for example whether a branch in the FIFO ran. [Coverage terms](GLOSSARY.md#functional-coverage) · [The three kinds in the plan](PLAN.md#three-kinds-of-coverage)

### Does a hit count if it came from a failing test?

Only passing runs contribute hits toward the goal. In the FIFO example, only the failing seed reaches `wrap`. Its log keeps that evidence for diagnosis, and the merged result shows zero hits for `wrap`. From M3, if every selected run passes but a required goal is missed or unmeasured, the item fails with reason `coverage_goal_unmet`. [Worked example](PLAN.md#how-coverage-is-counted) · [Item verdicts](PLAN.md#judging)

### Why does a coverage point show “not measured” instead of 0%?

Zero hits means the point was measured and no contributing run reached it. “Not measured” means the required measurement was unavailable. An approved exclusion is a third case: it changes the denominator and carries a reason. The planned report shows these states separately so the reviewer can decide whether to add stimulus, obtain a measurement or inspect an exclusion. [Counting and exclusions](PLAN.md#how-coverage-is-counted)

## CI and cluster execution

### Will GitLab create a job for every seed? Where does Slurm fit?

The proposal starts one whole regression in a GitLab CI job. GitLab Runner starts the command and GitLab keeps the JUnit report and artifacts. On one machine, the tool’s job pool schedules the builds and attempts. Slurm was selected for cluster runs on Linux in M5. Its backend and acceptance criteria will be designed after M4. In both cases the regression tool owns the attempt numbers and verdicts. [GitLab and cluster schedulers](notes/local-gitlab-ci-proposal.md#gitlab-and-cluster-schedulers) · [M5 decision](notes/m5-workload-manager-proposal.md#decision)

### Does `-j 4` always mean four tests run at once?

It gives the planned local pool four CPU slots. With `cpus = 2` per test, at most two such tests can run together when no build is using a slot. Slurm’s array cap counts jobs. The M5 proposal would request two cores per array element and cap that group at two running elements to preserve the same budget. [CPU budget](GLOSSARY.md#cpu-budget) · [Proposed Slurm mapping](notes/m5-workload-manager-proposal.md#mapping-the-local-plan-to-slurm)

### Where will CI run the regression, and how will I find an earlier result?

The approved local CI proposal keeps GitHub as the source of record. L1 will run unit tests and lint on Linux and macOS. L2 will run the acceptance regression on the Linux GitLab Runner. To find an earlier result, use the commit SHA and GitLab pipeline ID, then open the JUnit report or download the job artifacts for `results.jsonl` and logs. Runs needed for M4 history must be archived before artifacts expire. [Local CI milestones](PLAN.md#milestones) · [Retention policy](PLAN.md#local-gitlab-ci)
