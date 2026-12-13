# M8 proposal for formal verification results

[日本語](m8-formal-proposal.ja.md) · [Design plan](../PLAN.md) · [Tests that are runner scripts](../PLAN.md#tests-that-are-runner-scripts)

Status: approved and implemented (see "Acceptance record"). Written on 2026-12-12 at `3d72b5d`, with lsi-verification-handbook at `7293e38`.

On 2026-12-13 the maintainer approved this proposal at `55e3ba3` with its recommended choices.

## Purpose

On 2026-12-11 the maintainer asked for a proposal so that a verification plan, its regression and its report treat formal checks beside simulation. A team decides for each item whether it is verified by simulation, by formal checks or by both, and the report shows what each found.

- The tool proves nothing itself. Open-source formal tools, SBY for properties and EQY for equivalence, run inside runner scripts. The tool collects, judges and reports their results, as it does for simulators and for SPICE (see "Out of scope").
- A partial result is not a pass. UNKNOWN, a timeout and a missing trace do not count, as no partial run counts today (see "What is counted as a pass, and what is not").
- A counterexample stays with its attempt, with its trace, so that a person can open it in Surfer and replay it in a simulator.
- An exclusion of coverage can later point to the formal result that showed the point unreachable.

## What exists

- The plan names formal tools twice: in the example of an exclusion (`evidence = "formal/ctl_default.sby"`) and in "Out of scope", which leaves showing that a point cannot be reached to formal tools outside the tool.
- A runner-script test can already run a formal runner and judge its exit code and JUnit file. Such a test has one verdict per attempt and nothing about depth, mode or the class of a result.
- lsi-verification-handbook at `7293e38` registers 28 examples of kind `formal`. `tools/run_regression.py --suite formal --list` gives 28 jobs, as `local-fifo-formal` has two configurations and `local-compositional-tasks` runs as a child. Their pinned tools are `yowasp-yosys==0.70.0.0.post1259`, which also gives the SBY, smtbmc and witness commands, `yowasp-runtime==1.96`, `wasmtime==47.0.1` and `z3-solver==4.15.3.0`. `local-liveness` needs a verified OSS CAD Suite instead.
- The handbook's shared runner (`examples/local-formal-common/runner.py`) already applies rules close to those below: prove needs PASS and the end of induction, BMC limits its claim to the depth, cover needs every target, a mutation needs a FAIL of its own assertion with a trace, and UNKNOWN and TIMEOUT fail. It writes `summary.json`, `coverage.json` and `junit.xml`.

## Evidence checked

On 2026-12-12, on Linux (x86-64) with two CPUs and Python 3.13, with the handbook's pinned tools installed in a virtual environment outside both repositories:

- `examples/local-equivalence/run.py` passed its 16 tasks in 17 s. Its `summary.json` gives for each task the mode, the outcome, the SBY status, the inventory of asserts, assumes and covers, the traces, the command and the exit code.
- SBY ended with exit code 0 for PASS and 2 for FAIL. The first line of the task's `status` file was `PASS 0 0` or `FAIL 2 0`, and an empty file `PASS` or `FAIL` was written beside it. Each task also had `task.xml`, a JUnit file of its own, and `status.sqlite`.
- A failing BMC task kept `trace.vcd`, `trace.yw` and `trace_tb.v` in `engine_0/`. `trace_tb.v` is a Verilog testbench that drives the counterexample into the design.
- `yowasp-sby --statusfmt jsonl <task>` printed one JSON line for each property, with its name, source position, kind, status, mode, engine, depth and, for a FAIL, its trace.
- `yowasp-sby --version` printed `unknown SBY version`. The handbook identifies SBY by the pinned YoWASP package instead.
- A trial plan, written by hand and kept outside both repositories, ran 27 of the 28 jobs as runner-script tests with `-j 2`. All 27 passed in 21 min, and each verdict agreed with the field `success` of the runner's `summary.json`. The summaries held 512 tasks. 21 jobs give a mode and an outcome for each task: 84 prove, 248 BMC and 52 cover tasks. The two FIFO jobs give the same fields without the mode. `local-compositional-formal`, `local-lec-netlist`, `local-register-formal` and `local-riscv-formal` give only an id, a status and a detail for each task. The regression showed one verdict for each job, and nothing of these tasks.
- `pip` found no `yowasp-eqy` package on 2026-12-12. EQY was not run.

## Choices

1. Where the meaning of a formal result is decided.
   - (a) A manifest written by the runner, as for measurements (M7). The runner, which knows its tool, writes `formal.json` under its `out/`; the plan judges each check by rules. This is the recommendation. It does not tie the tool to one formal tool or to its version, the tool needs no new dependency, and the corpus's runners already hold the data.
   - (b) A native adapter for SBY. The tool runs a `.sby` file and reads `status` and `--statusfmt jsonl`. This ties the tool to output that SBY's documentation does not fully describe, and it needs SBY in the checks of this repository. It can be proposed later, for teams that keep `.sby` files without runners.
   - (c) No change. The runner's JUnit stays the only evidence. The report then cannot tell a proof from a bounded check, or UNKNOWN from a failure.
2. Whether a bounded result can satisfy a rule. Recommended: only when the rule allows it and names the least depth (`min_depth`). The default accepts a proof only.
3. Where the report shows checks. Recommended: a sheet `Formal` with one row for each check, as the sheet `Measurements` of M7. Columns in the results sheet would grow with the number of checks.
4. Exclusions of coverage that point to a formal result. Recommended: not in M8. The evidence stays free text, and a later proposal can let it name a check of a saved regression.

## Recommended interface

A runner test sets `formal = { manifest = "formal.json", rules = [...] }`. The path is relative to the attempt's `out/`. Omitting `rules` records every check without judging any. Excel and CSV use one JSON cell or field in a column `Formal`, as the column `Measurements`.

```toml
formal = { manifest = "formal.json", rules = [{ check = "depth4-equivalence-proof/ap_data", expect = ["proven"] }, { check = "depth4-detect-mutation2/ap_data", expect = ["violated"] }, { check = "depth4-scenario-cover/cp_full", expect = ["reached"] }] }
```

- The manifest is `{"schema":"kirimasim-regress.formal/1","tools":[...],"checks":[...]}`. Each tool has a name and a version string. Each check has a name unique in the file, a kind (`assert`, `cover` or `equivalence`), a mode (`prove`, `bmc`, `cover` or `equivalence`), a status, the depth when the mode has one, the engine, the time in seconds, and the trace relative to `out/` when there is one.
- The statuses are `proven`, `bounded` (no violation up to the depth), `violated`, `reached`, `unreached` (not reached within the depth), `unknown`, `timeout` and `error`. The runner maps its tool's result to them. For SBY: PASS of a prove task is `proven`; PASS of a BMC task is `bounded` with its depth; FAIL of an assertion is `violated`; each cover reached is `reached`.
- A rule names a check and the statuses it accepts. `bounded` and `unreached` are accepted only with `min_depth`, and only when the check's depth is at least that. `unknown`, `timeout` and `error` never satisfy a rule. A rule that accepts `violated` or `reached` needs the trace file to exist.
- For a completed runner, the runner's own verdict takes precedence, as for measurements. If the runner passed, a check that fails its rule fails the attempt. A missing or invalid manifest, a check that a rule names and the manifest lacks, or a missing trace gives an error.
- JUnit shows the verdict of each rule. `report` writes the sheet `Formal` from the saved result rows: item, test, seed, attempt, check, kind, mode, status, depth, engine, tool versions, time, trace and the rule's verdict. An item verified by simulation tests and by formal tests shows both in its summary, as any item with several tests does now.
- A trace that is a VCD file opens with `view` (M6c), like the waveform of a failed simulation. The manifest may give `replay`, a command that replays the trace in a simulator, such as the testbench that SBY writes; the tool records it and does not run it in M8.
- The Slurm backend needs no change: the manifest and traces are files under `out/`.

## Acceptance

- Round-trip the column through JSON, TOML, CSV and both workbook languages. Check every status against rules with and without `min_depth`, a depth below it, a missing trace, a missing check, an invalid manifest, and a runner failure with a valid manifest.
- Add a script `examples/lsi-verification-handbook/formal_manifest.py` that writes `formal.json` from the handbook runner's `summary.json`, so that the corpus is not changed. Run the 27 jobs that the handbook's YoWASP tools run. For the 21 jobs that give a mode for each task, the statuses in the sheet `Formal` agree with the runner's outcomes, the mutation checks are `violated` with a trace, and `-j 1` and `-j 2` give the same statuses. For the other six, whose summaries have other forms, the script records what they give, and the acceptance compares their verdicts only.
- Run the same plan on the Slurm backend of M5, and regenerate the report from the saved rows.
- EQY waits until a way to install it is chosen. With it, one small equivalence written for this repository gives `proven` for a pair that is equivalent and `violated` for one that is not.

## What changes in the plan after approval

- A section "Formal verification" after "Analog simulations with SPICE", with the interface above.
- A row M8 in "Milestones", with the acceptance above as its exit criteria.
- In "Out of scope", "Showing that a point cannot be reached" becomes: proving properties itself; formal tools run inside runner scripts, and the tool judges and reports their results (M8).
- In "Approvals this plan needs", the format of the formal manifest and of its rules, under item 5.

## Approvals this proposal needs

1. The choice (a), (b) or (c) of Choices 1, and the answers to Choices 2, 3 and 4.
2. The name of the column and of the sheet, `Formal`, and the schema name `kirimasim-regress.formal/1`.
3. The conversion script for the corpus in this repository, instead of a change to lsi-verification-handbook. A change there would need the maintainer's go (AGENTS.md).
4. The tools for the acceptance runs: the handbook's pinned YoWASP packages, installed outside the repository. They are not a dependency of the tool or of its CI, whose tests use small manifests written by hand. Adding them to a GitLab Runner for L2 is a change of environment and waits for the maintainer.
5. How EQY is installed: OSS CAD Suite, a build from source, or waiting for a package. Recommended: decide when the first equivalence is needed, as the corpus's own equivalence examples run on SBY.

## Not confirmed

- SBY's exit codes for UNKNOWN, TIMEOUT and ERROR. Its reference says only that an unexpected result gives a nonzero return code; 0 and 2 were observed. Check with a task that ends in each state.
- The meaning of the second and third fields of the `status` file. Check SBY's documentation or its release notes.
- EQY's exit codes. Its documentation of the output directory describes the files `PASS` and `FAIL` and a `status` file for each partition and strategy, whose first word is PASS, UNKNOWN, FAIL or ERROR. EQY was not run.
- Whether OSS CAD Suite includes EQY, and the licences of what it bundles. Check its release page.
- The licences of the solvers that a team may use beyond Z3 (Yices, Bitwuzla, Boolector, ABC). The package metadata gave ISC for `yowasp-yosys` and `yowasp-runtime`, Apache-2.0 WITH LLVM-exception for `wasmtime` and MIT for `z3-solver`. Check each licence at its source before use.
- `local-liveness`, which needs OSS CAD Suite, was not run.

## Acceptance record

On 2026-12-13 the implementation ran on Linux (x86-64) with two CPUs and Python 3.13. lsi-verification-handbook was at `7293e38`, and its pinned tools were installed in a virtual environment outside both repositories: `yowasp-yosys==0.70.0.0.post1259`, `yowasp-runtime==1.96`, `wasmtime==47.0.1`, `z3-solver==4.15.3.0`, and `systemrdl-compiler==1.30.1` for `local-register-formal`. `make_plan.py --examples formal` wrote 27 tests for 26 examples, the same jobs as the trial of 2026-12-12, and each ran through `formal_manifest.py`.

- With `-j 2`, all 27 tests passed in 26 min, and each verdict agreed with the field `success` of the runner's `summary.json`. 21 jobs wrote 384 checks: 84 proven, 14 bounded, 234 violated, 43 reached and 9 unreached. Each status agreed with the mode and outcome of its task in the summary, and each of the 226 mutation tasks was a violated check whose trace exists. The other six jobs wrote manifests without checks, and the sheet `Formal` gave each of them one row.
- With `-j 1`, all 27 tests passed in 42 min, and each of the 384 checks had the same status as with `-j 2`. Both reports regenerated from the saved rows.
- A plan of three tests with rules on `local-equivalence` returned 1. JUnit recorded one pass, one failure and one error, with a property for each rule. A proof, a mutation's violation, a reached cover and an unreached cover with `min_depth` 12 passed. The same cover with `min_depth` 20 failed, and a rule on a check that the manifest lacks gave an error. The report's sheet `Formal` gave the same verdicts and details.
- `view --waveform out/<trace>` selected the VCD trace of a mutation in a saved attempt. Surfer was not started here.
- Automated tests cover the plan column in JSON, TOML, CSV and both workbook languages, the rules that a plan refuses, the manifests that the tool refuses, each status against rules with and without `min_depth`, a missing trace, a missing check, an invalid manifest, a runner failure with a valid manifest, a report regenerated after a manifest was removed, the conversion script and the plan generator.

Not run: the same plan on the Slurm backend of M5, which needs the maintainer's nodes; `local-liveness`, which needs OSS CAD Suite; and EQY, which waits until a way to install it is chosen.

## Sources checked

- SBY reference for the `.sby` format (modes, depth, `expect`, `timeout`): https://yosyshq.readthedocs.io/projects/sby/en/latest/reference.html
- SBY command line (status database, `--statusfmt`): https://yosyshq.readthedocs.io/projects/sby/en/latest/usage.html
- SBY licence (ISC): https://yosyshq.readthedocs.io/projects/sby/en/latest/license.html
- EQY documentation and its output directory: https://yosyshq.readthedocs.io/projects/eqy/en/latest/ and https://yosyshq.readthedocs.io/projects/eqy/en/latest/outdir.html
- EQY licence (ISC): https://yosyshq.readthedocs.io/projects/eqy/en/latest/license.html
- lsi-verification-handbook at `7293e38`: `examples/local-formal-common/README.md`, `examples/local-fifo-formal/tools-requirements.txt`, `tools/regressions.json` and `tools/run_regression.py`.
