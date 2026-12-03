# M3c proposal for RTL code coverage

[日本語](m3c-proposal.ja.md)

This proposal covers [M3c](../PLAN.md#milestones). The first adapter reads RTL counters from Verilator 5.052. The corpus uses this release for its code coverage example. [Corpus example](https://github.com/kurochan001/lsi-verification-method/tree/2a9aa2f08957180e40279b2d0c47845e77c9c3f2/examples/local-code-coverage)

The maintainer's prior authorization of the recommended choices for the work on 2026-12-04 applies to `e8c9d4c`.

## Choices

- Import a percentage for each kind. This loses the point identities and makes an exclusion hard to audit.
- Report the native files with their points, then apply exclusions from the plan and show both denominators. This is the recommendation. Use `verilator_coverage --write` and verify every merged counter. [Verilator coverage tool](https://verilator.org/guide/latest/exe_verilator_coverage.html)

## Evidence checked

- The saved `local-code-coverage` example at `2a9aa2f` has `line`, `branch`, `expr`, `toggle`, `fsm_state` and `fsm_arc` records. The 8-bit and 16-bit configurations have 159 and 239 native points. Each has two documented exclusions. `TOP` contains the RTL records under `TOP.command_unit` and the FSM records under `TOP.TOP`.
- Four passing databases per configuration were merged with Verilator 5.052. Every raw counter matched the independent sum and the saved merged database. The case with wrong output data was marked as diagnostic by the corpus and contributes no counters.

## Recommended input and rules

- Use `[[coverage.code]]` with `build`, `scope` and one or more of `line`, `branch`, `expr`, `toggle`, `fsm_state`, `fsm_arc`. Each kind gives a percentage greater than zero and at most 100. Use `coverage` and `exclusions` sheets in Excel and corresponding sibling CSV files. Match the exact hierarchy or its descendants. The denominator is the instrumented native points in each kind and scope.
- A runner declares `code_coverage = { manifest = "code-cases.json", builds = ["width8"] }`. The Code coverage column takes this table in JSON syntax. The manifest is `kirimasim-regress.code-cases/1`. It uses the case fields and Verilator version of the functional manifest and adds `source_root` to normalize absolute source paths. Its case `configuration` identifies the declared coverage build. A coverage build may be a direct build name or a named runner configuration. The initial reader gets databases from runners.
- Use a stable point identifier derived from the complete native metadata and the source relative to the declared root. Retain the source path, line, kind, hierarchy and label for review. With `[[coverage.exclude]]`, name `build`, `kind`, `point`, `reason`, `evidence` and `approved_by`. The point identifier is printed in saved results and in the report. An exclusion applies only to the matching point of the declared build and kind. Reject unknown and duplicate exclusions for an evaluated build. Do not give credit to excluded points or to empty denominators.
- Count passing functional cases from passing primary attempts. For each build require one version, one design and measurement fingerprint, and identical point sets. Retain each raw observation. Apply the exclusions after the merge. Use the existing `verilator_coverage` setting with the database version. A missed goal, unusable source or unmeasured required kind gives exit 1 while individual attempt verdicts stay in the result records and JUnit. A partial run checks the builds of selected tests and identifies unselected code builds in its evidence.
- Save `coverage/code.json` with the plan digest, point counters, exclusions and evidence. Report the raw and applicable counts and the unmatched or unmeasured points in Markdown and in an Excel RTL coverage sheet. Regenerate the report from the saved result.

## Implementation order and acceptance

- Implement the Verilator code point reader, verified merge and comparison with the saved `local-code-coverage` databases. Check point identity, source scope, empty sets and both configurations. Test that the two exclusions change the denominators as documented.
- Connect the code goals, runner manifests and report to `run --coverage` and `report`. Check CSV and Excel plan copies, a missing database and an unmeasured kind. Verify that a diagnostic database and a different build cannot fill a missing point.

## Not confirmed

- The native code formats of versions other than 5.052. A later adapter update can support a release once the example and an independent point inventory have been checked with it.
- The design coverage file proposed for kirimasim P12. This milestone tests the Verilator path. [Plan dependency](../PLAN.md#what-this-tool-asks-of-a-code-coverage-in-kirimasim)
