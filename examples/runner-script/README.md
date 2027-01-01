# Connect a runner script

[日本語](README.ja.md) · [Plan](plan.toml) · [Runner](check.py) · [Inputs and verdicts](../../docs/PLAN.md#tests-that-are-runner-scripts)

Run these commands from the repository root with the development version installed. Use an output directory that is new. The example needs only Python and the regression tool.

```sh
kirimasim-regress plan validate examples/runner-script/plan.toml
kirimasim-regress run examples/runner-script/plan.toml --out out/queue -j 1
kirimasim-regress triage out/queue
```

The plan check returns 0. The run returns 1 on purpose. A burst has one to eight entries and the queue has seven free slots. The runner checks the size, prints one line and exits. The plan also requires a line starting with `PASS `.

| Seed | Runner exit | Original verdict | Log under `out/queue` |
| ---: | ---: | --- | --- |
| 7 | 0 | `pass` | `runs/burst/7/attempt-1/output.log` |
| 8 | 1 | `fail` | `runs/burst/8/attempt-1/output.log` |

`triage` returns 0 and groups the one failure. Look for `ERROR: burst of 8 exceeds 7 free slots`. In `results.jsonl`, compare the two seeds, commands, exit codes and verdicts. The runner decides the verdict of each burst. The regression tool retains the attempts and judges the plan.

To try your own checker, copy the two files into a directory of your own. Replace the check in `check.py`, or set `script` to your runner. Match `seed_arg` and `pass.require` to its interface. Keep a failing input beside a passing one when you check the integration. Each test uses either `script` or `build`.

If you put `simulator = "example_tool"` in a build and select that build, the tool records an `error` with `no adapter`. The runner plan above needs no simulator entry in the configuration.

## Send both results to CI

Give one worker seed 7 and the other seed 8 with [the two-worker commands](../../docs/notes/regression-shards-proposal.md#exchange-between-macos-and-ubuntu). Keep the archive from the failed worker. A complete merge of this plan returns 1. Check the two source indices and replay seed 8 from the combined output.
