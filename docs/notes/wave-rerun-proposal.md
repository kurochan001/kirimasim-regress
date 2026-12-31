# Warn before repeating a runner without a wave argument

[日本語](wave-rerun-proposal.ja.md) · [Issue 7](https://github.com/kurochan001/kirimasim-regress/issues/7) · [Family check B](family-review-2026-12-31.md#probes) · [M1b](m1b-proposal.md)

2026-12-31 · Proposal for F8, the first step after [A](family-integration-proposal.md#order-after-a).

## Decision for the maintainer

I recommend A. A script may write its own waveform every time. A user who expects the tool to turn on tracing should learn before the first launch whether the command will change.

| Choice | Effect | Cost |
| --- | --- | --- |
| A. Warn once per selected runner test before launch and in the job list | The test name and the remedy appear while the user can still edit the plan. | A runner that always writes waves also gets the warning. |
| B. Warn only when a diagnostic is queued | A passing plan stays quiet. | The preview misses the problem. A long run may need repeating. |
| C. Require a wave argument | The command refuses a request it cannot change. | Existing scripts that always save traces lose their rerun. |

## What the warning would say

```text
warning: probe: --wave-rerun will repeat the runner command if it fails. Set wave_arg on the test or in [defaults] to pass waveform arguments.
```

Use standard error in both `run --list --wave-rerun` and `run --wave-rerun`. Select tests and seeds first. Finish the checks that can reject the request before emitting warnings. Keep the list on standard output. Emit one line per test in plan order, even when several seeds are selected. A replay uses the saved plan and only the attempts it can replay.

Inspect the actual arguments after applying test overrides and defaults. An empty list adds no argument. An explicit list of arguments takes precedence over the default. Limit the check to scripts. A simulator adapter constructs its own command. The tool cannot infer from the presence of an argument that the runner will write a waveform.

## What the trial showed

At `bc0050a` on macOS, I ran a small Python script with seeds 7 and 8. Seed 7 exited 1 unless it received `--waves`. Seed 8 passed. The script wrote a marker only on receiving the flag. I checked the list, actual commands, attempt rows, JUnit and the Tests sheet of a regenerated report. Neither the preview nor the run warned.

| Request | Attempts | JUnit failures | Excel verdict | Marker on rerun |
| --- | ---: | ---: | --- | --- |
| Diagnostic, argument absent | 3 | 2 | fail | absent |
| Diagnostic, test supplies the argument | 3 | 1 | fail | present |
| Diagnostic, defaults supply the argument | 3 | 1 | fail | present |
| Ordinary execution | 2 | 1 | fail | no second attempt |
| Diagnostic, seeds 8 and 9 | 2 | 0 | pass | no second attempt |

## Counting attempts in a template report

I also tried `-j 1` and `-j 2` at `445270bd`. I used the [template defaults and reader](family-review-2026-12-31.md#producer-and-version-pins) at `55ec4bfe`. Seed 7 needed `--waves` to pass. The new script used the template's output and seed switches and wrote a small JUnit file. The empty file named `waves.fst` was a marker for testing path discovery. No simulator was involved.

The reader counted two primary jobs in each of 16 runs. With the argument inherited or set on the test, the original failure kept its diagnostic pass and one path. With no argument or an empty list the rerun failed with zero paths. A script that always created the marker failed twice and supplied one path. Two failing seeds gave two failed jobs for one failed item and four JUnit failures. With two passing seeds, or without the rerun option, the reader found no diagnostic attempt.

I used the template's `write_request` to create a workbook and mapping, `report --template … --report-map …` to fill it, then `read_regression` and `gather`. For eight of these runs I checked the item verdict and job counts together. I also tried a non-executable runner. Its two launch errors reached the template as two error jobs for one item in error. Every read preserved the SHA-256 of `results.jsonl`.

## Effect on the plan and checks after approval

In [Running](../PLAN.md#running), keep the unconditional retry of eligible failures and add the warning to the description of `--wave-rerun` and `--list`. Preserve attempt numbers, both logs, the first verdict, exit status and saved formats. Keep `wave` as the request for a diagnostic. A result file is separate evidence of what was written.

1. Commit tests first. Repeat the five trials above with `-j 1` and `-j 2`. Compare the two warning streams and count one line even when two seeds fail. Check the list creates no directory.
2. Select just the configured test from a mixed plan. Try a test override, an empty list, a skipped test, a replay and a runner that always writes its own trace. Check the verdict and both logs on a passing rerun.
3. Run the script and adapter checks, regenerate the workbook, and verify the same classifications on Linux and macOS. Keep the CLI status and the list on standard output stable.

Not confirmed: the warning itself, the outcome of the empty override on every plan input, and a live template run. First run the tests above. Then run the template's pinned small plan and inspect the second command and the file it wrote.

## Acceptance record

The maintainer chose A on 2026-12-31. At `5f5558b84` the local backend ran all five cases above under `-j 1` and `-j 2`. Both modes gave the same results. The preview and the actual run wrote one warning in the first and fifth cases, zero in the other three. Ordinary lists kept the same standard output. A runner that always wrote the marker reran and warned once. A passing diagnostic left its original failure in the report. The two attempts had separate logs and the same seed.

I checked TOML, JSON, CSV and the two sets of workbook headings. With no argument the test warned. With an inherited argument or a test argument it did not. An explicit `wave_arg = []` over a nonempty default cleared it in TOML and JSON. A blank CSV or workbook cell inherited it. [Issue 11](https://github.com/kurochan001/kirimasim-regress/issues/11) records that export could change the second command. The warning uses the arguments of the plan being run. At `8542590` the exporter refuses to turn a cleared argument into an inherited one. Both heading sets preserved an existing destination in the four negative cases for `args` and `wave_arg`. Twelve inherited, nonempty and no-default cases kept their effective arguments.

I ran [the template runner](https://github.com/kurochan001/kirimasim-uvm-template/blob/a7fa6045258e94b196212ff7196c9342c1a094e7/regress/runners/sim.py) at `a7fa60452` with its [defaults](https://github.com/kurochan001/kirimasim-uvm-template/blob/a7fa6045258e94b196212ff7196c9342c1a094e7/scripts/items.py) on `t_smoke`, seed 1. I verified the simulator archive and the UVM tree against the [tool lock](https://github.com/kurochan001/kirimasim-uvm-template/blob/a7fa6045258e94b196212ff7196c9342c1a094e7/tools.lock.json). A deliberately missing required log pattern forced a diagnostic. Both runner exits were 0. The regression exited 1, as expected. Only the second command added `--waves` and only its output contained `waves.fst` (16,984 bytes). Both the preview and the run were quiet.

Not confirmed: opening that trace in the viewer and a real Slurm submission. Open the second file in the viewer and repeat the small plan on a Linux submission host. The [DDR runner](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/8e4f3f11db22d4e67bdd0e28b7679819205ed4eb/regress/runners/sim.py) at `8e4f3f11d` has its own options. Check its command before setting any argument on its tests.

### A runner with no inherited flag

With the [DDR settings](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/8e4f3f11db22d4e67bdd0e28b7679819205ed4eb/scripts/items.py) and [runner](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/8e4f3f11db22d4e67bdd0e28b7679819205ed4eb/regress/runners/sim.py) at `8e4f3f11d`, I ran `t_start_1600` at seed 1. I checked the [DDR lock](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/8e4f3f11db22d4e67bdd0e28b7679819205ed4eb/tools.lock.json) against the installed 0.7.5 executable and the UVM tree. I selected one job from a fresh plan. The preview returned 0 and created no run directory. The execution also returned 0. Each printed one warning for the test. The one saved attempt passed. The script accepted its own parameters. No waveform argument was added to it.

This paired with the template's `--waves` trial above. The runner decides how to enable a trace. Use the runner's option list before copying an argument between the two plans.
