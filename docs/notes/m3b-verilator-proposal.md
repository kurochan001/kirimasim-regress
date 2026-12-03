# M3b proposal for Verilator functional coverage

[日本語](m3b-verilator-proposal.ja.md)

This proposal covers the Verilator part of [M3b](../PLAN.md#milestones). The separate kirimasim adapter needs P5.5 and P10 M2b. At kirimasim `d9d77154`, the coverage model and JSON format are still unwritten. [kirimasim coverage specification](https://github.com/kurochan001/kirimasim/blob/d9d771544d5579a976824dc7eb6d4f119ba50a24/docs/spec/ASSERTION_COVERAGE_SPEC.md)

The maintainer authorized the recommended choices for the work on 2026-12-04. This approval applies to the recommendation in `66f1a94`.

## Choices

- Use the runner's reported percentages. This is simple, but the same percentages can hide different missing bins, and it gives no counters to check a merge.
- Use `verilator_coverage --write-info`. This is a supported export, but it loses point labels that are needed to distinguish coverpoints and bins.
- Read the native files with the Verilator version recorded by the runner. Use `verilator_coverage --write` for merges and check the result against the input counters. This is the recommendation. [Verilator coverage tool](https://verilator.org/guide/latest/exe_verilator_coverage.html)

## Evidence checked

- The corpus at `2a9aa2f` has a covergroup example with passing and deliberately incomplete cases. Its saved Verilator 5.052 data names bins under `bin`. An original covergroup and cover-property fixture on 5.054 produced `B` for bins and `user` records for cover statements. Both files start with `# SystemC::Coverage-3`. [Corpus example](https://github.com/kurochan001/lsi-verification-method/tree/2a9aa2f08957180e40279b2d0c47845e77c9c3f2/examples/local-functional-coverage)
- With 5.054, two runs of that fixture reached opposite bins. `verilator_coverage --write` kept both bins and the assertion cover record and summed their counters.

## Recommended input and rules

- Runner scripts opt in with `functional_coverage = { manifest = "functional-cases.json" }`. The Excel and CSV field `Functional coverage` takes the same path relative to the attempt's `out/`. The manifest is `kirimasim-regress.functional-cases/1`. It gives `simulator`, the output of `verilator --version` as `version`, and `cases` with each `configuration`, `case`, `kind`, `result`, `database` and `fingerprint`. Case kind and result use the M3a vocabulary. Each database is a relative path in `out/`. The fingerprint is a SHA-256 supplied by the runner for the effective build and measurement settings. Preserve each source path, record errors and reject escaping paths and duplicates within a configuration.
- The reader accepts 5.052 and 5.054. Normalize the bin key and retain instance, label, source and count. Do not equate different instances or combine simulator versions. A covergroup denominator is the points in its declared group instance. A cover statement is a separate `user` point with its full hierarchy. Reject unknown or malformed layouts and report their version.
- The `coverage.goals` array can contain `{ group = "goal_tb.checks", percent = 100 }` or `{ cover = "goal_tb.observed", hits = 1 }` alongside named log goals. `group` names the instance prefix in the native hierarchy. `cover` names the full user-point hierarchy. Both accept `over = "item"`, `"test"` or `"run"`, defaulting to `item`. A byte-stable saved plan can still use the legacy semicolon list for named log goals.
- Count only passing functional cases from primary passing attempts. Check each configuration and scope separately. Only combine cases with identical version, fingerprint and point identities. Keep other observations for diagnosis. Resolve the merge command as `verilator_coverage` on the path, or from `[simulator.verilator] coverage_command` in the local settings. Its release must match the database release. A single input can be read directly. An invalid or absent passing source, incompatible point set or failed merge makes its scope unmeasured.
- Use `run --coverage` and preserve the log coverage file. Write a separate `coverage/functional.json` with the plan digest, measured points, their counters, the required goals and their evidence. Show missing points, denominators and errors in the summary and an Excel functional coverage sheet. Regeneration reads the saved results. Missed and unmeasured goals give exit 1. Individual attempt verdicts and JUnit retain their original results.

## Implementation order and acceptance

- First implement and check the versioned Verilator reader and verified merge. Compare actual native files from both versions. Cover zero counts, malformed input, duplicate points, unsupported versions and mismatched point sets. Use original tests and keep the source databases.
- Then connect the runner manifest, required goals and saved report to the normal regression commands. Test item, test and run scopes. Verify Excel regeneration and that a passing diagnostic case cannot satisfy a required goal.
- Compare named bin counts against saved evidence for `local-functional-coverage`. Check the requirement of 24 bins per run for `local-uvm-random` when those records are available. Record the version and any layouts that are not measured. Keep code coverage and its exclusions for M3c.

## Not confirmed

- The full range of Verilator designs and database layouts. Check more fixtures before accepting another version or another layout.
- The kirimasim functional coverage JSON and its merge rule. Check the finished P5.5 and P10 M2b specifications and outputs before proposing that adapter.
