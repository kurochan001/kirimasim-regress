# Proposal for reading the coverage of kirimasim

[日本語](kirimasim-coverage-proposal.ja.md) · [Design plan](../PLAN.md#coverage-and-random-verification) · [Review of 2026-12-24](review-2026-12-24.md) · [Handoff of 2026-12-14](claude-code-handoff-2026-12-14.md) · [Functional coverage of Verilator](m3b-verilator-proposal.md) · [Code coverage of Verilator](m3c-proposal.md)

Status: approved. The steps K1 to K3 are implemented (see "Acceptance record"). Written on 2026-12-24 at `d3bd40e`. It answers F4 of the review and item A4 of the handoff.

On 2026-12-24 the maintainer approved this proposal at `b5c0c29` with its recommended choices, and gave the go for K1.

## Purpose

`run --coverage` judges the coverage goals of a plan from named goals in logs and from the files of Verilator. kirimasim 0.7.1 (`e7a1e0c8`) writes covergroups, cover statements, lines, branches, toggles, expressions and FSMs into one file, `kirimasim.coverage/1`. This tool does not read it. So a plan for kirimasim cannot use coverage goals, and `--until-goals` and `seeds` have no coverage to work with. kirimasim-uvm-template adds its coverage up with a script of its own.

## Evidence checked

The checks ran on Ubuntu 24.04 (x86-64, two CPUs) with Python 3.13 and kirimasim 0.7.1. A prototype outside this repository read the files. The rules came from the [specification at 0.7.1](https://github.com/kurochan001/kirimasim/blob/v0.7.1/docs/spec/ASSERTION_COVERAGE_SPEC.md#the-json-format-of-coverage).

| Checked | Result |
| --- | --- |
| `local-functional-coverage` of lsi-verification-handbook (`7293e38`): its three testbenches on kirimasim, nine runs | The hits of every bin equal the count that the example makes from its stimulus |
| The smoke regression of kirimasim-uvm-template (`1c39c8a`) with all kinds, 11 files | The sums of 721 bins, 231 cover statements and 27,516 code points equal those of kirimasim's `merge_coverage.py`. The order of the files does not matter |
| The same sums against the template's own report | Equal, apart from one `default` bin that the template counts and the specification leaves out |
| The time of `t_commands` in turns | 5.2 to 5.5 s of CPU time without coverage, 7.1 to 7.7 s with three kinds of code coverage, 7.2 to 7.5 s with five |

Five facts shape the choices below.

1. The file names the design by a SHA-256 that covers the measuring options too. The result file of the run (`kirimasim.result/1`) has the version, the commit, the path of the coverage file and its SHA-256. A runner has nothing to compute.
2. Merging matches covergroup instances by the order in which they were constructed. In a small test two monitors of one class were built in the opposite order in the second run. Each run had 50% for each monitor. The merged file, without an error, had 100% for both, although each monitor had seen only one of the two values. With `option.name` set, kirimasim's tool refuses the merge.
3. Some code rows are not goals. An expression has rows for a masked, an unknown and a skipped term, and an FSM has rows for unknown and other values. In the template 1,510 of 1,768 deciding arms were reached (85.4%), and 2,983 of 4,964 rows of all kinds (60.1%). To reach every row, each term would have to be x once.
4. A concurrent `assert`, `assume` or `cover` statement has a `line` row whose count stays 0. A small test showed it on both tiers. The template has 306 of them in its RTL. A goal of 100% for lines cannot be met there. The specification counts procedural statements, so this looks like an error of kirimasim. A search of its issues found no report of it. It is [issue 357](https://github.com/kurochan001/kirimasim/issues/357) now.
5. The files are large. One run of the template with five kinds gives 3.3 MB.

| What is saved for 323 runs of the template (estimate from the 11 files) | Size |
| --- | ---: |
| The points of each run in full, as for Verilator | 2.4 GB |
| The points once, and a list of counts for each run | 29 MB |

Reading and adding 323 files took the prototype 42 s and 200 MB of memory.

## Choices

1. How a runner names its files.
   - (a) The two manifests for Verilator, with `simulator` set to `kirimasim`. The runner then has to give a version and a fingerprint that the files already hold.
   - (b) A manifest of its own that names the result file of each case. The tool takes the rest from there and checks the SHA-256. This is the recommendation. The fields `functional_coverage` and `code_coverage` of the plan stay as they are, and both can name the same manifest.
   - (c) No manifest: the plan names the result files. The plan would also have to say which build each test runs, and a runner could not mark a diagnostic case.
2. Which versions are read.
   - (a) A list of checked releases, as for Verilator. Every release of kirimasim then needs a change here first.
   - (b) Every file with the known `schema` and `definitions`. This is the recommendation, as kirimasim specifies the format and numbers it. The report names version and commit, and only files of one version and commit are added. A denominator can still change without a new number: leaving out the rows of fact 4 would be such a change. This also answers whether a build of `main` is accepted: it is, and its commit is shown.
3. Which runs can have coverage.
   - (a) Runner scripts alone, as for Verilator.
   - (b) Also the builds that the plan itself gives to kirimasim. The tool then adds the options for coverage. This is the recommendation, as the last step.
4. What a goal `{ group = "...", percent = ... }` counts.
   - (a) The percentage that kirimasim writes, a weighted mean over the coverpoints.
   - (b) The bins reached out of all bins, as for Verilator. A bin is reached at its own `at_least`, after the sum. `default` bins and items with weight 0 are left out, as in the language. This is the recommendation.
5. Several instances of one covergroup.
   - (a) kirimasim's rule alone, which takes the union of the instances.
   - (b) The files have to list the same instances, or the goal is not measured. A group with several instances counts the bins of each. When these instances have no `option.name`, the report says that only the order of construction tells them apart. This is the recommendation.
   - (c) As (b), but such a goal is not measured until the instances have names. This is the safest. It asks for a line in many testbenches that always construct in one order.
6. Which code rows count.
   - (a) All rows.
   - (b) The rows of the table below. This is the recommendation. The others are saved and shown, but are not in the denominator.

   | Kind in the plan | Rows of kirimasim that count | Shown apart |
   | --- | --- | --- |
   | `line` | All `line` rows | None |
   | `branch` | All `branch` rows | None |
   | `toggle` | `rise` and `fall` of each bit | None |
   | `expr` | `true` and `false` of each term, where the term decided the result | `true-masked`, `false-masked`, `unknown`, `skipped` |
   | `fsm_state` | `state@<value>` | `state@other`, `state@unknown` |
   | `fsm_arc` | `arc@<value>-<value>` | `arc@other` |

7. Checkers below the design. The template binds four checkers and a helper into its design, and a scope includes everything below it.
   - (a) Scopes alone.
   - (b) An optional field `sources` of a code goal, with patterns such as `rtl/**`. This is the recommendation. For the template, the scope alone gives 1,907 lines and 19,664 toggles, and with `rtl/**` 1,180 and 15,458.
8. The `line` rows of concurrent assertions.
   - (a) Count them as the file gives them, say so in the documents, and ask kirimasim to leave them out. This is the recommendation.
   - (b) Leave out the rows at the position of a cover statement, which the file names. This finds 134 of the 306.
   - (c) Look for the statements in the source text, as the template does. The tool would have to understand SystemVerilog.
9. What is saved in `coverage/`.
   - (a) The points of each run in full.
   - (b) The points once for each measurement, and for each run its counts in the same order. This is the recommendation, as `seeds` needs the counts of each run. Files with kirimasim's coverage get the schema number 2. Files with the number 1 are still read.
   - (c) No counts of single runs. `seeds` would need the original files, which a CI system may not keep.
10. The sheet `RTL coverage` of the Excel report.
    - (a) Every point, which is 27,516 rows for one build of the template.
    - (b) The points not reached and the excluded ones, with the totals. All points are in the JSON. This is the recommendation for kirimasim. The sheet for Verilator stays as it is.

## Details of the recommended choices

The manifest of a runner:

```json
{
  "schema": "kirimasim-regress.kirimasim-cases/1",
  "cases": [
    {"configuration": "cmd_dma", "case": "t_smoke", "kind": "functional", "result": "pass", "run": "result.json"}
  ]
}
```

The goals in the plan:

```toml
[[item]]
id = "SMOKE"
[item.coverage]
goals = [
  { group = "cmd_dma_env_pkg::cmd_dma_coverage::cg_cmd", percent = 100 },
  { cover = "tb_top.u_dut.u_access_checker.cp_log_read", hits = 1 },
]

[[coverage.code]]
build = "cmd_dma"
scope = "tb_top.u_dut"
sources = ["rtl/**"]            # new, optional
branch = 100
expr = 90
```

- `run` is relative to the attempt's `out/`, and the coverage file has to lie there too. A file whose SHA-256 differs from the one in the result file is refused.
- `group` is the name that kirimasim gives as `type`. A covergroup of a module has the path of the instance, and one of a class has the package and the class. `cover` is the name of the statement. It counts the successes of a property, without the vacuous ones, and the matches of a sequence.
- Only passing runs count, and files are added only when version, commit, design, kinds, scopes and rows are the same. Anything else leaves the goal unmeasured, with the reason. A code count stops at the largest 64-bit number, as the specification says.
- A goal for a kind that was not selected, or for a scope outside the measured ones, is not measured. The rows that kirimasim lists as unmeasured are counted by their reason beside the goal. They do not block it, as nearly every design has continuous assignments.
- The identifier of a point is a SHA-256 over kind, instance, source name, line, column, ordinal and arm. So an exclusion works as for Verilator. A code point whose source has no name is refused with a hint at `--coverage-root`.
- The bins have numbers and no names, as the file has none ([kirimasim issue 205](https://github.com/kurochan001/kirimasim/issues/205)).
- `--until-goals` reads each file once. Keeping the sums between the rounds was planned and turned out not to be needed (see step K3).
- For a build of the plan the tool adds `--coverage` and `--coverage-root`, and, when a code goal names the build, `--code-coverage` and `--coverage-scope` for its goals. It adds no option that the plan already gives.
- The numbers of kirimasim and of Verilator are never added or compared.

## Left out

- Exclusions that come from kirimasim-unr. The [UNR proposal](unr-review-proposal.md) covers them.
- Points that serve only the properties of a module, such as registers below a comment. The template knows them by its own mark. Its report of the design alone therefore stays useful: 536 of 576 lines, against 822 of 1,180 here.
- The coverage of formal runs, and toggle coverage of memories, which kirimasim does not measure.

## What changes in the plan

- "How coverage is counted": rule 2 names the comparison with the specification of kirimasim, and rule 10 says that kirimasim's files are chosen by the number of their format.
- "Three kinds of coverage", "Outputs of a regression" and the two rows on coverage under "What this tool needs from kirimasim".
- The fields of a code goal get `sources`, with a column in Excel and CSV.
- M3b and M3c have their kirimasim part.

## Steps after the approval

| Step | Work | Acceptance |
| --- | --- | --- |
| K1 | The manifest, the reader, groups and cover statements, schema number 2, the summary, the Excel report, `diff` and `seeds` | The nine runs of the handbook example equal its own count. The sums over seeds equal those of `merge_coverage.py`. `-j 1` and `-j 2` give the same file. A changed file, another design, another version, another list of instances and a failed run do not count |
| K2 | The six code kinds, `sources`, exclusions and the shorter sheet | The numbers of the template equal those of its own report, taken as design and properties together. A small design with known counts. One excluded point changes the denominator by one |
| K3 | Coverage of the builds that the plan gives to kirimasim, and `--until-goals` | A plan without a runner reaches its goals in rounds, with the same seeds for `-j 1` and `-j 2` |

K1 needs nothing from another project. K2 works with 0.7.1 too, but a goal of 100% for lines waits for kirimasim where the scope has concurrent assertions.

With the maintainer's go, three things go to other projects:

- kirimasim: the `line` rows of concurrent assertions (fact 4).
- kirimasim-uvm-template: its runner writes the manifest, and its report leaves out the `default` bin of `cp_strb`.
- kirimasim issue 205: a remark that this tool would show the names of the bins.

## Not confirmed

- The time and the memory for a whole regression of the template. They are estimated from 11 files that were read again and again. Check them with the 323 runs in K1.
- macOS, and files of a development build of kirimasim. Check both in K1.
- Designs with thousands of FSM arcs. K2 checked nearly a million toggle points in a design written for that, and not one of kirimasim's own designs.
- That `local-code-coverage` of the handbook runs on kirimasim. It drives the design from C++, so it needs a testbench in SystemVerilog. It was not tried.

## Acceptance record

### Step K1

Implemented on 2026-12-24 in `0816bc0`, and checked on Ubuntu 24.04 (x86-64, two CPUs) with Python 3.13 and kirimasim 0.7.1 (`e7a1e0c8`).

| Checked | Result |
| --- | --- |
| `local-functional-coverage` of the handbook (`7293e38`) through `run --coverage`, nine runs of three testbenches | The saved hits of every bin equal the example's own count. The sums equal those of `merge_coverage.py`. `-j 1` and `-j 2` write the same bytes |
| The smoke regression of kirimasim-uvm-template (`1c39c8a`), 11 runs, with all 25 covergroups and 231 cover statements as goals | The sums equal those of `merge_coverage.py`. 411 of 720 bins and 85 of 231 cover statements are reached. The template's own report has the same numbers for each covergroup and statement, apart from the `default` bin, which it counts |
| The coverage files of 30 finished attempts of the template's functional regression, on two builds | The sums of both builds equal those of `merge_coverage.py`, and the reached bins and cover statements those of the template's report |
| 323 runs that copy the 11 files | `run --coverage` took 40 s and `run` 18 s, for 1.1 GB of files. The largest process used 62 MB. `functional.json` has 1.5 MB. `report`, `seeds` and `diff` took less than a second each |
| A changed file, another design, another list of instances, another version, a failed run, a diagnostic case, a missing manifest, damaged saved counts | Unit tests with files written by hand |

Details that the proposal left open, and how they were settled:

- Runs of different versions are judged apart, each with its own goals, as for Verilator. They do not make a goal unmeasured.
- The path in the result file can be relative to a directory that this tool does not know. The file of that name beside the result file, or in `out/`, is then taken when its SHA-256 is right.
- The instances of a covergroup are shown as `type#name` with an `option.name`, and else as `type#1`, `type#2`.
- The summary and the Excel sheet name the missed points of the goals alone, as the file of one run holds every covergroup of the testbench.
- A runner test whose manifest cannot be read is now of an `unknown` simulator. Before, it was of Verilator.

Not checked: macOS, a development build of kirimasim, and a whole regression of the template with its own files. The runner of the template writes no manifest yet, so a script outside this repository wrote it.

### Step K2

Implemented on 2026-12-24 in `bd6f010`, and checked on the same system with the same versions.

| Checked | Result |
| --- | --- |
| The smoke regression of the template (`1c39c8a`), 11 runs with all five kinds | The sums of the 27,516 points equal those of `merge_coverage.py`. `-j 1` and `-j 2` write the same bytes |
| The goals of `tb_top.u_dut` with `sources = ["rtl/**"]` against the template's own report, design and properties together | Equal: 822 of 1,180 lines, 584 of 635 branches and 13,026 of 15,458 toggles. For expressions and FSMs the report counts every row, and the rows that count here and those shown apart add up to its 1,742 of 2,929 and 8 of 11 |
| 30 runs of the template on two builds | The sums and the numbers of both builds are equal in the same way |
| A design of 12 lines with two runs, whose counts were worked out by hand | All six kinds have the expected counts: 7 of 8 lines, 6 of 7 branches, 3 of 4 terms, 8 of 14 toggles, 3 of 3 states and 3 of 4 arcs |
| One exclusion of the unreached term in that design | The goal went from 3 of 4 to 3 of 3, and the number before exclusions stayed 3 of 4 |
| 323 runs that copy the 11 files | `run --coverage` took 57 s and `run` 18 s. The largest process used 222 MB. `code.json` has 27 MB. `report` and `diff` took 2 to 3 s and `seeds` 12 s |
| A design with 930,782 points, of which 923,570 are toggles, four runs | `run --coverage` took 48 s and `run` 26 s. The largest process used 1.7 GB, and 2.3 GB in `seeds`. `code.json` has 195 MB. `report` took 5 s, `seeds` 17 s and `diff` 22 s |
| Another design, version or list of points, a file without code coverage, a source without a name, an undeclared or missing build, a failed run, a diagnostic case, a sum beyond 64 bits, damaged saved counts, a build with files of both simulators | Unit tests with files written by hand |
| A plan for Verilator before and after | The report and the summary are the same. In `code.json` a run without a readable manifest now has the simulator `unknown` instead of `verilator` |

Details that the proposal left open, and how they were settled:

- Runs of one build on different versions leave its code goals not measured, as for Verilator. The functional coverage judges them apart.
- One manifest serves both kinds of coverage, and its files are read once, also over the rounds of `--until-goals`.
- `sources` works for the goals of Verilator too. Two goals may have the same scope and kind when their sources differ.
- The summary puts the missed points of one source position into one line, as a declaration has two toggle points for each bit, and names up to 20 such places for each goal.
- `seeds` counts every point of the kinds in the table above, also outside the goals, as it does for Verilator.

At that revision the macOS check and the template's own manifests were open. See the macOS trial below. A design with thousands of FSM arcs remains open.

### Step K3

Implemented on 2026-12-24 in `54edc86`, and checked on the same system with the same versions.

| Checked | Result |
| --- | --- |
| [examples/fifo-coverage](../../examples/fifo-coverage/README.md), a plan without a runner, with `--until-goals --random-seeds --master-seed 7` | It reached its five goals in the fifth round, after 15 runs. `-j 1` and `-j 2` ran the same seeds in the same rounds and wrote the same bytes in `functional.json` and `code.json` |
| The same plan with the seeds 1 to 3 | Two of five goals, exit code 1. The missed points are those of a full FIFO |
| The nine runs of `local-functional-coverage` of the handbook (`7293e38`) as builds of a plan | The hits of every bin and the six goals equal those of step K1, which used a runner |
| The FIFO on `--tier=native` | The same counts as on the VM |
| A planted failure, a compile error, a scope that is not in the design, a diagnostic rerun with waveforms | Nothing of these runs is counted. The wrong scope gives `error` with the message of kirimasim |
| The options `--code-coverage` and `--coverage` in the plan | They are used, and the tool adds the others alone |
| A design outside the root of the regression, and a saved design loaded with `--load-sir` | Not measured, with the reason |
| A crash without a result file, a skipped test, a run without a coverage file, a runner that names its configuration like a build of the plan | Unit tests with a stand-in for kirimasim |
| The regressions of K1 and K2, and a plan for Verilator | The same bytes as before |

Details that the proposal left open, and how they were settled:

- The sums are made anew after each round. For 323 runs with 27,516 points this takes 0.3 s, so keeping them would not pay.
- A run gets the options only when a goal needs its coverage. The other tests of the plan run as before.
- A goal of a build that the plan gives to kirimasim has `origin` `build` in `functional.json`.
- The summary names the seed beside a problem with the evidence of an attempt, for all kinds of coverage. Before, the lines of several seeds were the same.

Not checked: macOS, a development build of kirimasim, and the Slurm backend with coverage.

## The template's own case files on macOS

2027-01-01. The [simulation runner](https://github.com/kurochan001/kirimasim-uvm-template/blob/e7a39e116419bd72f56842a022d79b0103d083a4/regress/runners/sim.py) at `e7a39e1164` now writes `coverage-cases.json`. I used an archive of that revision in a temporary directory. The checks used kirimasim-regress `5ee185cb0` with two workers and `3ac38773f` with six. SHA-256 matched the template lock for the macOS arm64 archive of kirimasim 0.7.4 (`52b90da9e`) and the UVM 2020.3.2 tree. From the configured template root, with those tools available, run the following command.

```sh
python3 scripts/dv.py regress --tag functional --jobs 6 --out work/trial --evidence
```

### Three levels of evidence

| Unit | Result |
| --- | --- |
| Regression job | 217 of 217 in `sim` passed, including the build check `b_num_sq`. All 27 in `evidence` passed. The driver returned 0. Its parent says `partial` because of the tag selection. |
| Manifest | 216 simulation attempts supplied 216 manifests. The build check had none. The histogram by manifest size was 197 singles, 3 pairs and 4 each of sizes 6, 7, 8 and 9. |
| Simulation case | 323 of 323 passed. All were functional. The reader checked the relative path and coverage hash in each case. |

The generated plan declares the manifest and has no item goal. In the first trial the harness tried to read `sim/coverage/functional.json` anyway and stopped on its absence after the driver completed. The separate check read the files in the attempt directories while the trial was still available. For each configuration I summed the counters of every group from passing cases. I used 100% per group for inspection. No DUT hit requirement was added to the template.

| Configuration | Cases | Bins hit / eligible | Groups at 100% / checked |
| --- | ---: | ---: | ---: |
| `cmd_dma` | 188 | 704/720 | 22/25 |
| `cmd_dma_4sq` | 39 | 795/891 | 9/25 |
| `cmd_dma_1sq` | 32 | 590/687 | 11/25 |
| `cmd_dma_3sq` | 32 | 696/779 | 11/25 |
| `cmd_dma_default` | 32 | 635/720 | 10/25 |

Two configurations had the same catalogue and different counts. Keeping the configuration in the measurement key matters here. The case totals above count each run once. Hits across configurations have different denominators.

### Reading the same outputs with a required goal

The single-case command passed `--test t_smoke --seed 1` to `regress/runners/sim.py`. The two-case command passed `--test t_smoke t_commands --seed 1`. I supplied `--out` in each and fed the unedited runner outputs to `run --coverage`. For `tb_top.u_dut.u_state_checker.cg_arbiter` with a goal of 20%, the first gave 0/19 and exit 1, the pair 4/19 and exit 0. The trial kept the original test verdict and judged the goal on each copy. Only copies were modified in the negative checks. Marking the second case as a failure or as diagnostic restored 0/19. Changing the referenced coverage bytes, giving a parent path or dropping the manifest made the goal unavailable. All five returned 1.

### Checking a required goal on every available manifest

The second functional run used six workers and regress `005c73628`. The driver returned 1 after 3379 seconds. Of 217 jobs, 216 passed and `s_wrap_3sq` reached its 25-minute limit. All 27 evidence jobs passed. The parent recorded 322 passing simulations. The timed-out job had no completed manifest. Its two cases explain the difference between the 323 cases of the completed trial and the 321 credited here. A check script expecting 216 manifests stopped on that discrepancy. The evidence below comes from the 215 complete manifests that I read separately.

To repeat the reader check, copy each primary attempt's `out` tree under a fresh script test's output. Keep the paths, the simulator results and the manifest bytes. Preserve one script test per manifest. Put the tests under one item, using `functional_coverage = { manifest = "coverage-cases.json" }` on each. Give the item this probe goal.

```toml
coverage = { goals = [{ group = "tb_top.u_dut.u_state_checker.cg_arbiter", percent = 1 }] }
```

I ran `run --coverage -j 4` with reader `384d2e621`. All 215 copies passed. The saved file had 215 observations, 321 eligible cases, four point sets and no collection errors. All five configurations met this small goal. The 1% threshold tests the handoff. The figures below refer to this group alone.

| Configuration | Hits / eligible bins |
| --- | ---: |
| `cmd_dma` | 19/19 |
| `cmd_dma_4sq` | 138/141 |
| `cmd_dma_1sq` | 6/6 |
| `cmd_dma_3sq` | 54/54 |
| `cmd_dma_default` | 19/19 |

During this run I checked four of the native merged configurations with the pinned template's `scripts/cov_report.py` counting function. Both readers got the same hit count and denominator for each configuration in that subset. In `cmd_dma` the default bin received 744 hits and stayed outside 704/720. The earlier warning about how [template issue 8](https://github.com/kurochan001/kirimasim-uvm-template/issues/8) affects the denominator applies to older reports.

### Reading the parent and replaying a small subset

I used `--tag smoke --jobs 3` in place of the functional selection and omitted `--evidence` with regress `384d2e621`. Eleven simulation jobs and eleven cases passed in 41 seconds. The template's parent describes the selection as partial. The following commands ran from the temporary template directory.

```sh
kirimasim-regress triage --parts work/trial --json
kirimasim-regress diff work/trial/sim work/trial/sim --json
kirimasim-regress seeds work/trial/sim --json
```

All three returned 0. Triage saw a complete simulation part, no failure groups and two unselected parts. Comparing the simulation directory to itself gave zero verdict changes and zero coverage changes. The seed reader ranked eleven passing cases. Repeating the goal check above with the eleven manifests gave 9/19 and exit 0. `report` returned 0 on the separate directory. All 122 original files retained their SHA-256 values after each read.

This verifies the functional selection, its evidence stage, the manifest reader and a goal in five configurations. The formal stage and a nightly run containing every tag remain open. On this machine use two workers as the reference until the long wrap tests have been timed under the intended CI load.

## DDR on macOS, pinned and candidate readers

2027-01-01. I used the [DDR plan at `6fb86044a`](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/6fb86044ababbdbfd36dc9e150e9c5ebe689586c/vplan/ddr_mc_items.toml) and [its runner](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/6fb86044ababbdbfd36dc9e150e9c5ebe689586c/regress/runners/sim.py) from one clean temporary checkout. I ran the functional selection with [the pinned reader](https://github.com/kurochan001/kirimasim-regress/commit/ee3f6afd4d00bf41ddd6d32b182d6ed1f7880e13) and then with [the candidate](https://github.com/kurochan001/kirimasim-regress/commit/8046b40fedb28259296bfe3ac1f110d10b00b6a4). Each used its own output directory. The scheduler used three jobs per run on the same arm64 Mac. The two runs overlapped. Use the [tool lock](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/6fb86044ababbdbfd36dc9e150e9c5ebe689586c/tools.lock.json) to set `KIRIMASIM` and `UVM_HOME`. The installed executable identified itself as kirimasim 0.7.5 at `632a8c0b9fe9`. The SHA-256 of the UVM 2020.3.2 tree matched. Both runs used the same merge tool from the simulator commit in the lock. The archive SHA-256 of the simulator is not confirmed. Compare the original download with the lock.

Point `KIRIMA_TOOLS` at the directory containing the simulator checkout and the chosen copy of regress. From the DDR root run the first command with the pin. Switch the reader before the second command. Keep the plan's seeds.

```sh
python3 scripts/dv.py regress --tag functional --jobs 3 --out work/pin
python3 scripts/dv.py regress --tag functional --jobs 3 --out work/candidate
```

### What passed

Each command returned 0. All 153 first attempts of 75 tests passed. The 61 selected items passed. The parent marked the selection partial. The 45 items without a run and six unselected items stay outside the pass count. The 148 single simulations and two jobs of five cases give 158 simulations. Three other jobs supplied no simulation result.

The two runs agreed on item, test, seed, attempt and verdict. The SHA-256 of each of the 158 coverage files matched its counterpart at the same relative path. Using the candidate, I ran the following checks. Both returned 0. The parent reader found 153 simulation jobs and no failure group. The other two parts were unselected. The comparison found zero verdict changes. The SHA-256 values of all 1,996 files under the two output roots stayed the same.

```sh
kirimasim-regress triage --parts work/candidate --earlier work/pin --json
kirimasim-regress diff work/pin/sim work/candidate/sim --json
```

### Which bins and lines count

The [DDR counter](https://github.com/kurochan001/kirimasim-uvm-ddr/blob/6fb86044ababbdbfd36dc9e150e9c5ebe689586c/scripts/cov_report.py) includes the default bin `cp_strb.others` in the group `transfers`. Its hit counts were 158, 0 and 0 in the order below. It contributes one hit bin only in the first row. The [regress reader](../../src/kirimasim_regress/run/kirimasim_coverage.py) leaves the default outside the target on every build. A separate sum of the non-default hits against each bin's threshold matched all 18 group goals. Keep the builds apart.

| Build | Cases | DDR bins | Regress bins | Lines | Branches | Toggles |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `ddr_mc` | 148 | 105/131 | 104/130 | 1,350/1,362 | 918/932 | 21,180/21,906 |
| `ddr_mc_q4` | 5 | 66/131 | 66/130 | 1,276/1,318 | 858/908 | 16,047/20,354 |
| `ddr_mc_q16` | 5 | 66/131 | 66/130 | 1,408/1,450 | 930/980 | 20,389/25,010 |

The last three columns use every measured point in the DUT scope `tb_ddr_mc.u_dut`. I checked all nine counts against the merged simulator files. Add the DDR report's design and property rows for this comparison. In the first build 898/901 design lines and 452/461 property lines account for 1,350/1,362.

### Repeat the coverage and transfer checks

DDR's runner left result files without case manifests. I added an index to copies of the candidate files for this check. Use one script test per primary job with simulation evidence. Recreate its output layout in the script's `--out` directory. Preserve `result.json` and `coverage.json` byte for byte. List each passing `run.json` once in `cases.json` with the [case schema](#details-of-the-recommended-choices). Use its build for `configuration`, its test for `case`, `functional` for `kind`, `pass` for `result` and the relative path to `result.json` for `run`.

Set `functional_coverage` and `code_coverage` to that manifest, listing the case builds on the latter. Put the tests under one item. Set a probe of 100% on each of the six group types and on line, branch and toggle for each build's measured scope. Use `run --coverage` once on the entire selection and then with `--shard 1/3`, `2/3` and `3/3` in separate runs.

The reader saw 150 primary jobs and 158 eligible cases. I zipped the three outputs separately and removed the original output directories. I extracted the archives in fresh directories and [combined them](regression-shards-proposal.md#combining-worker-directories) in order 3, 2, 1. Each worker supplied 50 jobs. Both the ordinary run and the merge returned 1 because some probe goals missed 100%. These thresholds belong to the replay only. All 150 jobs passed in each, and `diff` found the same measurements on all 27 goals. `report --generic` returned 0. The workbook's 18 group counts and nine RTL counts matched the saved JSON.

This was a local transfer of saved evidence. Testing between hosts, an upstream manifest writer in DDR and a formal regression remain open. Try the same transfer between two CI workers and repeat the selection when the runner supplies its own case manifests.

### A missing case and a passing diagnostic

I used the five cases of the depth-16 job in a separate reader probe. I set a 1% goal on the transfer group and a 1% line goal. A small script copied the files and saved the index above. In the third trial it printed a failure and returned 1 on the first attempt. It copied the same files and returned 0 when given `--diagnostic` through `wave_arg` and `--wave-rerun`. This injected failure tests how the reader credits evidence. It does not describe a failing DDR simulation.

| Candidate input | Primary and diagnostic | Group | Line | Run exit |
| --- | --- | --- | --- | ---: |
| All five results | Pass | 18/45 | 1,408/1,450 | 0 |
| Omit the last case's `result.json` and keep the index | Pass | Not measured | Not measured | 1 |
| Inject the failure on the first attempt only | Fail, then pass | Not measured | Not measured | 1 |

The pin expects a different manifest. It returned 1 even on the intact copy. The candidate named the missing file, preserved four readable cases and withheld both goals. Neither the failed primary nor its diagnostic earned a hit. JUnit saved two attempts with one failure. I repeated the three trials with one worker and `merge`. The combined verdicts matched the ordinary ones. The worker returned 0 on the missing-file probe. The merger evaluated the goals and returned 1. On the combined failure `triage` found one group and `run --rerun` selected only the failed primary. A diagnostic waveform from DDR's runner is still unconfirmed. Repeat with a runner that accepts a waveform option and examine the saved waveform of the second attempt.
