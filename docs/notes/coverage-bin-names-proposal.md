# Finding a missed bin by name and ordinal

[日本語](coverage-bin-names-proposal.ja.md) · [Issue 9](https://github.com/kurochan001/kirimasim-regress/issues/9) · [Family review](family-review-2026-12-31.md) · [M3](kirimasim-coverage-proposal.md)

2027-01-01 · In [check C.1](family-review-2026-12-31.md) two instances both missed `value[1]`. The design's name helps a test writer choose what to exercise.

## Decision

I recommend A. Settle storage and compatibility first. These are the limits of issue 9.

| Choice | Method | Consequence |
| --- | --- | --- |
| A | Save names for display per measurement | Old and named inputs can share one point set. The report works from saved evidence alone. |
| B | Use the name in point identity | Renaming a bin breaks comparison of past hits. |
| C | Find the raw files again at report time | Regressions that retain only the evidence lose the names. |

## Storage and display

I checked the [simulator specification](https://github.com/kurochan001/kirimasim/blob/60bc82113a605b32dc1a83643419ded4c89c52a6/docs/spec/ASSERTION_COVERAGE_SPEC.md#L249). The input is the optional `name` of a regular, cross or default bin in `kirimasim.coverage/1`. Instance names, directive names and point labels retain their meanings.

- Add an optional table `bin_name_sets` to the root of schema 2 of `coverage/functional.json`. Each vector follows the order of its point set. A value is a nonempty string or `null`. A measurement's `bin_names` is the zero-based row number in this table. Store identical vectors once. Omit both fields when there are no names.
- Take names only from passing cases credited to that measurement. Allow an older input to lack names. If names differ at a position, omit the name at that position alone. A diagnostic contributes neither a name nor a hit. Reject a broken display reference when reading the report.
- Append the name to a miss in Markdown and add a final column to the missed-point list in Excel. Always keep the instance and ordinal. Keep the default hit count outside the goal's percentage. Continue to read old files.

## Acceptance and effect on the plan

Add display information to M3 reports. Check the same plan inputs, exclusions, point sets, M4 comparisons and seed rankings before and after. Include absent, repeated, differing and conflicting names, default bins and diagnostic attempts. Rebuild the workbook without raw output and test schema 1 and the original schema 2.

Not confirmed: names in a real output and an external tool reading the names. Check pinned output and offer an old file and a new one to an independent reader.
