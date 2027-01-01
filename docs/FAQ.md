# FAQ

[Project README](../README.md) · [Glossary](GLOSSARY.md) · [Design plan](PLAN.md) · [日本語](FAQ.ja.md)

Before using a result as evidence, check the conditions in [open-source tools and approved uses](OPEN_SOURCE_TOOLS.md).

[Getting started](#getting-started) · [Walking through the first regression](#walking-through-the-first-regression) · [Plan files and workbooks](#plan-files-and-workbooks) · [Runs and verdicts](#runs-and-verdicts) · [Investigating saved results](#investigating-saved-results) · [Coverage goals](#coverage-goals) · [CI and cluster execution](#ci-and-cluster-execution)

[Why the example fails](#first-run) · [Repeat the failures](#repeat-failures) · [Find the log](#evidence-files) · [Read a diff](#compare-selections) · [CI exit codes](#ci-status)

## Getting started

### What can I run today?

Everything that the README describes. Check a plan, run it on one machine or on a Slurm cluster, write the Excel report, compare two regressions, group failures, open a waveform and search for the first failing commit. "Try it" in the README needs only Python and takes a few minutes. Pin `v0.1.0` for the first release. [Limits of 0.1.0](../README.md#limits-of-010) · [Try it](../README.md#try-it) · [Commands](../README.md#commands)

### How do I use it with kirimasim-uvm-template?

Run `python3 scripts/dv.py regress` in the template. It starts this tool with the item table of the project, and writes one regression for the simulations and, with `--evidence` and `--formal`, two more. For all stages on the development branch, run `kirimasim-regress triage --parts work/regress/first`. Give `diff` the matching child directories. [UVM guide](UVM_TEMPLATE.md)

### Why does the example produce 166 tests from 139 examples?

At the pinned revision `2a9aa2f`, the generator selects 139 simulation examples and writes one test for each parameter combination. For `local-fifo`, three depths and two widths yield six tests. The count of 166 describes what the plan contains. [Examples and parameters](../README.md#generate-an-example-plan)

### Does my team need Excel or openpyxl?

openpyxl is always needed, and `pip` installs it with the tool. Excel itself is not needed to run a plan, as the tool reads the `.xlsx` file. A workbook in a layout of your own is read through a mapping, which names the sheet, the header row and the columns. CSV, TOML and JSON plans are read into the same plan, so a team that does not use Excel can write its plan in TOML alone. [Plan formats and workbook layout](PLAN.md#verification-plan)

### Which kirimasim does the tool need?

Use the release 0.7.1 (`e7a1e0c8`), with which the review of 2026-12-24 tried the adapter. The adapter reads the result file of `--result=<file>` and passes `--fail-on-error`. Before a regression it checks that kirimasim accepts both, and does not start tests on one that does not, such as 0.3.0. Development builds print the same version as the last release, so tell builds apart by the commit that `kirimasim --version` prints. Generating or checking a plan needs no simulator. [kirimasim adapter](PLAN.md#judging) · [kirimasim phases](GLOSSARY.md#kirimasim-phases-and-terms)

### How can I generate a nightly plan and check which inputs it used?

After the README checkout step, run this command from the root of this repository. It writes a new TOML plan with seed 23.

```sh
python3 examples/lsi-verification-handbook/make_plan.py \
    --lsi ../lsi-regress-example --profile nightly --seed 23 --out lsi-nightly.toml
```

Open `lsi-nightly.toml`. Under `[plan.source]`, look for `profile = "nightly"` and `seed = 23`; there, `commit` identifies the corpus checkout and `registry_sha256` identifies the exact registry bytes. The commit field is empty for an exported directory without Git metadata. [Generator and source fields](../examples/lsi-verification-handbook/README.md)

### What if the script path in the generated plan is missing from this repository?

For the README example, look under `../lsi-regress-example`. A path such as `examples/local-fifo/run.py` is relative to that corpus checkout. Give `run` the option `--root ../lsi-regress-example` when the plan file is saved here. [Plan root](GLOSSARY.md#plan-root) · [Corpus example](../examples/lsi-verification-handbook/README.md)

### Does it run on Windows?

Not on Windows itself. It runs in WSL2, where the regressions of kirimasim-uvm-template pass too. Ending a job means ending its whole process group, which is written for POSIX, and the runners of the acceptance corpus need POSIX as well. [Where it runs](PLAN.md#where-it-runs)

### Can I use a commercial simulator?

This project prohibits using a commercial simulator and accepts no output from one. [Policy](../AI_POLICY.md) · [Principles](PLAN.md#principles)

### How do I connect a tool from my project?

Use `script` in `[[item.test]]`. Declare the seed argument and the rule for a pass. In the [example](../examples/runner-script/README.md), seed 7 passes and seed 8 fails. Each attempt has its own log.

A `[[build]]` selects `icarus` or `kirimasim` with `simulator`. You can set the executable of either with `command`. Adding an unknown name gives `no adapter` at run time. [Runner contract](PLAN.md#tests-that-are-runner-scripts)

### Is it safe to run a plan that someone else wrote?

Read it first. A plan is code: running it runs the commands it names, with your rights. The tool starts every command as a list of arguments without a shell, so the text of a cell is never interpreted by a shell, but the command itself can still do anything you can. [Principles](PLAN.md#principles)

### Where do we set what differs between machines?

In a configuration file, not in the plan and not in long command lines. The plan says what to verify and how to judge it. The configuration file says how this environment runs it: which command a simulator's name means, the backend, the default `-j`, the grace period, and where mappings and templates are. Arguments are for one run: the selection, `-j` and `--out`. A project commits one configuration file, and a person or a machine can override it with one that is not committed. The settings that a run used are written to `regression.json`. [Settings of an environment](PLAN.md#settings-of-an-environment)

### How is a test's settings file different from the configuration file?

A settings file belongs to one test. It is what the testbench reads, such as register settings, and the plan names it. The configuration file belongs to an environment. It says how the tool runs plans there, such as which command a simulator's name means. A settings file changes what a test does; the configuration file only says how and where it runs. [Settings files of a test](PLAN.md#settings-files-of-a-test) · [Settings of an environment](PLAN.md#settings-of-an-environment)

### How do I see which settings a run used?

`run --list` prints the settings in effect and the jobs without running anything, and every regression writes the settings to `regression.json`. Each setting is shown with the place it came from: an argument, the personal configuration file, the project's file or a documented default. [Settings of an environment](PLAN.md#settings-of-an-environment)

## Walking through the first regression

### How do I tell which version I am running?

Activate the environment you used for [Try it](../README.md#try-it). Run `kirimasim-regress --version` in the shell that will run the tests. The first release prints `kirimasim-regress 0.1.0`, followed by the Python and openpyxl versions. To reproduce the release, use the tag `v0.1.0`. A version ending in `.dev0` identifies a development build. Record its commit as well.

### How can I preview the six runs?

In the directory with `plan.toml` and `check.py`, run the following two commands.

```sh
kirimasim-regress plan validate plan.toml
kirimasim-regress run plan.toml --list
```

The first command checks the plan. The second shows the settings and the commands for the selected tests. Look for six different seed arguments and check the path to the script. If the script is missing, check the [plan root](GLOSSARY.md#plan-root). A plan can pass validation even when a test will fail at run time.

<a id="first-run"></a>

### Why does the example exit with 1 after validation passed?

Validation checks the plan. The test checks whether the sum fits in eight bits. In the log for seed 2, compare the sum with 255, the largest value that fits. Seeds 2, 5 and 6 exceed that limit.

From the directory with `plan.toml`, run the commands one at a time. If you already have `out/first`, start at the second line.

```sh
kirimasim-regress run plan.toml --out out/first
kirimasim-regress triage out/first
```

`run` returns [exit code](GLOSSARY.md#regression-exit) `1`. Open `out/first/summary.md` to find all three failures. The [file guide](#evidence-files) shows where to look up a seed. `triage` groups the messages because only the numbers differ. The example shows six runs, three failures and [one group](GLOSSARY.md#counting-example).

<a id="repeat-failures"></a>

### How do I repeat just those three failures?

Run these commands from the directory that holds `check.py`. Choose an output directory that does not exist yet. The first command lists the selected seeds. The second runs them.

```sh
kirimasim-regress run --rerun out/first --root . --list
kirimasim-regress run --rerun out/first --root . --out out/again
```

The replay reads `out/first/plan.json` and selects the seeds that failed. The script path is relative to the [plan root](GLOSSARY.md#plan-root), so `--root .` points to the current directory. Expect exit code `1` again with the example unchanged. Check `out/again/summary.md` for seeds 2, 5 and 6. [Compare the selections](#compare-selections) · [Replay and diagnostic rerun](GLOSSARY.md#replay)

## Plan files and workbooks

### We do not use Excel. Can we write the plan in TOML only?

Yes. Write the plan in TOML by hand, in the form of the README example. The TOML file is then the plan itself, not a copy: edit it, review its diff in git like code, and keep comments in it, as nothing generates it again. Checking the plan with `plan validate`, the run and the outputs are the same as for a workbook. `plan export` to a TOML copy, `plan check` and `plan dump`, which keep a workbook and its copy in step, are not needed. `report` writes an Excel report for a TOML plan too. A team that moves to Excel later can make its workbook with `plan export --xlsx`. [A plan without Excel](PLAN.md#a-plan-without-excel) · [Plan example](../README.md#what-a-plan-looks-like)

### Why did the workbook export stop at an empty list of arguments?

A blank cell inherits the default. Suppose `[defaults]` sets `wave_arg = ["--waves"]` and one test sets `wave_arg = []`. That test clears the argument. A blank cell in the exported workbook would put `--waves` back on the second attempt. The same applies to `args` on the first attempt.

Move the default to the tests that need it and omit the field on the others. If the plan must keep the empty override, keep the TOML or use `plan export <plan> --json`. The generic workbook export checks both languages before replacing the destination.

### Can the headings of the workbook be in Japanese?

Yes. The generic layout names each column in English and in Japanese, and the tool takes either as the same column, so a plan can be written in either language. The example generator writes the Japanese headings with `--headings ja`. A workbook with a company's own headings is read through a mapping instead. [Excel layout](PLAN.md#excel-layout)

### How do we give a test its register settings?

Name the settings file in the plan, in a column of its own for each kind of file, with a path relative to the plan's root. The plan also says how the file reaches the test: in an argument such as `+REGFILE=<path>`, or as a copy under a fixed name in the run's directory. The tool checks that the file exists before the test starts and records its SHA-256 with each attempt, so that a changed file is not taken for the same test. A value such as a mode number goes in a column of its own as a parameter, passed by a rule such as `+{name}={value}`. [Settings files of a test](PLAN.md#settings-files-of-a-test)

### How does the testbench receive what the workbook names?

As arguments, when the plan sets `param_arg` and `input_arg`. The tool turns each parameter column into an argument such as `+MODE=3` and each settings-file column into one such as `+REGFILE=<path>`, with an absolute path. The testbench reads them with `$value$plusargs` and stops when one is missing, so that a test never passes on a value that it was not given.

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

Set `input_copy` for that kind of file, for example `input_copy = { REGFILE = "setting.hex" }`. Before each run, the tool places a copy of the test's own file in the run's directory under that name, where the testbench looks for it. The file that the plan names is not changed. Each run has a directory of its own, so tests that run at the same time do not take each other's file. [Settings files of a test](PLAN.md#settings-files-of-a-test)

### What if a settings file changes between two regressions?

Each attempt records the SHA-256 of the settings files it used. Two runs of one test and seed are the same experiment only when the plan, the design fingerprint, the simulator version and the content of these files are all the same. So a different result after a file changed is a new experiment, and is not reported as one seed giving two results. [Judging](PLAN.md#judging)

### Why is our CSV plan rejected with an encoding error?

The tool reads CSV as UTF-8, with or without a byte-order mark, which is what Excel's "CSV UTF-8" writes. Excel's plain "CSV" writes the system's own encoding, Shift_JIS on a Japanese Windows. The tool does not guess: it reports the error and names the option for another encoding. A CSV plan has one file per sheet: `plan.csv`, with `builds.csv` and `defaults.csv` when they are needed. These Excel behaviors are not confirmed yet. [Excel layout](PLAN.md#excel-layout)

### Why is a cell such as `1-3` an error?

Excel turns text such as `1-3` into a date as it is typed, so the tool rejects every date or time cell instead of guessing what was meant. A formula is read as the value that Excel stored when it last saved; a formula without a stored value is an error. Hidden rows and sheets are read like any others, and full-width digits are reported, not converted. That Excel turns `1-3` into a date is not confirmed yet. [How cells are read](PLAN.md#excel-layout)

### Our plan is an Excel workbook. Which file should we edit when a test changes?

Edit the workbook and generate the TOML copy again with `plan export`. Commit both files together. The diff of the TOML shows which test or pass rule changed. `plan check` finds out when the two files disagree. [Versioning an Excel plan](PLAN.md#keeping-an-excel-plan-under-version-control)

### Why does `git diff` stop on our workbook?

If git's text conversion command fails, `git diff` stops with `fatal: unable to read files to diff` and shows nothing (checked with git 2.43.0). So point the pattern in `.gitattributes` only at plan workbooks, such as `plans/*.xlsx`, and not at report workbooks or templates. Git also gives the command a temporary copy in another directory, so name the mapping with `plan dump --map <file>` or keep it in the workbook. GitHub does not use a local text conversion; review the TOML copy there. [Keeping an Excel plan under version control](PLAN.md#keeping-an-excel-plan-under-version-control)

### Our workbook is broken. Can we get it back from the TOML?

First restore it from git. The workbook and its TOML copy are committed together, so `git checkout <commit> -- plan.xlsx` brings back a committed version with its formatting, and a workbook that cannot be read fails `plan check` before it is merged. If git cannot help, `plan export plan.toml --xlsx plan.xlsx` writes a workbook in the generic layout from the TOML copy. The items, tests, builds, defaults, pass rules, seeds and notes come back; formatting, comments, other sheets and a company's own layout do not. The new workbook is then the master, and the TOML is generated again from it. [Keeping an Excel plan under version control](PLAN.md#keeping-an-excel-plan-under-version-control)

## Runs and verdicts

### If two seeds pass and one times out, what happens to the item?

The item times out. Each selected run keeps its own verdict. If several kinds of unsuccessful outcome occur, the item takes the first applicable verdict in the sequence fail → error → timeout → not run. An item of which no test was selected is marked not selected. [FIFO verdict example](PLAN.md#judging)

### Where will I find the evidence for a failed seed?

Look up the test and seed in `results.jsonl`. The record gives the command, first error and attempt directory. For example, `runs/fifo_order/2/attempt-1/` holds the first attempt for seed 2. Repeating it with the same seed creates `attempt-2/`, so both logs remain available for comparison. [Result files](PLAN.md#outputs-of-a-regression) · [Run and attempt](GLOSSARY.md#run-attempt)

### Why can a job time out while its current command still has time left?

`timeout` covers the whole job, including probes, compilation and simulation. `command_timeout` gives the runner a limit for each command. If simulation starts 35 seconds into a 60-second job, shutdown starts at second 60 even if the simulation has a 30-second allowance of its own. [Timeout diagram](PLAN.md#job-and-command-time-limits)

### The script exited with code 0. Why would the test still fail?

The tool checks the exit code, the log and the runner script’s JUnit file. These examples assume code 0 is allowed, the script finished in time and all other checks passed.

| Evidence from the attempt | Verdict |
| --- | --- |
| JUnit lists at least one case and every case passed. | Pass |
| A JUnit case contains `<failure>` or `<error>`. | Fail |
| A JUnit case was skipped. | Fail by default. The plan can allow skips with `junit_skipped = "allow"`. |
| The expected JUnit file is missing or unreadable. | Error |
| JUnit passed, but the log lacks a required pattern or contains a forbidden one. | Fail |

[Runner-script checks](PLAN.md#tests-that-are-runner-scripts) · [Pass rules](PLAN.md#judging) · [How a run gets its verdict](images/verdict-flow.svg)

### How do I reproduce the same seeds at a different parallelism?

In an ordinary run, `seeds = [4, 9]` runs seeds 4 and 9. With `defaults.first_seed = 10`, a count of `seeds = 3` runs 10, 11 and 12. In exploration mode, retain the master seed as well as the plan, design fingerprint and simulator version. Individual seeds are derived from the master, test name and seed index, so both runs use the same seeds in rounds they both reach. A wall-clock limit can change how many rounds fit. To repeat the exact tests and seeds from a timed run, use the seeds in its saved results. [Seed rules](PLAN.md#seeds) · [Random verification](PLAN.md#random-verification)

### A waveform rerun passed. What happens to the original failure?

The report preserves the failed attempt and links the diagnostic rerun beside it. Compare the two logs for the same test and seed. If the test has a `known_issue`, its failure is still visible and counted separately. By default the regression ends with exit code 1 even when all failures are known. `--allow-known` changes this. [Rerun policy](PLAN.md#running) · [Regression exit codes](PLAN.md#regression-exit-codes)

### How do we run UVM tests?

Write one build for the testbench and one row for each UVM test, with the test's name in a parameter column `UVM_TESTNAME`. UVM ends a simulation with `$finish` also after an error, so the exit code cannot tell a pass from a fail. In the plan's defaults, forbid the message lines of `UVM_ERROR` and `UVM_FATAL` and require the line `--- UVM Report Summary ---`. The place of the UVM library is a named path in the configuration file, which the plan writes as `{uvm_home}`. With kirimasim 0.7.1 such a test runs through the adapter, when the build has the option `--uvm-dpi` and compiles `{uvm_home}/src/uvm_pkg.sv` first. This was tried on 2026-12-24 with a small test and UVM 2020.3.1. Icarus Verilog does not run UVM. The adapter compiles for each run, so a larger environment builds once in a runner script, as kirimasim-uvm-template does. [UVM tests](PLAN.md#uvm-tests) · [The additional check](PLAN.md#an-additional-check-with-uvm)

### Can the tool run analog simulations with SPICE?

Yes, as runner-script tests. No adapter runs SPICE, and kirimasim does not simulate analog circuits. A script runs the simulator, such as ngspice, compares the measured values with their expected ranges, and writes an exit code and a JUnit file; the tool judges these as for any runner script. A corner is a test with its own parameters, the netlist and model cards are settings files whose SHA-256 is recorded, a Monte Carlo seed goes through `seed_arg`, and `timeout` ends an analysis that never ends. With `measurements`, the script leaves the measured values in a file, and the tool judges them against the limits of the plan and lists them in the report (M7). It does not count coverage of analog circuits, and does not promise to open their waveforms. The corpus has seven examples that run ngspice, and `make_plan.py --examples spice` writes their plan. [Analog simulations with SPICE](PLAN.md#analog-simulations-with-spice)

### Can a regression include formal verification?

Yes, as runner-script tests. The tool proves nothing itself: a runner script runs an open-source formal tool, such as SBY for properties, and writes a manifest of its checks with their statuses, depths and traces. The test declares `formal`, and rules name the statuses that each check must reach. A bounded check passes a rule only with a least depth, and UNKNOWN, a timeout or a missing trace never passes. The report's sheet `Formal` lists the checks beside the simulation tests of the same item. `make_plan.py --examples formal` writes the plan of the corpus's formal examples. [Formal verification](PLAN.md#formal-verification)

### How do I run only part of the plan?

Choose tests with `--item`, `--test`, `--tag` or `--priority`. The summary then says at its top that the regression is partial and how many tests were not selected, even when every selected test passes. The Excel report marks these tests as "not selected", and the summary an item with no selected test. `run --list` prints the jobs and their commands without running anything. [Running](PLAN.md#running)

### What happens when I press Ctrl-C?

The tool stops launching jobs and sends each running simulator its graceful stop signal once: SIGINT for kirimasim, which then writes its result file and exits with code 130 if its simulation has started; while it compiles, it ends at once with no result file. After the grace period it kills what is left of each job, and releases a job's slots only when no process of it can still run. The results so far are written and marked incomplete, and the regression exits with code 130. [Running](PLAN.md#running) · [Regression exit codes](PLAN.md#regression-exit-codes) · [How a job is ended](images/job-shutdown.svg)

### Why do tests time out only at a higher `-j`?

Time limits are wall-clock limits, so they depend on the load of the machine. A limit close to a test's usual time can expire when more jobs run at once. `plan validate` cannot see this; the report gives each run's time so that it can be seen. Set limits well above the measured times, as the acceptance runs do. [Running](PLAN.md#running) · [Risks](PLAN.md#risks-and-open-questions)

### How do I pass a seed to a simulator or script without a `--seed` option?

Set `seed_arg` to the argument that carries it, for example `seed_arg = "+seed={seed}"`, and have the testbench read that plusarg. Runner scripts use `seed_arg` too. kirimasim takes `--seed=<n>`, and its adapter passes that itself. [Seeds](PLAN.md#seeds)

### Why does a forbid pattern of `UVM_FATAL` fail every UVM test?

The summary that UVM prints at the end has the lines `UVM_ERROR :    0` and `UVM_FATAL :    0`, and patterns are searched in each line of the log. Use `^UVM_ERROR(?! :)` and `^UVM_FATAL(?! :)`, which find the messages and leave the summary lines out. Patterns are regular expressions of Python's `re`, so `^` is the start of a line. [Judging](PLAN.md#judging)

### What happens to the tests of a build that fails?

The build is recorded once, with its first error. When the sources are at fault, the tests that need the build are recorded as fail without being started, and `triage` counts the build alone. The other tests still run. A test whose simulator or script command cannot be found is recorded as error without being started. [Running](PLAN.md#running)

### Will the tool rerun a failing test until it passes?

No. A pass after reruns would hide a test that does not give the same result twice, so this is out of scope. A diagnostic rerun with waveforms is recorded beside the first failure, which stays in the results and the report. [Out of scope](PLAN.md#out-of-scope) · [What is counted as a pass](PLAN.md#what-is-counted-as-a-pass-and-what-is-not)

### How does `triage` decide that two UVM failures belong together?

It compares their first errors after numbers, times and paths have been replaced. The first error is that of the simulator when the result file `out/result.json` of kirimasim has one, such as a failed assertion with its scope. Otherwise it is the message in the JUnit file, without the name of the test. Data such as `3dbae4b1` or `32'hdead_beef` counts as a number. For messages of your own, add `signature_rules` to the plan. [Group the failures](UVM_TEMPLATE.md#group-the-failures)

### Does a regression overwrite an earlier one?

No. `--out` must name a directory that does not exist yet. Each attempt has its own directory under `runs/`, and `results.jsonl` gains a line as each run ends, so an interrupted regression still leaves a file that can be read. [Outputs of a regression](PLAN.md#outputs-of-a-regression)

### Do the summary and the report show my user name?

Not through the usual paths. `summary.md`, `junit.xml` and the Excel report write `{root}`, `{out}`, the names of the configuration and `~` in place of absolute paths. A path elsewhere, such as `/data/<name>/tools`, stays: give it a name under `[paths]` in the configuration. `results.jsonl`, `regression.json` and the logs keep the exact paths. To publish the whole directory, run the regression as a user without a personal name, such as that of CI. [Outputs of a regression](PLAN.md#outputs-of-a-regression)

### Can I paste a command of the report into a shell?

Not as it stands, because of the names. The exact command is in `results.jsonl`, but it writes into the saved regression and can replace its evidence. `kirimasim-regress run --rerun <earlier> --root <root> --test <test> --out <new directory>` repeats the failed seeds of a test in a new directory. [Command line](PLAN.md#command-line)

### Is there a GUI to watch a regression?

Not to watch one that runs. The tool prints its progress in the terminal: the runs finished, the count of each class and the jobs running, and each new failure as one line with its test, seed and attempt directory. CI logs keep these lines. After the run, the Excel report, `summary.md` and the JUnit view of GitLab show the results, and [kirimasim-vscode](https://github.com/kurochan001/kirimasim-vscode) lists the attempts in VS Code. `view` opens a waveform in Surfer. A web server or dashboard is out of scope. [Look at the results in VS Code](UVM_TEMPLATE.md#look-at-the-results-in-vs-code) · [Report](PLAN.md#report)

## Investigating saved results

<a id="evidence-files"></a>

### Which files should I open or keep?

Start in the directory passed to `run --out`. In the [README example](../README.md#try-it) it is `out/first`.

| Question | Start here | What to look for |
| --- | --- | --- |
| What failed? | `summary.md` | Counts, item verdicts and the list of failed runs |
| What did CI count? | `junit.xml` | Test cases and the totals for failures, errors and skips |
| What ran for seed 2? | `results.jsonl` | The test record with seed 2, its command and attempt directory |
| What did the script print? | `runs/sum_random/2/attempt-1/` | The log of this attempt |
| Which tests were selected? | `regression.json` | Selection, settings, versions and completion flags |
| What did the plan say at the time? | `plan.json` | The saved plan, including defaults and pass rules |

Keep the regression directory together, including logs and coverage files. A workbook on its own cannot supply the inputs to `triage`, `diff` or `run --rerun`. To repeat the experiment, keep the matching source revision, settings files and tool versions as well. [Saved files](GLOSSARY.md#saved-files) · [Outputs of a regression](PLAN.md#outputs-of-a-regression)

<a id="choose-command"></a>

### Should I start with `triage`, `diff` or `seeds`?

Choose by the question you want to answer. These commands read saved regressions. You can run them after the simulator has stopped.

| Question | Command | What the answer means |
| --- | --- | --- |
| Did this symptom occur before? | `kirimasim-regress triage out/again --earlier out/first` | Earliest match in the directories you supplied |
| Which verdicts changed? | `kirimasim-regress diff out/first out/again` | Changes in verdict, read from the earlier run on the left to the later run on the right |
| Which seeds should I investigate? | `kirimasim-regress seeds out/first` | Failed attempts, then passing attempts ranked by coverage contribution |

Use `--json` with any of the three to process the results in a script. Check the [identity of the results](GLOSSARY.md#result-identity) before attaching a comparison to a CI job.

<a id="compare-selections"></a>

### Why does the replay show three changes when the same three seeds failed?

In the example, the original regression ran six seeds. The replay ran the three that failed. Read the direction of each change in `diff out/first out/again`.

| Seeds | First | Replay | How to read the comparison |
| --- | --- | --- | --- |
| 1, 3, 4 | `pass` | `missing` | The replay left these out. Their current verdict is unknown. |
| 2, 5, 6 | `fail` | `fail` | The verdict stayed the same. These pairs add no verdict changes. |

Check the selection when you see [partial](GLOSSARY.md#partial-regression). To verify a fix, run all six seeds again in a new directory and compare the complete regressions. The unchanged README script gives zero changes in this comparison. [Missing attempt](GLOSSARY.md#missing-attempt) · [Experiment check](GLOSSARY.md#experiment-check)

```sh
kirimasim-regress run plan.toml --out out/second
kirimasim-regress diff out/first out/second
```

### How do `missing`, `not selected`, `not run` and `skipped` differ?

| Label | Where | What to check |
| --- | --- | --- |
| `missing` | `diff` | Only one side has a record for that item, test and seed. Check both selections. |
| `not selected` | Report | This test fell outside the selection. Check the filters or replay selection. |
| `not run` | Report | A selected attempt has no completed result. Check for an interruption and read the reason. |
| `skipped` | Report | The plan's `skip` field kept the test from running. Read the recorded reason. |

<a id="changed-plan"></a>

### Why does `--rerun` reject the plan after I edited it?

A replay checks the [plan digest](GLOSSARY.md#plan-digest) against the saved one. Changing `seeds = 6` to `seeds = 4` changes the plan. Run the edited plan in a new directory. To replay the old failures, use the saved plan with `--root` pointing to the original sources. It also checks the saved hashes of settings files. Restore a changed file from the original revision before trying to reproduce that run.

<a id="diagnostic-wave"></a>

### Why is there no waveform after a diagnostic rerun?

Compare the commands for attempts 1 and 2 in `results.jsonl`. For a runner script, check `wave_arg` in the test and the effective defaults. Run `kirimasim-regress run <plan> --list --wave-rerun` to check before launching. Each selected script test with no effective wave arguments gets one warning on standard error. If the script always writes a trace, check its output directory. Otherwise set `wave_arg` to the arguments the script accepts. If the arguments changed, check the second log for the output path and check the directory of the second attempt. [Waveform and viewer](GLOSSARY.md#waveform)

<a id="write-report"></a>

### How do I make a second Excel report from the same results?

Run `kirimasim-regress report out/first` once to write `out/first/report.xlsx`. If that name is already in use, the command exits with `2`. Give the next workbook a new name to reuse the saved results.

```sh
kirimasim-regress report out/first --out out/first/review.xlsx
```

For a plan read from Excel, pass the original workbook with `--plan` to keep its layout. Supply the original `--map` too if you used an external mapping. The tool checks both files against the recorded hashes. Use `--generic` and a new output name to build a standard report from the saved plan when the original workbook is unavailable. [Workbook and report mappings](GLOSSARY.md#report-mapping)

### Which files do I attach to a bug report?

Start with the version, a minimal plan and script you wrote, the command, the seed and the expected and actual verdicts. Check logs, exact commands and structured output for private paths and data before sharing. Use a small example that others can run with the project's approved tools. [Issue guidelines](../CONTRIBUTING.md) · [Private vulnerability reports](../SECURITY.md)

## Coverage goals

<a id="seed-candidate"></a>

### Why does `seeds` list failures but offer no shorter regression?

Run `kirimasim-regress seeds out/first` and read the reasons at the end. The README example has three failed [primary attempts](GLOSSARY.md#primary-attempt) and no verified positive coverage evidence. Passing a test tells you its verdict. To rank its contribution, the tool also needs measurements.

For a plan with coverage goals, run a complete regression with `--coverage`. Check that every primary attempt and item passed, the required goals were met and the measurements are present. A [short-regression candidate](GLOSSARY.md#short-regression) is a suggestion for review. The original plan still controls the next run.

### Which coverage tells me whether the FIFO reached full?

Reaching full is a functional coverage goal for the verification item. The testbench can report it by name in the log, or Verilator can record it in a covergroup bin. Function coverage tells you whether a function such as `write` was called. RTL code coverage tells you, for example, whether a branch in the FIFO ran. [Coverage terms](GLOSSARY.md#functional-coverage) · [The three kinds in the plan](PLAN.md#three-kinds-of-coverage)

### Does a hit count if it came from a failing test?

Only passing runs contribute hits toward the goal. In the FIFO example, only the failing seed reaches `wrap`. Its log keeps that evidence for diagnosis, and the merged result shows zero hits for `wrap`. With `run --coverage`, if every selected run passes but a required goal is missed or unmeasured, the item fails with reason `coverage_goal_unmet`. [Worked example](PLAN.md#how-coverage-is-counted) · [Item verdicts](PLAN.md#judging)

### Why does a coverage point show “not measured” instead of 0%?

Zero hits means the point was measured and no contributing run reached it. “Not measured” means the required measurement was unavailable. An approved exclusion is a third case: it changes the denominator and carries a reason. The report shows these states separately so the reviewer can decide whether to add stimulus, obtain a measurement or inspect an exclusion. [Counting and exclusions](PLAN.md#how-coverage-is-counted)

### Can line, branch and functional coverage be added into one percentage?

No. Each kind has its own denominator, so one total shows neither as complete. The report has one sheet per kind and names the simulator and its version beside every number. Numbers from two simulators are not compared either. [How coverage is counted](PLAN.md#how-coverage-is-counted)

### How do I exclude a point that cannot be reached?

Write the exclusion in the plan, with its reason, its evidence and the person who approved it, so that it is reviewed in git like any other change. "Not reached yet" is not a reason. The report gives every number before and after the exclusions. The tool applies the exclusions; kirimasim is asked not to exclude anything itself. Showing that a point cannot be reached is up to you: the corpus's `local-coverage-unreachable` does it with formal tools. [How coverage is counted](PLAN.md#how-coverage-is-counted)

### Can kirimasim measure code coverage?

Yes. 0.6.2 added lines, branches and toggles, and 0.7.1 expressions and FSMs. All go into one file with the covergroups and cover statements. This tool reads all of them, for runner scripts and for the builds of the plan, and judges the goals of the plan with them. [Coverage without a runner](PLAN.md#coverage-without-a-runner) · [How a code goal is counted](PLAN.md#kirimasim-code-coverage-and-approved-exclusions) · [What this tool asks of it](PLAN.md#what-this-tool-asks-of-a-code-coverage-in-kirimasim) · [Finding F4](notes/review-2026-12-24.md#f4-the-coverage-of-kirimasim)

### Why is a code coverage goal of kirimasim not measured?

The line of the goal in `summary.md` has a note, or the build has an error below the goals. The usual reasons:

| Text | What to do |
| --- | --- |
| `the file has no code coverage` | Let the runner start kirimasim with `--code-coverage=<kinds>`. For a build of the plan the tool adds it |
| `the runs did not measure expr` | Add the kind to `--code-coverage`. `expr` is `expression` there, and both FSM kinds are `fsm` |
| `the runs measured only tb.dut.u_core` | Widen `--coverage-scope`, or take a scope inside it for the goal |
| `the source of tb.dut has no name` | Give `--coverage-root` the directory above the sources, in the runner or in the options of the build |
| `no point lies in the scope and the sources` | Compare the scope and the patterns of `sources` with the paths in `coverage/code.json` |
| `different versions for this build` | Run the whole build again with one version of kirimasim |
| `the runs measured different kinds, scopes or points` | Look for a build that loads a saved design, and for runs with other parameters |
| `different designs or measuring options in the scope` | Give all runs of a build the same sources, parameters and coverage options |

### When does seed exploration stop?

With `run --until-goals`, exploring seeds run in rounds. When a round has ended, the tool merges the coverage of its passing runs, and starts another round only while goals are open and the plan's budget of rounds, seeds or time is not used up. If the budget runs out with goals still open, the item does not pass. The numbers of seeds and hours are reported as measures of exploration, not as criteria of completion. [Random verification](PLAN.md#random-verification)

### Will the tool drop tests that add no coverage?

No. `seeds` ranks the passing runs by the goals and points that only they reach, and gives the smallest set of runs it finds that keeps the merged coverage, as advice for a short regression. It never takes a test or a seed out of the plan: a run that adds no coverage can still be the one that finds a fault. [Random verification](PLAN.md#random-verification)

### Why did coverage checks fail after the simulator was updated?

The form of a simulator's coverage file can change between versions, while the counts stay right. Two UVM examples of the corpus fail with Verilator 5.054 and pass with 5.052 for this reason: 5.054 writes the name of a covergroup's bin under another key and with another name. The tool reads the coverage files only of the versions it was checked with: functional coverage of Verilator 5.052 and 5.054, and RTL coverage of 5.052. The files of kirimasim have a format number, and the tool goes by it. It gives "not measured" for another version, with the version in the report. Results are compared only between runs of the same simulator version. [How coverage is counted](PLAN.md#how-coverage-is-counted) · [The additional check with UVM](PLAN.md#an-additional-check-with-uvm)

## CI and cluster execution

<a id="ci-status"></a>

### How should CI handle the exit code of `run`?

Save the status of `run` before calling `report` or `triage`. In the README example, both finish with `0` even though `run` returned `1`. A pipeline that returns only the last status would accept the three failures.

| Code | First check |
| --- | --- |
| `0` | The selection passed under the active rules. Check the scope and any exceptions for known failures (`--allow-known`) or skips (`--allow-skipped`). |
| `1` | Open the summary. Check the selected tests, applicable required coverage goals and cleanup messages. |
| `2` | Read the command's error message. Check the plan, options and destination before submitting again. |
| `130` | Check which attempts finished before the interrupt. Retain the partial evidence. |

Here is a shell step for a fresh `out/ci`. It keeps the regression status when a test fails. If the regression passed, a failed export sets the status. An invalid plan or an interruption goes straight to the caller.

```sh
run_status=0
kirimasim-regress run plan.toml --out out/ci || run_status=$?
if [ "$run_status" -gt 1 ]; then
    exit "$run_status"
fi
report_status=0
kirimasim-regress report out/ci || report_status=$?
if [ "$run_status" -ne 0 ]; then
    exit "$run_status"
fi
exit "$report_status"
```

CI can show the test results from `junit.xml` even if the Excel export fails. [Regression exit codes](PLAN.md#regression-exit-codes) · [Verdict and exit code](GLOSSARY.md#regression-exit)

### All selected tests passed. Why is my CI job still red?

Check which command returned a nonzero code. For `run --coverage`, an unmet or unmeasured required goal can fail the regression. Look for `coverage_goal_unmet`. A cleanup error can also give `1`. If `run` returned `0`, check the next command. A common example is a second [report](#write-report) with an existing destination.

### Does GitLab create a job for every seed? Where does Slurm fit?

No. One GitLab CI job starts the whole regression, and GitLab keeps the JUnit report and the artifacts. On one machine, the job pool of the tool schedules the builds and attempts. `run --backend slurm` runs them as Slurm arrays on a Linux cluster instead. In both cases the tool owns the attempt numbers and verdicts. [GitLab and cluster schedulers](notes/local-gitlab-ci-proposal.md#gitlab-and-cluster-schedulers) · [Slurm backend](notes/m5b-slurm-backend-proposal.md)

### Does `-j 4` always mean four tests run at once?

It gives the local pool four CPU slots. With `cpus = 2` per test, at most two such tests can run together when no build is using a slot. Slurm’s array cap counts jobs. So the Slurm backend requests two cores per array element and caps that group at two running elements, which keeps the same budget. [CPU budget](GLOSSARY.md#cpu-budget) · [Slurm mapping](notes/m5-workload-manager-proposal.md#mapping-the-local-plan-to-slurm)

### Where does CI run the regression, and how do I find an earlier result?

For this repository, GitHub is the source of record. A local GitLab runs unit tests and lint on Linux and macOS (L1), and the acceptance regression on its Linux Runner (L2). To find an earlier result, use the commit SHA and GitLab pipeline ID, then open the JUnit report or download the job artifacts for `results.jsonl` and logs. Archive the regressions that `diff` and `triage --earlier` need before the artifacts expire. [Local CI milestones](PLAN.md#milestones) · [Retention policy](PLAN.md#local-gitlab-ci)

### What happens when a GitLab Runner is offline?

Record the SHA and the attempt of each job that waits or was cut off, and run the same SHA again on the matching OS when its Runner is back. The record of the interrupted attempt stays. If GitHub and GitLab give different results for one SHA, match the OS, tools, seeds and limits and rerun; L2 acceptance stays open until the difference is explained. [Local GitLab CI](PLAN.md#local-gitlab-ci)

### Can the regression status go into our shared Excel?

Yes, as a report. The tool writes the report of each regression, a copy of the plan's workbook with result columns, and CI places it in the shared folder, as a file for each regression and as the latest one. Each report names its commit, CI run and plan digest. The plan's own workbook is never written to. Updating a shared status workbook in place is proposed only if the report files are not enough. [Report](PLAN.md#report)
