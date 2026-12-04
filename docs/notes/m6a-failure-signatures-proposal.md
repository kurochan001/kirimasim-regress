# M6a proposal for grouping failure signatures

[日本語](m6a-failure-signatures-proposal.ja.md)

The failure triage example at `2a9aa2f` shows that an RTL fault and a reference-model error can stop at the same comparison. The first grouping reports symptoms. A person can inspect the evidence to determine the cause. [Corpus example](https://github.com/kurochan001/lsi-verification-method/blob/2a9aa2f08957180e40279b2d0c47845e77c9c3f2/examples/local-failure-triage/README.md)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `33c61c2`.

## Choices

- Group exact first-error strings. Differences in time, counters and file locations would split repeated symptoms.
- Normalize incidental values and group primary failures by their recorded class and symptom. Keep the original messages and link a representative attempt. This is the recommendation.

## Recommended interface

- `triage <directory> [--earlier <directory>] [--json]` reads saved regressions. `--earlier` may be repeated to look across a set of earlier runs. The JSON schema is `kirimasim-regress.triage/1`. Each group reports a stable ID, class, count in the current regression, the first occurrence found in the supplied evidence, and a representative attempt from the current regression.
- Primary failures, known failures, errors and timeouts are grouped using the first error, or the reason when the first error is absent. Use stable class and known-issue information as part of the signature. Group each failed build once and keep the dependent results in the detailed failure list. Diagnostic attempts stay available for inspection.
- Apply the plan's optional `triage.signature_rules`, then replace paths, time values, standalone numbers and instance indices with placeholders, and normalize whitespace. Each optional rule has a regular expression `pattern` and a `replacement`. TOML and JSON use the plan's `triage` table. The workbook or CSV about table accepts the same rule array as JSON in `triage.signature_rules`.
- The Excel report adds a Failure groups sheet when there are groups in the saved regression. Each row includes the first observed time, representative attempt and log path when available. The detailed failure rows remain available.

## Acceptance

- Group attempts with different roots, counts and times under one symptom. Retain other failure classes, known issues and unrelated symptoms. Check the earliest appearance from supplied reports and the representative's raw evidence.
- Exercise a plan-specific normalization rule through Excel export, and check that a passing diagnostic attempt leaves the primary failure visible. Check report regeneration on the current and an older saved result.

## Not confirmed

- A symptom's cause without inspection of the stored evidence. Use the grouped attempts as the set to investigate.

## Corpus acceptance

On 2026-12-04 Verilator 5.052 ran lsi-verification-method's `local-failure-triage` at `2a9aa2f`, smoke profile and seed 17. The corpus passed all 14 checks. Three recorded executions were replayed through a regression plan. `triage` and Excel grouped both `CHECK_FAIL TRIAGE_COMPARE` failures together and kept the timed-out attempt as a separate group.

For the RTL mutation and the bad reference value, the failure and corrected runs used byte-identical vectors. Against the corrected RTL run, `wave-diff` first found `TOP.top.pend` changing from 1 to 0 at 45 ns. In the bad-reference run the selected pending and expected signals agreed through the comparison extent at 45 ns, and the report recorded incomplete observations. The original log and the corpus's independent oracle identified the reference error.
