# Use one test as evidence for several items

[日本語](shared-tests-proposal.ja.md) · 2027-01-01 · [Issue 4](https://github.com/kurochan001/kirimasim-regress/issues/4) · [M5 and history](family-integration-proposal.md#order-after-a)

## Problem and choices

The same stress test checks two requirements. A note on the second row cannot affect its verdict. A copy doubles simulation time, diagnostics and hits.

A. Put `uses = ["t_load"]` on the second item. In the plan sheet use Uses, or 参照テスト, with the usual list syntax. Resolve names after reading the whole plan. Each test keeps one owner.

B. Allow repeated definitions and try to identify equivalent runs. Differences in defaults, a seed list, execution settings or inputs make equivalence difficult to explain.

C. Continue to mention the test in a reference column. The second requirement can pass even when the shared run failed.

We recommend A. Items reference tests, never other references. Reject unknown names, duplicates and references to the item's own definitions. Do this in every input format. Keep the plan digest stable without the new field.

## Effect on M1, M3, M4, M5 and history

- Run the defining test once for each primary seed. Its owner supplies the build, inputs, pass rules, time, seeds, diagnostic policy and artifacts. Select it through either item ID. Keep test, priority and tag selection on the existing definition. A replay still selects explicit owner and seed pairs.
- Judge the items independently with all available owned and referenced tests. If part of the evidence is unselected, show the available verdict and identify the missing tests. Preserve the normal status of an entirely unselected item.
- Count a primary run once in run totals, JUnit, observations, history and comparisons. A failure affects both item verdicts. List the owner beside a reference in reports. Keep each item's own goals. A goal may count credited observations of a referenced test once, including when its owner has no goal. Keep the current build boundaries and diagnostic rules.
- Preserve the saved attempt keys, filenames, exit classes and the report of a plan with no references. Keep the goal-to-observation links and the plan digest as evidence.

## Checks and open points

Try passing, failing, several seeds, selecting either item, a forward reference and a second local test. Compare replay, a regenerated workbook, JUnit and a diff against the plan before the reference. Check both log and native functional coverage, each with goals on the borrowing item. Check TOML, JSON, CSV and both sets of Excel headings. Test a large shared plan before claiming any speedup. External readers that infer an item verdict solely from owned rows need a separate check.

## Decision

2027-01-01. The maintainer delegated the recommended choice for this work period. Adopt A. Start with reading, validation and round trips. Then check selection, scoring and saved reports before closing the issue.

## Example

Both requirements depend on the same test. Set the plan and the runner beside each other. Add these rows to the plan after `[plan]` and its name.

```toml
[[item]]
id = "A-01"
title = "Refresh in time under load"
[[item.test]]
name = "t_load"
script = "load.py"

[[item]]
id = "B-01"
title = "Handle the maximum number of postponed refreshes"
uses = ["t_load"]
```

`--item B-01` selects `A-01 / t_load`. A seed shared by both items has one directory. `--item A-01 --item B-01` selects the same test once. When another test of B is outside the selection, the summary lists its name. The goal of B can use that run with B's own threshold. Its observation names the original item. Use the saved evidence index to trace the link.

The sheet plan takes `t_load; t_idle` in Uses. A reference can precede the definition. Names ignore case. An unknown test, a repeated name, or a reference to a definition on the same item is a validation error. Test names remain unique in the plan.

## Acceptance record

In the script check the owner and a referring item both passed after a single success. A failure changed both item results and produced one failure in JUnit. A replay of that failure ran once, returned 1 and gave a readable workbook. A comparison of two passing runs before and after the reference returned 0. The tests cover a shared hit against two targets, two native configurations, a goal only on the referring item, seed advice, both directions of selection and all plan formats. A large DRAM regression, an external reader and cluster scheduling with references are unverified.
