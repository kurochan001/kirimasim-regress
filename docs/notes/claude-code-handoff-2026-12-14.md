# Handoff for Claude Code, 2026-12-14: equivalence checking and kirimasim's coverage

[日本語](claude-code-handoff-2026-12-14.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

Written on 2026-12-14 at the maintainer's request, at commit `0ff3547`, by a Claude Fable 5.2 session in a cloud workspace that ran no simulator and no formal tool. The session reviewed the kirimasim series for what practical SoC verification needs, and the maintainer asked that the work be handed to Claude Code. This note lists work; it changes neither the plan nor a rule. The rules are [AGENTS.md](../../AGENTS.md) and [CONTRIBUTING.md](../../CONTRIBUTING.md).

## What the review found

The review named four items for the series. Two of them have work here.

| Item | Aim | Work in this repository |
| --- | --- | --- |
| A1 | Formal checks of multi-bit blocks, and unbounded proofs, inside what the series has confirmed | None. The formal checkers have their own notes |
| A2 | Equivalence checks as items of the verification plan, in the same report as simulation | Below |
| A3 | Assertions on several clocks in kirimasim | None |
| A4 | Coverage measured by kirimasim in the report, with expressions and FSMs counted | Below |

Each repository of the series that has work carries a note of this date: `docs/notes/claude-code-handoff-2026-12-14` in kirimasim, kirimasim-unr, kirimasim-formal-native and kirimasim-formal-tests, and `kirima/handoff-2026-12-14.ja.md` in kirimasim-formal.

## Rules for both items

- Each item starts with a proposal in `docs/notes/`, in English and Japanese. Write it, stop, and ask the maintainer.
- Before writing about kirimasim or lsi-verification-handbook, fetch it, read the file again, and name the commit. The numbers below are those of 2026-12-14.
- A new tool or dependency waits for the maintainer. Look up its version and licence at its official source. What cannot be looked up is "not confirmed", with a way to check it.
- Copy no file of another repository. Clone it outside this one and pass paths to commands.
- A report says what ran and what it printed, what did not run, and what is not confirmed.

## A2: equivalence checks in the plan and in the report

### State

- M8 is in `main` since 2026-12-14 (`0ff3547`). A runner test declares its formal manifest and its rules, and the report has a sheet `Formal`.
- The acceptance of M8 ran 27 formal jobs of lsi-verification-handbook `7293e38` with `-j 1` and with `-j 2`. The 384 checks had the same statuses in both runs.
- That acceptance did not run the Slurm backend, `local-liveness` (it needs OSS CAD Suite) or EQY.
- The M8 note records that `pip` found no package `yowasp-eqy` on 2026-12-12, and that the way to install EQY is decided when the first equivalence check needs it.
- The corpus has two equivalence examples: `local-equivalence` (two FIFOs, with SBY) and `local-lec-netlist` (RTL against the netlists after synthesis, scan insertion and an ECO, with Yosys).
- kirimasim-formal is a fork of InFormal, whose documents describe a command for sequential and combinational equivalence. The series has not run it. The note in that repository asks for the investigation.

### What to do

1. Fetch `main`, read what came after `0ff3547`, run `tools/local_ci.py` and report its summary.
2. Compare the ways to get EQY: OSS CAD Suite, a build from source, and not taking it in. For each, look up the version, the licence and the operating systems at the official source.
3. Find out whether `local-lec-netlist` needs EQY, or whether what it does with Yosys is enough.
4. Write the proposal. It gives the choice for EQY, the conditions for running `local-liveness` and the Slurm backend, an example plan with the two kinds of equivalence items (RTL against RTL, and RTL against a netlist) with the `kind` and `status` of `formal.json` that each uses, and how the report shows an item that both simulation and an equivalence check confirmed.
5. Stop and ask.

### Questions for the maintainer

1. EQY: take it in now and by which way, or stay with SBY and Yosys. The recommendation follows step 3.
2. Whether the equivalence command of the fork becomes a second route. Recommended: finish the route of M8 first, and decide after the investigation in the fork.

## A4: an adapter that reads kirimasim's coverage

### State

- `run --coverage` sums named log goals (M3a), Verilator's functional coverage (M3b) and the RTL code coverage of Verilator 5.052 (M3c).
- The README and the plan say that kirimasim's functional coverage waits for its public output. The plan names P5.5 and P10 M2b of kirimasim.
- kirimasim `5ddda733` writes a coverage file of schema `kirimasim.coverage/1` with `--coverage=<file>`. Its specification (ASSERTION_COVERAGE_SPEC) describes the bins of coverpoints and crosses, the `cover` directives and, with `--code-coverage=line,branch` or `toggle`, the code points. P5.5 was completed in 0.5.0. Lines, branches and toggles are in `main`, after release 0.6.1. Whether "waits" still holds is not confirmed: step 2 checks it.
- kirimasim does not count expressions or FSMs yet (its P12 M4 and M5).
- kirimasim-unr sorts missed points and proposes exclusions for review. It applies none: exclusions are applied here.

### What to do

1. Where a current kirimasim can be built, run `local-functional-coverage` and `local-code-coverage` of the corpus with it and keep the coverage files. Where it cannot, say so in the report, and read the shape from kirimasim's specification and tests.
2. Sort what M3b and M3c wait for into what kirimasim has now and what it lacks.
3. Read kirimasim's rules for merging the files of several runs, for saturation and for points that were not measured.
4. Write the proposal of the adapter. It covers reading functional coverage and code coverage from `kirimasim.coverage/1`; a sum over seeds that agrees with kirimasim's merging rules; the same sheets as the Verilator adapter, with the tool and its version in a column, and no comparison of the numbers of two tools; points not measured, which count neither as reached nor as missed; expressions and FSMs as not measured until kirimasim writes them; exclusions that a person approves from the candidates of kirimasim-unr; and the corrections to the README and the plan.
5. Propose the acceptance: on `local-code-coverage` the merged counters equal the sum of the counters of the runs; on `local-functional-coverage` the sum over seeds equals one run that covers both; `-j 1` and `-j N` give the same result.
6. Stop and ask.

### Questions for the maintainer

1. When the adapter starts: now, with functional coverage, lines, branches and toggles (recommended, as the report then shows them without waiting for expressions and FSMs), or after P12 M4 and M5 of kirimasim.
2. Whether the adapter requires a released kirimasim or accepts a build of its `main`.

## Not in this note

- UVM and verification IP, the speed of large designs, debugging with waveforms, and Windows. The review ranked them below the four items.
- A change of the plan. Each proposal says what it would change.
