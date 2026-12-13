# FAQ

[日本語](FAQ.ja.md) · [Project README](../README.md) · [Glossary](GLOSSARY.md) · [Design plan](PLAN.md)

[Getting started](#getting-started) · [Plan files and workbooks](#plan-files-and-workbooks) · [Runs and verdicts](#runs-and-verdicts) · [Coverage goals](#coverage-goals) · [CI and cluster execution](#ci-and-cluster-execution)

## Getting started

### What can I run today?

You can generate a verification plan as an Excel workbook with Git, Python 3.11 or later and openpyxl. Follow the README example, then open `lsi-smoke.xlsx` and look for `local-fifo-depth3-width8` in the Test column to see its runner script and arguments. The same plan can be written as JSON or TOML with the Python standard library alone. Running the plan is proposed for M1 and writing an Excel report for M2. [Generate an example plan](../README.md#generate-an-example-plan)

### Why does the example produce 166 tests from 139 examples?

At the pinned revision `2a9aa2f`, the generator selects 139 simulation examples and writes one test for each parameter combination. For `local-fifo`, three depths and two widths yield six tests. The count of 166 describes what the plan contains. [Examples and parameters](../README.md#generate-an-example-plan)

### Will my team need Excel or openpyxl?

The runner will need openpyxl from M1a, the first part of M1, because a team's plan is expected to be an Excel workbook; it is a required dependency of the runner. Excel itself is not needed to run a plan, as the runner reads the `.xlsx` file. A mapping will identify the sheet, header row and columns of an existing workbook. CSV, TOML and JSON plans are read into the same plan, so a team that does not use Excel can write its plan in TOML alone. Today the example generator already writes a workbook with openpyxl, and JSON or TOML with the standard library alone. [Plan formats and workbook layout](PLAN.md#verification-plan)

### Which kirimasim will the runner need?

The planned kirimasim adapter targets the latest main of kirimasim. It reads the result file of `--result=<file>` and passes `--fail-on-error`, which kirimasim added in P10 M1 on 2026-11-29. The 0.3.0 release of 2026-11-27 has neither, and the tool will not start tests on such a kirimasim. The project version on main is still 0.3.0, so tell builds apart by the commit that `kirimasim --version` prints. Plan generation needs no simulator. [kirimasim adapter](PLAN.md#judging) · [kirimasim phases](GLOSSARY.md#kirimasim-phases-and-terms)

### How can I generate a nightly plan and check which inputs it used?

After the README checkout step, run this command from the root of this repository. It writes a new TOML plan with seed 23.

```sh
python3 examples/lsi-verification-handbook/make_plan.py \
    --lsi ../lsi-regress-example --profile nightly --seed 23 --out lsi-nightly.toml
```

Open `lsi-nightly.toml`. Under `[plan.source]`, look for `profile = "nightly"` and `seed = 23`; there, `commit` identifies the corpus checkout and `registry_sha256` identifies the exact registry bytes. The commit field is empty for an exported directory without Git metadata. [Generator and source fields](../examples/lsi-verification-handbook/README.md)

### What if the script path in the generated plan is missing from this repository?

For the README example, look under `../lsi-regress-example`. A path such as `examples/local-fifo/run.py` is relative to that corpus checkout. The planned M1 run command takes `--root ../lsi-regress-example` when the plan file is saved here. [Plan root](GLOSSARY.md#plan-root) · [Corpus example](../examples/lsi-verification-handbook/README.md)

### Does it run on Windows?

Not at first. Ending a job means ending its whole process group, which is written for POSIX, and the runners of the acceptance corpus need POSIX too. Project regressions run on Linux; unit tests and lint run on Linux and macOS. [Where it runs](PLAN.md#where-it-runs)

### Can I use a commercial simulator?

Not through this repository. It keeps no adapter for a commercial simulator, and no output of one is ever committed here, in tests, examples or documents. The adapter interface will be public, so a team can write such an adapter in its own workspace. A local adapter is Python code that the tool loads, and it runs with your rights. [Principles](PLAN.md#principles) · [Out of scope](PLAN.md#out-of-scope)

### Is it safe to run a plan that someone else wrote?

Read it first. A plan is code: running it runs the commands it names, with your rights. The tool starts every command as a list of arguments without a shell, so the text of a cell is never interpreted by a shell, but the command itself can still do anything you can. [Principles](PLAN.md#principles)

### Where do we set what differs between machines?

In a configuration file, not in the plan and not in long command lines. The plan says what to verify and how to judge it. The configuration file says how this environment runs it: which command a simulator's name means, the backend, the default `-j`, the grace period, and where mappings and templates are. Arguments are for one run: the selection, `-j` and `--out`. A project commits one configuration file, and a person or a machine can override it with one that is not committed. The settings that a run used are written to `regression.json`. [Settings of an environment](PLAN.md#settings-of-an-environment)

### How is a test's settings file different from the configuration file?

A settings file belongs to one test. It is what the testbench reads, such as register settings, and the plan names it. The configuration file belongs to an environment. It says how the tool runs plans there, such as which command a simulator's name means. A settings file changes what a test does; the configuration file only says how and where it runs. [Settings files of a test](PLAN.md#settings-files-of-a-test) · [Settings of an environment](PLAN.md#settings-of-an-environment)

### How do I see which settings a run used?

`run --list` prints the settings in effect and the jobs without running anything, and every regression writes the settings to `regression.json`. Each setting is shown with the place it came from: an argument, the personal configuration file, the project's file or a documented default. [Settings of an environment](PLAN.md#settings-of-an-environment)

## Plan files and workbooks

### We do not use Excel. Can we write the plan in TOML only?

Yes. Write the plan in TOML by hand, in the form of the README example. The TOML file is then the plan itself, not a copy: edit it, review its diff in git like code, and keep comments in it, as nothing generates it again. Checking the plan with `plan validate`, the run and the outputs are the same as for a workbook. `plan export` to a TOML copy, `plan check` and `plan dump`, which keep a workbook and its copy in step, are not needed. openpyxl is still installed with the runner, and from M2 it writes an Excel report for a TOML plan too. A team that moves to Excel later can make its workbook with `plan export --xlsx`. [A plan without Excel](PLAN.md#a-plan-without-excel) · [Plan example](../README.md#what-a-plan-looks-like)

### Can the headings of the workbook be in Japanese?

Yes. The generic layout names each column in English and in Japanese, and the planned reader takes either as the same column, so a plan can be written in either language. The example generator writes the Japanese headings with `--headings ja`. A workbook with a company's own headings is read through a mapping instead. [Excel layout](PLAN.md#excel-layout)

### How do we give a test its register settings?

Name the settings file in the plan, in a column of its own for each kind of file, with a path relative to the plan's root. The plan also says how the file reaches the test: in an argument such as `+REGFILE=<path>`, or as a copy under a fixed name in the run's directory. The planned tool checks that the file exists before the test starts and records its SHA-256 with each attempt, so that a changed file is not taken for the same test. A value such as a mode number goes in a column of its own as a parameter, passed by a rule such as `+{name}={value}`. [Settings files of a test](PLAN.md#settings-files-of-a-test)

### How does the testbench receive what the workbook names?

As arguments, when the plan sets `param_arg` and `input_arg`. The planned tool turns each parameter column into an argument such as `+MODE=3` and each settings-file column into one such as `+REGFILE=<path>`, with an absolute path. The testbench reads them with `$value$plusargs` and stops when one is missing, so that a test never passes on a value that it was not given.

```systemverilog
string regfile;
int    mode;
initial begin
  if (!$value$plusargs("REGFILE=%s", regfile)) $fatal(1, "REGFILE is not given");
  if (!$value$plusargs("MODE=%d", mode))       $fatal(1, "MODE is not given");
  $readmemh(regfile, reg_init);
end
```

A testbench that reads a fixed file name needs no change: see the next question. [How the testbench receives them](PLAN.md#how-the-testbench-receives-them)

### Our testbench reads a fixed file name. How does each test get its own file?

Set `input_copy` for that kind of file, for example `input_copy = { REGFILE = "setting.hex" }`. Before each run, the planned tool places a copy of the test's own file in the run's directory under that name, where the testbench looks for it. The file that the plan names is not changed. Each run has a directory of its own, so tests that run at the same time do not take each other's file. [Settings files of a test](PLAN.md#settings-files-of-a-test)

### What if a settings file changes between two regressions?

Each attempt records the SHA-256 of the settings files it used. Two runs of one test and seed are the same experiment only when the plan, the design fingerprint, the simulator version and the content of these files are all the same. So a different result after a file changed is a new experiment, and is not reported as one seed giving two results. [Judging](PLAN.md#judging)

### Why is our CSV plan rejected with an encoding error?

The planned reader reads CSV as UTF-8, with or without a byte-order mark, which is what Excel's "CSV UTF-8" writes. Excel's plain "CSV" writes the system's own encoding, Shift_JIS on a Japanese Windows. The tool does not guess: it reports the error and names the option for another encoding. A CSV plan has one file per sheet: `plan.csv`, with `builds.csv` and `defaults.csv` when they are needed. These Excel behaviors are not confirmed yet. [Excel layout](PLAN.md#excel-layout)

### Why is a cell such as `1-3` an error?

Excel turns text such as `1-3` into a date as it is typed, so the planned reader rejects every date or time cell instead of guessing what was meant. A formula is read as the value that Excel stored when it last saved; a formula without a stored value is an error. Hidden rows and sheets are read like any others, and full-width digits are reported, not converted. That Excel turns `1-3` into a date is not confirmed yet. [How cells are read](PLAN.md#excel-layout)

### Our plan is an Excel workbook. Which file should we edit when a test changes?

In the M1d design, edit the workbook and regenerate the TOML copy. Commit both files together. Review the TOML diff to see which test or pass rule changed. The proposed `plan check` command detects when the two files disagree. [Versioning an Excel plan](PLAN.md#keeping-an-excel-plan-under-version-control)

### Why does `git diff` stop on our workbook?

If git's text conversion command fails, `git diff` stops with `fatal: unable to read files to diff` and shows nothing (checked with git 2.43.0). So point the pattern in `.gitattributes` only at plan workbooks, such as `plans/*.xlsx`, and not at report workbooks or templates. Git also gives the command a temporary copy in another directory, so name the mapping with `plan dump --map <file>` or keep it in the workbook. GitHub does not use a local text conversion; review the TOML copy there. [Keeping an Excel plan under version control](PLAN.md#keeping-an-excel-plan-under-version-control)

### Our workbook is broken. Can we get it back from the TOML?

First restore it from git. The workbook and its TOML copy are committed together, so `git checkout <commit> -- plan.xlsx` brings back a committed version with its formatting, and a workbook that cannot be read fails `plan check` before it is merged. If git cannot help, the planned `plan export plan.toml --xlsx plan.xlsx` (M1d) writes a workbook in the generic layout from the TOML copy. The items, tests, builds, defaults, pass rules, seeds and notes come back; formatting, comments, other sheets and a company's own layout do not. The new workbook is then the master, and the TOML is generated again from it. [Keeping an Excel plan under version control](PLAN.md#keeping-an-excel-plan-under-version-control)

## Runs and verdicts

### If two seeds pass and one times out, what happens to the item?

Under the proposed rules, the item times out. Each selected run keeps its own verdict. If several kinds of unsuccessful outcome occur, the item takes the first applicable verdict in the sequence fail → error → timeout → not run. An item with no selected tests is marked not run. [FIFO verdict example](PLAN.md#judging)

### Where will I find the evidence for a failed seed?

Look up the test and seed in the proposed `results.jsonl`. The record gives the command, first error and attempt directory. For example, `runs/fifo_order/2/attempt-1/` holds the first attempt for seed 2. Repeating it with the same seed creates `attempt-2/`, so both logs remain available for comparison. [Result files](PLAN.md#outputs-of-a-regression) · [Run and attempt](GLOSSARY.md#run-attempt)

### Why can a job time out while its current command still has time left?

`timeout` covers the whole job, including probes, compilation and simulation. `command_timeout` gives the runner a limit for each command. If simulation starts 35 seconds into a 60-second job, shutdown starts at second 60 even if the simulation has a 30-second allowance of its own. [Timeout diagram](PLAN.md#job-and-command-time-limits)

### The script exited with code 0. Why would the test still fail?

In M1, the tool checks the exit code, the log and the runner script’s JUnit file. These examples assume code 0 is allowed, the script finished in time and all other checks passed.

| Evidence from the attempt | Planned verdict |
| --- | --- |
| JUnit lists at least one case and every case passed. | Pass |
| A JUnit case contains `<failure>` or `<error>`. | Fail |
| A JUnit case was skipped. | Fail by default. The plan can allow skips with `junit_skipped = "allow"`. |
| The expected JUnit file is missing or unreadable. | Error |
| JUnit passed, but the log lacks a required pattern or contains a forbidden one. | Fail |

[Runner-script checks](PLAN.md#tests-that-are-runner-scripts) · [Pass rules](PLAN.md#judging) · [How a run gets its verdict](images/verdict-flow.svg)

### How do I reproduce the same seeds at a different parallelism?

For an ordinary planned run, `seeds = [4, 9]` runs seeds 4 and 9. With `defaults.first_seed = 10`, a count of `seeds = 3` runs 10, 11 and 12. In exploration mode, retain the master seed as well as the plan, design fingerprint and simulator version. Individual seeds are derived from the master, test name and seed index, so both runs use the same seeds in rounds they both reach. A wall-clock limit can change how many rounds fit. To repeat the exact tests and seeds from a timed run, use the seeds in its saved results. [Seed rules](PLAN.md#seeds) · [Random verification](PLAN.md#random-verification)

### A waveform rerun passed. What happens to the original failure?

The planned report preserves the failed attempt and links the diagnostic rerun beside it. Compare the two logs for the same test and seed. If the test has a `known_issue`, its failure is still visible and counted separately. By default, the M1 draft gives the regression exit code 1 even when all failures are known. [Rerun policy](PLAN.md#running) · [Regression exit codes](PLAN.md#regression-exit-codes)

### How do we run UVM tests?

Write one build for the testbench and one row for each UVM test, with the test's name in a parameter column `UVM_TESTNAME`. UVM ends a simulation with `$finish` also after an error, so the exit code cannot tell a pass from a fail. In the plan's defaults, forbid the message lines of `UVM_ERROR` and `UVM_FATAL` and require the line `--- UVM Report Summary ---`. The place of the UVM library is a named path in the configuration file, which the plan writes as `{uvm_home}`. kirimasim plans UVM in P5 and P7, and Icarus Verilog does not run it. Until an adapter does, a UVM test runs as a runner-script test, as the UVM examples of the corpus do with Verilator. Eight of them are run as an additional check after M1e. [UVM tests](PLAN.md#uvm-tests) · [The additional check](PLAN.md#an-additional-check-with-uvm)

### Can the tool run analog simulations with SPICE?

Yes, as runner-script tests. No adapter runs SPICE, and kirimasim does not simulate analog circuits. A script runs the simulator, such as ngspice, compares the measured values with their expected ranges, and writes an exit code and a JUnit file; the tool judges these as for any runner script. A corner is a test with its own parameters, the netlist and model cards are settings files whose SHA-256 is recorded, a Monte Carlo seed goes through `seed_arg`, and `timeout` ends an analysis that never ends. The tool does not judge or report the measured values itself, does not count coverage of analog circuits, and does not promise to open their waveforms. Measured values in the report, and rules that judge a value against a range or a tolerance, were approved on 2026-12-01 to be proposed for a later milestone. The corpus has seven examples that run ngspice, and `make_plan.py --examples spice` writes their plan. [Analog simulations with SPICE](PLAN.md#analog-simulations-with-spice)

### Can a regression include formal verification?

Yes, as runner-script tests, from M8. The tool proves nothing itself: a runner script runs an open-source formal tool, such as SBY for properties, and writes a manifest of its checks with their statuses, depths and traces. The test declares `formal`, and rules name the statuses that each check must reach. A bounded check passes a rule only with a least depth, and UNKNOWN, a timeout or a missing trace never passes. The report's sheet `Formal` lists the checks beside the simulation tests of the same item. `make_plan.py --examples formal` writes the plan of the corpus's formal examples. [Formal verification](PLAN.md#formal-verification)

### How do I run only part of the plan?

Choose tests with `--item`, `--test`, `--tag` or `--priority`. The tests that are not selected stay in the results as not run, with the reason "not selected", and the summary says at its top that the regression was partial, even when every selected test passes. `run --list` prints the jobs and their commands without running anything. [Running](PLAN.md#running)

### What happens when I press Ctrl-C?

The planned tool stops launching jobs and sends each running simulator its graceful stop signal once: SIGINT for kirimasim, which then writes its result file and exits with code 130 if its simulation has started; while it compiles, it ends at once with no result file. After the grace period it kills what is left of each job, and releases a job's slots only when no process of it can still run. The results so far are written and marked incomplete, and the regression exits with code 130. [Running](PLAN.md#running) · [Regression exit codes](PLAN.md#regression-exit-codes) · [How a job is ended](images/job-shutdown.svg)

### Why do tests time out only at a higher `-j`?

Time limits are wall-clock limits, so they depend on the load of the machine. A limit close to a test's usual time can expire when more jobs run at once. `plan validate` cannot see this; the report gives each run's time so that it can be seen. Set limits well above the measured times, as the acceptance runs do. [Running](PLAN.md#running) · [Risks](PLAN.md#risks-and-open-questions)

### How do I pass a seed to a simulator or script without a `--seed` option?

Set `seed_arg` to the argument that carries it, for example `seed_arg = "+seed={seed}"`, and have the testbench read that plusarg. Runner scripts use `seed_arg` too. kirimasim takes `--seed=<n>`, and its adapter passes that itself. [Seeds](PLAN.md#seeds)

### Why does a forbid pattern of `UVM_FATAL` fail every UVM test?

The summary that UVM prints at the end has the lines `UVM_ERROR :    0` and `UVM_FATAL :    0`, and patterns are searched in each line of the log. Use `^UVM_ERROR(?! :)` and `^UVM_FATAL(?! :)`, which find the messages and leave the summary lines out. Patterns are regular expressions of Python's `re`, so `^` is the start of a line. [Judging](PLAN.md#judging)

### What happens to the tests of a build that fails?

The build is reported once, with its first error. The tests that need it are not run, with the reason "build failed", and the other tests still run. A test whose simulator or script command cannot be found is recorded as error without being started. [Running](PLAN.md#running)

### Will the tool rerun a failing test until it passes?

No. A pass after reruns would hide a test that does not give the same result twice, so this is out of scope. A diagnostic rerun with waveforms is recorded beside the first failure, which stays in the results and the report. [Out of scope](PLAN.md#out-of-scope) · [What is counted as a pass](PLAN.md#what-is-counted-as-a-pass-and-what-is-not)

### Does a regression overwrite an earlier one?

No. `--out` must name a directory that does not exist yet. Each attempt has its own directory under `runs/`, and `results.jsonl` gains a line as each run ends, so an interrupted regression still leaves a file that can be read. [Outputs of a regression](PLAN.md#outputs-of-a-regression)

### Is there a GUI to watch a regression?

Not a dedicated one. While a regression runs, the planned tool prints its progress in the terminal (M1b): the runs finished, the count of each class and the jobs running, and each new failure as one line with its test, seed and attempt directory. CI logs keep these lines. After the run, the Excel report (M2), `summary.md` and the JUnit view of GitLab (L2) show the results. A static HTML report, opened in a browser without a server, is a candidate for a later proposal; a web server or dashboard is out of scope. [Running](PLAN.md#running) · [Report](PLAN.md#report)

## Coverage goals

### Which coverage tells me whether the FIFO reached full?

Reaching full is a functional coverage goal for the verification item. In M3a the testbench can report it by name in the log. In M3b a simulator can record it in a covergroup bin. Function coverage tells you whether a function such as `write` was called. M3c reports RTL code coverage, for example whether a branch in the FIFO ran. [Coverage terms](GLOSSARY.md#functional-coverage) · [The three kinds in the plan](PLAN.md#three-kinds-of-coverage)

### Does a hit count if it came from a failing test?

Only passing runs contribute hits toward the goal. In the FIFO example, only the failing seed reaches `wrap`. Its log keeps that evidence for diagnosis, and the merged result shows zero hits for `wrap`. From M3, if every selected run passes but a required goal is missed or unmeasured, the item fails with reason `coverage_goal_unmet`. [Worked example](PLAN.md#how-coverage-is-counted) · [Item verdicts](PLAN.md#judging)

### Why does a coverage point show “not measured” instead of 0%?

Zero hits means the point was measured and no contributing run reached it. “Not measured” means the required measurement was unavailable. An approved exclusion is a third case: it changes the denominator and carries a reason. The planned report shows these states separately so the reviewer can decide whether to add stimulus, obtain a measurement or inspect an exclusion. [Counting and exclusions](PLAN.md#how-coverage-is-counted)

### Can line, branch and functional coverage be added into one percentage?

No. Each kind has its own denominator, so one total shows neither as complete. The report has one sheet per kind and names the simulator and its version beside every number. Numbers from two simulators are not compared either. [How coverage is counted](PLAN.md#how-coverage-is-counted)

### How do I exclude a point that cannot be reached?

Write the exclusion in the plan, with its reason, its evidence and the person who approved it, so that it is reviewed in git like any other change. "Not reached yet" is not a reason. The report gives every number before and after the exclusions. The tool applies the exclusions; kirimasim is asked not to exclude anything itself. Showing that a point cannot be reached is up to you: the corpus's `local-coverage-unreachable` does it with formal tools. [How coverage is counted](PLAN.md#how-coverage-is-counted)

### Can kirimasim measure code coverage?

Not yet. kirimasim proposed code coverage of the design as P12 on 2026-11-30; it is not approved, apart from its place in the order. Until it is done, M3c measures it through the Verilator adapter, and a code coverage goal run on kirimasim is "not measured". [What this tool asks of it](PLAN.md#what-this-tool-asks-of-a-code-coverage-in-kirimasim)

### When does seed exploration stop?

From M4, exploring seeds run in rounds. When a round has ended, the tool merges the coverage of its passing runs, and starts another round only while goals are open and the plan's budget of rounds, seeds or time is not used up. If the budget runs out with goals still open, the item does not pass. The numbers of seeds and hours are reported as measures of exploration, not as criteria of completion. [Random verification](PLAN.md#random-verification)

### Will the tool drop tests that add no coverage?

No. From M4 it ranks the passing runs by the goals and points that only they reach, and gives the smallest set of runs it finds that keeps the merged coverage, as advice for a short regression. It never takes a test or a seed out of the plan: a run that adds no coverage can still be the one that finds a fault. [Random verification](PLAN.md#random-verification)

### Why did coverage checks fail after the simulator was updated?

The form of a simulator's coverage file can change between versions, while the counts stay right. Two UVM examples of the corpus fail with Verilator 5.054 and pass with 5.052 for this reason: 5.054 writes the name of a covergroup's bin under another key and with another name. So the planned adapters read a coverage file only of the versions they were checked with, and give "not measured" for another version, with the version in the report. Results are compared only between runs of the same simulator version. [How coverage is counted](PLAN.md#how-coverage-is-counted) · [The additional check with UVM](PLAN.md#an-additional-check-with-uvm)

## CI and cluster execution

### Will GitLab create a job for every seed? Where does Slurm fit?

The approved design starts one whole regression in a GitLab CI job. GitLab Runner starts the command and GitLab keeps the JUnit report and artifacts. On one machine, the tool’s job pool schedules the builds and attempts. Slurm was selected for cluster runs on Linux in M5. Its backend and acceptance criteria will be designed after M4. In both cases the regression tool owns the attempt numbers and verdicts. [GitLab and cluster schedulers](notes/local-gitlab-ci-proposal.md#gitlab-and-cluster-schedulers) · [M5 decision](notes/m5-workload-manager-proposal.md#decision)

### Does `-j 4` always mean four tests run at once?

It gives the planned local pool four CPU slots. With `cpus = 2` per test, at most two such tests can run together when no build is using a slot. Slurm’s array cap counts jobs. The M5 proposal would request two cores per array element and cap that group at two running elements to preserve the same budget. [CPU budget](GLOSSARY.md#cpu-budget) · [Proposed Slurm mapping](notes/m5-workload-manager-proposal.md#mapping-the-local-plan-to-slurm)

### Where will CI run the regression, and how will I find an earlier result?

The approved local CI proposal keeps GitHub as the source of record. L1 will run unit tests and lint on Linux and macOS. L2 will run the acceptance regression on the Linux GitLab Runner. To find an earlier result, use the commit SHA and GitLab pipeline ID, then open the JUnit report or download the job artifacts for `results.jsonl` and logs. Runs needed for M4 history must be archived before artifacts expire. [Local CI milestones](PLAN.md#milestones) · [Retention policy](PLAN.md#local-gitlab-ci)

### What happens when a GitLab Runner is offline?

Record the SHA and the attempt of each job that waits or was cut off, and run the same SHA again on the matching OS when its Runner is back. The record of the interrupted attempt stays. If GitHub and GitLab give different results for one SHA, match the OS, tools, seeds and limits and rerun; L2 acceptance stays open until the difference is explained. [Local GitLab CI](PLAN.md#local-gitlab-ci)

### Can the regression status go into our shared Excel?

Yes, as a report. From M2 the tool writes the report of each regression, a copy of the plan's workbook with result columns, and CI places it in the shared folder, as a file for each regression and as the latest one. Each report names its commit, CI run and plan digest. The plan's own workbook is never written to. Updating a shared status workbook in place is proposed only if the report files are not enough. [Report](PLAN.md#report)
