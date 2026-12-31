# Finding a missed bin by name and ordinal

[日本語](coverage-bin-names-proposal.ja.md) · [Issue 9](https://github.com/kurochan001/kirimasim-regress/issues/9) · [Family review](family-review-2026-12-31.md) · [M3](kirimasim-coverage-proposal.md)

2027-01-01 · In [check C.1](family-review-2026-12-31.md) two instances both missed `value[1]`. The design's name helps a test writer choose what to exercise. See the [checks of recommendation A](#acceptance-record).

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

## Acceptance record

2027-01-01 · Choice A. The new [checks](../../tests/test_kirimasim_coverage.py) at [75115b4b2](https://github.com/kurochan001/kirimasim-regress/commit/75115b4b2fa3f0c694e5461972ced9ae7e6ec28d) run without a simulator.

```sh
python -m unittest discover -s tests -p test_kirimasim_coverage.py
```

1. Two runs had hits `[1, 0]` and `[0, 1]`. Each also had three hits in its default bin. The sum was `[1, 1, 6]` and the goal was 2/2. With names and without them, goals and point sets were identical. A diagnostic supplied no names.
2. I repeated a name, used the same name in two instances and changed a name between runs. Each run showed its own name. The sum omitted just the conflicting name. When one input lacked names the other supplied them.
3. I removed the source files and rebuilt the workbook from the saved evidence. The missed-point column kept the hierarchy and ordinal. The last column gave the bin name. A name starting with `=` was text. Old evidence retained the previous columns. For identical hits the coverage of `diff --json` and the ranking and candidates of `seeds --json` matched.

On macOS arm64 I ran kirimasim 0.7.5 ([6ea14ad05](https://github.com/kurochan001/kirimasim/blob/6ea14ad05e0200400f132a8b943485e661e2cde8/docs/spec/ASSERTION_COVERAGE_SPEC.md)). A small module of my own crossed a two-bit value with a one-bit flag. The value bins were 0, 1, 2 and default. The flag bins were 0 and 1. I sampled (0, 0) and (3, 0) once each and saved `--coverage` and `--result`. A test runner copied these two files into its output and wrote a manifest with one functional case. The group goal was 100%.

| Check | Result |
| --- | --- |
| Reading 12 points | 3/11 reached. The default had one hit. Three single bins and five cross bins were missed. |
| Running the regression | Exit 1 on the unmet goal. `summary.md` displayed cross names such as `<cold,active>` as text. |
| `report` after removing the JSON in the attempt | Exit 0. Both openpyxl and a separate reader of the workbook XML found the eight names. |

This table checks the displayed names. The existing compatibility checks judge whether different designs or measuring options allow addition. Not confirmed: an external coverage viewer. Open evidence with and without `bin_name_sets` in the same viewer and compare the ordinals and counts.
