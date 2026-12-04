# M4 proposal for bounded seed exploration

[日本語](m4-exploration-proposal.ja.md)

The [random verification plan](../PLAN.md#random-verification) calls for complete rounds of new seeds until coverage goals are reached or a budget is used up. This proposal adds the run mode and saved evidence. Advice on a shorter regression follows separately.

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `78f06bc`.

## Choices

- Replace the normal seed selection with repeated runs chosen as jobs finish. This makes the seeds depend on the pool size and gives fast tests more chances.
- Add an opt-in mode that checks the existing coverage goals between complete rounds. Use the same selection for each round, with the fixed and unseeded tests run in the first round only. This is the recommendation.

## Recommended input and behavior

- Set `[coverage]` fields `explore_rounds`, `explore_seeds`, and `explore_time` in the plan. All three limits must be set together. Round and seed limits are positive whole numbers, and time uses the same syntax as a test timeout. Excel and CSV use `coverage.explore_rounds`, `coverage.explore_seeds` and `coverage.explore_time` in the about sheet or file.
- Run with `--random-seeds --coverage --until-goals`. The new mode uses each selected test's seed count as its round size. The master seed, test name and increasing per-test index determine each new seed. If a derived seed was already used for that test, advance the index. Only the scheduled random test and seed pairs count against the seed budget. The initial batch must fit. Fixed and unseeded tests, builds and diagnostic retries use the normal execution rules.
- After each round, evaluate the existing log, functional and RTL goals across all rounds. Retain failures and let only the usual passing evidence count. Stop when all selected goals are reached, the next full round would exceed a limit, the run was interrupted, or no eligible tests can produce new evidence. Check elapsed wall time before starting each additional round. Each run in a started round uses its normal timeout. An unmet run-scope goal keeps its original verdict.
- Save the scheduled seeds in round order, elapsed time, coverage goal counts and the stop reason in `regression.json`. Show round counts and the stop reason in the Markdown summary. The Excel report can regenerate from the exact scheduled seeds, and replay selects failed pairs as it does for other regressions.

## Acceptance

- Give the same plan and master seed to runs with two different pool sizes. Confirm that they schedule the same complete rounds without a wall-time cutoff, and that a required cumulative goal stops both as soon as it is reached.
- Exercise the three budgets, a failure followed by passing seeds, and an interruption. Check final verdicts, exact seeds, and regeneration of the workbook. Include a fixed test and check that it runs once.

## Not confirmed

- The cost of remeasuring coverage with large native databases over many rounds. Measure this with a real suite as its input and round count grow.

## macOS interruption test watchdog

GitLab's macOS jobs 274 and 284 timed out in `test_interrupt_stops_after_the_scheduled_round`. The test had sent SIGINT and its 15 s subprocess wait expired. macOS enumerates marked processes through `ps`, and that call can take longer under load.

- Keep the real subprocess and give its normal response to SIGINT up to 60 s in the test. This is the recommendation. Require exit 130, one scheduled round, the interrupted stop reason and a regenerated Excel report.
- Use a simulated scheduler for the check. That would move coverage to the scheduler rules alone.

On macOS, delay the test's process-list calls with a temporary wrapper and exercise the same CLI test. Run the regular local checks too.

The maintainer's prior authorization of the recommendations on 2026-12-04 applies to `e518e56`.

With a five-second delay before each macOS process-list query, the original test reproduced the 15 s watchdog timeout. The updated test passed in 26 s and checked exit 130, one scheduled round, the interrupted stop reason and Excel regeneration.
