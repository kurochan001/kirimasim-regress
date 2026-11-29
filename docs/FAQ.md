# FAQ

[日本語](FAQ.ja.md) · [Project README](../README.md) · [Glossary](GLOSSARY.md) · [Design plan](PLAN.md)

[Getting started](#getting-started) · [Runs and verdicts](#runs-and-verdicts) · [Coverage goals](#coverage-goals)

## Getting started

### What can I run today?

You can generate a verification plan with Git and Python 3.11 or later. Follow the README example, then open `lsi-smoke.json` and search for `local-fifo-depth3-width8` to see its runner script and arguments. Plan generation uses only the Python standard library. Running the plan is proposed for M1 and writing an Excel report for M2. [Generate an example plan](../README.md#generate-an-example-plan)

### Why does the example produce 166 tests from 139 examples?

At the pinned revision `2a9aa2f`, the generator selects 139 simulation examples and writes one test for each parameter combination. For `local-fifo`, three depths and two widths yield six tests. The count of 166 describes what the plan contains. [Examples and parameters](../README.md#generate-an-example-plan)

### Will my team need Excel or openpyxl?

The generator writes JSON or TOML with the standard library. The proposed runner will also read CSV. For teams using Excel, openpyxl is approved for reading plans in M1d and writing reports in M2. A mapping will identify the sheet, header row and columns in an existing workbook. [Plan formats and workbook layout](PLAN.md#verification-plan)

## Runs and verdicts

### If two seeds pass and one times out, what happens to the item?

Under the proposed rules, the item times out. Each selected run keeps its own verdict. If several kinds of unsuccessful outcome occur, the item takes the first applicable verdict in the sequence fail → error → timeout → not run. An item with no selected tests is marked not run. [FIFO verdict example](PLAN.md#judging)

### Where will I find the evidence for a failed seed?

Look up the test and seed in the proposed `results.jsonl`. The record gives the command, first error and attempt directory. For example, `runs/fifo_order/2/attempt-1/` holds the first attempt for seed 2. Repeating it with the same seed creates `attempt-2/`, so both logs remain available for comparison. [Result files](PLAN.md#outputs-of-a-regression) · [Run and attempt](GLOSSARY.md#run-attempt)

### Why can a job time out while its current command still has time left?

`timeout` covers the whole job, including probes, compilation and simulation. `command_timeout` gives the runner a limit for each command. If simulation starts 35 seconds into a 60-second job, shutdown starts at second 60 even if the simulation has a 30-second allowance of its own. [Timeout diagram](PLAN.md#job-and-command-time-limits)

## Coverage goals

### Which coverage tells me whether the FIFO reached full?

Reaching full is a functional coverage goal for the verification item. In M3a the testbench can report it by name in the log. In M3b a simulator can record it in a covergroup bin. Function coverage tells you whether a function such as `write` was called. M3c reports RTL code coverage, for example whether a branch in the FIFO ran. [Coverage terms](GLOSSARY.md#functional-coverage) · [The three kinds in the plan](PLAN.md#three-kinds-of-coverage)

### Does a hit count if it came from a failing test?

Only passing runs contribute hits toward the goal. In the FIFO example, only the failing seed reaches `wrap`. Its log keeps that evidence for diagnosis, and the merged result shows zero hits for `wrap`. From M3, if every selected run passes but a required goal is missed or unmeasured, the item fails with reason `coverage_goal_unmet`. [Worked example](PLAN.md#how-coverage-is-counted) · [Item verdicts](PLAN.md#judging)
