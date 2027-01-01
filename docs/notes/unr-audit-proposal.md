# Recheck a reviewed exclusion against UNR and this regression

[日本語](unr-audit-proposal.ja.md) · 2027-01-01 · [G1 and G2](unr-review-proposal.md) · [Issue 13](https://github.com/kurochan001/kirimasim-regress/issues/13)

## Evidence

With ten lines and eight hits the six plan fields alone gave 8/9 even when the named evidence was missing. A later hit gave raw 9/10 and adjusted 8/9. An ordinary evidence field is a reference for the reviewer.

## Choices

A. Use the development version of UNR as an optional external checker. Keep the six fields. Reserve the evidence form `reviewed/manifest.json#sha256=<digest>&point_key=<key>`. Supply the directory above `reviewed` and `current` on `run --unr-review DIR`. Pass the exclusion row and a private copy of the current raw measurement to `kirimasim-unr audit`. Apply the row only on success with MATCHED for this build, kind, point and digest. Record the decision and explain a suspension in the saved measurement and reports.

B. Implement the proof bundle reader here. Each change to the proof format then needs two readers to agree.

C. Continue manual checks alone. A missed review can change the regression verdict.

We recommend A. A person supplies the reviewed row. A candidate alone has no effect. Keep ordinary evidence and M8 as they are. This adds a run option, an evidence convention and optional decision records in M3. The plan cannot choose an executable.

## Acceptance

Check 8/10 before review, 8/9 after one valid review, and 8/10 again on expiry. Change a branch on the same line, an input and a proof. Try a hit, a partial run, an interrupted run and an unavailable or inconsistent checker. Repeat a report without the checker. The developer checkout offers the command. Availability in a released UNR and the currency of the analysis selected by the operator are open.

## Decision

2027-01-01. The maintainer delegated the recommended choice for this work period. Adopt A for issue 13. Each project still needs a human decision for each exclusion.

## Checks and operation

Use a checker with the audit command on PATH. The trial used the local development checkout of kirimasim-unr at `9052cedfda`, including the audit interface documented in `docs/example-u5/README.md`. Its main branch at `aa35287f` lacked that command. The check runs only when the operator gives the option.

1. Keep the reviewed analysis in `DIR/reviewed`. Reanalyze the current design, assumptions and measurement conditions into `DIR/current`. Keep both trees stable throughout the run. The person running the regression selects the current analysis.
2. After review, enter the six fields of one `[[coverage.exclude]]` row. Copy the build of the measurement, the kind and full point from the candidate's `regress` record. Enter the reason and actual reviewer. Use `reviewed/manifest.json#sha256=<digest>&point_key=<key>` for evidence. Substitute the SHA-256 of the reviewed manifest bytes and the candidate's point key, each 64 lowercase hexadecimal digits. A changed evidence file requires another review.
3. Run `kirimasim-regress run plan.toml --coverage --unr-review DIR --out checked`. The checker reads temporary JSON for the row in DIR and the coverage in a private directory. Allow write access to DIR. A missing directory, absent option, damaged binding, unavailable checker, timeout after 60 seconds, RECHECK, incomplete measurement or hit leaves that point in the counts. The ordinary coverage threshold determines the exit status.
4. Read the raw and adjusted counts, decision and reason in `summary.md`, `coverage/code.json` and the RTL coverage sheet. The optional `reviews` array of a measurement holds the plan row plus `decision` (applied or suspended) and `detail`. Only applied exclusions appear in `exclusions`. The saved decision describes that run. `report checked` reads it without access to either analysis. A fresh run checks again.

## Acceptance record

On macOS arm64, the UNR development CLI read two synthetic analysis bundles and the regression's own saved counters. Eight hits among ten line points gave 8/10. A fixture row with a matching manifest gave 8/9 and met the 87% goal. A changed model key, a different ordinal on the same source line and damaged evidence each restored 8/10 and missed the goal. Restoring the inputs gave 8/9. A separate regression test checks the case of a hit, 9/10, and reads the workbook after a report rebuild. The bundles use example verdicts. A full proof run and use on a team's approved design remain open.
