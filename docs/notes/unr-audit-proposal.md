# Recheck a reviewed exclusion against UNR and this regression

[日本語](unr-audit-proposal.ja.md) · 2027-01-01 · [G1 and G2](unr-review-proposal.md) · [Issue 13](https://github.com/kurochan001/kirimasim-regress/issues/13)

## Evidence

With ten lines and eight hits the six plan fields alone gave 8/9 even when the named evidence was missing. A later hit gave raw 9/10 and adjusted 8/9. An ordinary evidence field is a reference for the reviewer.

## Choices

A. Use the [development version of UNR](https://github.com/kurochan001/kirimasim-unr/blob/9052cedfda/docs/example-u5/README.md) as an optional external checker. Keep the six fields. Reserve the evidence form `reviewed/manifest.json#sha256=<digest>&point_key=<key>`. Supply the directory above `reviewed` and `current` on `run --unr-review DIR`. Pass the exclusion row and a private copy of the current raw measurement to `kirimasim-unr audit`. Apply the row only on success with MATCHED for this build, kind, point and digest. Record the decision and explain a suspension in the saved measurement and reports.

B. Implement the proof bundle reader here. Each change to the proof format then needs two readers to agree.

C. Continue manual checks alone. A missed review can change the regression verdict.

We recommend A. A person supplies the reviewed row. A candidate alone has no effect. Keep ordinary evidence and M8 as they are. This adds a run option, an evidence convention and optional decision records in M3. The plan cannot choose an executable.

## Acceptance

Check 8/10 before review, 8/9 after one valid review, and 8/10 again on expiry. Change a branch on the same line, an input and a proof. Try a hit, a partial run, an interrupted run and an unavailable or inconsistent checker. Repeat a report without the checker. The developer checkout offers the command. Availability in a released UNR and the currency of the analysis selected by the operator are open.

## Decision

2027-01-01. The maintainer delegated the recommended choice for this work period. Adopt A for issue 13. Each project still needs a human decision for each exclusion.
