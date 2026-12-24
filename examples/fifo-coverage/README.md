# Coverage of kirimasim without a runner script

[日本語](README.ja.md)

The [plan](plan.toml) gives a small [FIFO](fifo.sv) and its [testbench](tb.sv) to kirimasim itself. It asks for five goals: one covergroup, one cover statement, and the lines, branches and expressions of the design. There is no runner script and no manifest. It needs kirimasim 0.7.1 or later, on the `PATH` or named by `simulator.kirimasim.command` in the [settings](../../docs/PLAN.md#settings-of-an-environment).

From the repository root:

```sh
kirimasim-regress run examples/fifo-coverage/plan.toml --out out/fifo --coverage
```

The three runs with the seeds 1 to 3 pass, and three goals stay open: the FIFO was never full. The command ends with exit code 1, and `out/fifo/summary.md` names what is missing.

```sh
kirimasim-regress run examples/fifo-coverage/plan.toml --out out/fifo-goals \
  --coverage --until-goals --random-seeds --master-seed 7
kirimasim-regress seeds out/fifo-goals
```

![The upper row is the flow from the goals of the plan through rounds of seeds until every goal is reached or the budget ends. In this example two of five goals are reached after the rounds 1 to 3, four after round 4 and five after round 5, with 15 runs.](../../docs/images/coverage-rounds.svg)

With kirimasim 0.7.1 the fifth round reaches the last goal, after 15 runs. `seeds` then names two of these runs that reach the same points. Another version of kirimasim can draw other random numbers, and the number of rounds then differs.

`run --list --coverage` shows the options that the tool adds. [Coverage without a runner](../../docs/PLAN.md#coverage-without-a-runner)
