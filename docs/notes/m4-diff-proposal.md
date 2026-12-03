# M4 proposal for comparing saved regressions

[日本語](m4-diff-proposal.ja.md)

This is the history comparison part of [M4](../PLAN.md#milestones). A later proposal will define reruns and the seed search budget.

The maintainer's prior authorization of the recommended choices for the work on 2026-12-04 applies to `3fed65b`.

## Choices

- Compare the summary or Excel output. This would depend on their presentation and could lose the original attempt or the identity of a coverage point.
- Compare the saved plan, regression record, results and coverage evidence. This is the recommendation. Read both regressions without altering them or starting tests.

## Recommended comparison

- `diff <earlier> <later>` prints a short report. `--json` writes `kirimasim-regress.diff/1` to standard output. Exit 0 means the comparison was produced, including when differences exist. Invalid evidence gives exit 2 and an I/O error gives exit 1.
- Match primary test attempts by item, test and seed. Show changed verdicts and attempts present on only one side. Report interrupted runs and partial selections so that a missing record from one of them is visible as missing evidence. In each regression, keep diagnostic attempts beside their primary attempt and report an outcome disagreement without crediting the diagnostic as the primary result.
- Report a same-seed discrepancy only for a real seed, with matching plan digests, simulator and version, settings file content and recorded design fingerprints. Missing proof gives an unverified verdict change. Older regressions can still be compared. They may lack design fingerprints or reliable versions for runner scripts.
- Compare coverage goal evidence of each kind separately. Pair compatible configuration and scope keys, show the two sets of counters and say whether their measurements may be compared. Functional and RTL coverage need matching fingerprints, versions and point identities. RTL coverage also needs the same exclusions and denominator. Named log goals without a design fingerprint can show their saved statuses with comparability unverified. Do not add different coverage kinds or different point sets together.

## Acceptance

- Compare an original failed seed with a passing diagnostic retry, and with a later primary pass. Check a mismatch with complete provenance, a verdict change with absent and with different provenance, and an incomplete selection. Confirm both input directories are unchanged.
- Compare matching measurement scopes and different point sets, denominator changes, exclusions and measurement versions. Hand-check the printed status and the JSON record against an original small fixture and the cases described by the corpus at `2a9aa2f`. [Corpus history example](https://github.com/kurochan001/lsi-verification-method/tree/2a9aa2f08957180e40279b2d0c47845e77c9c3f2/examples/local-closure-trend)

## Not confirmed

- A format for obtaining complete design fingerprints and simulator versions from arbitrary runner scripts. The history comparison preserves the distinction between recorded and missing provenance. Propose the producer separately.
