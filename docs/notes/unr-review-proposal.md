# Proposal for kirimasim coverage and UNR exclusions

2026-12-18 · [Development plan](../PLAN.md) · [UNR requests G1 and G2](https://github.com/kurochan001/kirimasim-unr/blob/main/docs/development-priorities.ja.md)

## Choice

One option keeps M8 results for reference and lets a person enter exclusions in the plan as today. The other also checks the evidence at regression time. We recommend the second option to detect stale proofs applied to a different design.

## Checks for M3 and M8

1. For M3b and M3c, follow the [kirimasim output specification at `caab657b`](https://github.com/kurochan001/kirimasim/blob/caab657b873dd7238a643f0e3f887c5943a5c87f/docs/spec/ASSERTION_COVERAGE_SPEC.md). Merge only passing primary runs of the same design and measurement settings. Verify each sum, preserve the original counters and keep simulators separate.
2. For G1, retain M8's `kirimasim-regress.formal/1`. The status `unreached` covers only the stated depth. Keep formal witnesses out of primary hit counts and a proof of unreachability separate from approval to exclude.
3. For G2, treat `PENDING` entries in `review-candidates.json` as references. Check only exclusions a person entered in the plan. Verify build, point, reason, evidence and approver. Suspend the exclusion for review if RTL, assumptions, measurement definitions or checker versions change, evidence is missing or a run hits the point.

## Acceptance and open question

Use [UNR case C05](https://github.com/kurochan001/kirimasim-unr/blob/main/docs/acceptance.ja.md). The raw count is 8/10. The adjusted count stays at 8/10 for a candidate, becomes 8/9 after approval of one missed point and returns to 8/10 when approval expires. Show both counts and verify them again after regenerating the report from saved results.

Whether existing exclusion fields suffice to check point identity and evidence hashes is unconfirmed. Use real output to test a different branch on the same line and altered evidence for false matches. Propose any format change separately.
