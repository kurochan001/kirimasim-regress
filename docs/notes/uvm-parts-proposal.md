# Triage the parts of a UVM regression

[日本語](uvm-parts-proposal.ja.md) · [Issue 8](https://github.com/kurochan001/kirimasim-regress/issues/8) · [Family order](family-integration-proposal.md#order-after-a) · [Triage in the plan](../PLAN.md#triage)

2026-12-31 · F7, M4 and M6. Proposed against [c7d55b45c](https://github.com/kurochan001/kirimasim-regress/commit/c7d55b45cf82eadefd16efc66244e3eae4cb5566). This note asks for a decision on the input directory and the printed result.

## Decision for the maintainer

I recommend A. In [the two-part trial](family-review-2026-12-31.md#d3-where-the-first-failure-occurs), all eleven simulation jobs passed. Twenty-two checks of their evidence failed. Start the investigation in `evidence`. Keep `sim` open to see which tests supplied the data. Combining their jobs into one list loses the distinction.

| Choice | What a person runs | Limit |
| --- | --- | --- |
| A. An explicit parent mode | `kirimasim-regress triage --parts night` | The template must supply its own summary and each part's saved plan. |
| B. Named inputs | Require one `--part name=directory` per part. | The caller has to know what the writer omitted and keep the names right on every comparison. |
| C. Use the present command separately | `kirimasim-regress triage night/evidence` | Works today. The caller checks the parent and chooses the matching reference. |

A adds a switch to `triage`. Plain `triage night/sim` keeps its output, JSON and exit codes. A flag makes the request explicit if an ordinary regression happens to contain a runner's `summary.json`. The work is read-only. Later decisions cover `diff`, seed recommendations, replay, database imports, new producer versions and independent CI partitions.

## What a reader would trust

1. Require the [writer's schema at a7fa60452](https://github.com/kurochan001/kirimasim-uvm-template/blob/a7fa6045258e94b196212ff7196c9342c1a094e7/scripts/regression.py) in `summary.json`. Use only the keys in `parts`, visiting `sim`, `evidence`, then `formal`. The key names the immediate child. Ignore unrelated directories. An extra field cannot choose a location.
2. Reject duplicate keys, unknown part names and explicit directory fields that disagree with the fixed child. Reject absolute paths, parent components, aliases and links out of the tree before following input paths. Check the parent, child metadata, saved plan, results and each relative attempt path the reader uses. Display original command paths as text.
3. Run the [ordinary snapshot checks](../../src/kirimasim_regress/history.py) separately in each declared child. Verify the saved plan digest. Compare times, tags, the job count and the verdict counts with the summary for a finished part. Count every original job the writer counts, including builds. Leave a diagnostic beside its original attempt and out of the totals.
4. Keep the parent selection and each part's completion flags separate. A part omitted from the summary and absent on disk is unselected. A listed part with missing files is missing evidence. An existing unlisted result is a mismatch. An interrupted or unfinished part with valid rows can show provisional groups. An inconsistent snapshot cannot supply a verdict.

The [editor reader at 3702485c3](https://github.com/kurochan001/kirimasim-vscode/blob/3702485c3667a5ddff7551bec6cba7c36c3f84fa/service/kirimasim_reader/uvm_regression.py) opens the original attempts. A template job can hold several simulation cases. Keep template item counts, job verdicts, simulation cases and attempt rows in their original units. The job log and the diagnostic log belong to different attempts.

## What an engineer would get

```sh
kirimasim-regress triage --parts night
kirimasim-regress triage --parts night --earlier prior --json
```

Print the selection and a section for each part. Give its state, original job totals, failure groups, example and relative log location. For the trial, the headline in `sim` says 11 jobs and zero groups. In `evidence` it says 27 jobs, 22 failures and 21 groups. `formal` is unselected. The caller can still inspect the failure from just one part with C.

For `--json` I propose `kirimasim-regress.triage-parts/1` on standard output. The root records the summary SHA-256, selection and ordered parts. Each part records its name, state, original counts, diagnostic attempt references and its existing `kirimasim-regress.triage/1` result when readable. Retain each plan digest and result SHA-256. A diagnostic names its parent by part, item, test and seed, and has its own attempt number. Use the pair of part and group ID as the key. Leave the group ID in the single-part format intact.

Compare each earlier part only with the same named part. Check the reference time for that part. A missing, interrupted or differently planned reference gives an explicit reason the part has no comparison. Do not call a failure new when there is no comparable reference. Preserve the current verdict if the diagnostic passes.

| Condition | Exit | Output |
| --- | ---: | --- |
| All declared parts checked, including a filtered selection or failing tests | 0 | Groups and selection, with all omitted parts identified |
| An input is missing or unreadable, or a job was interrupted | 1 | A visibly incomplete result with verified siblings and per-part reasons |
| Bad schema, path, digest, identity, counts or reference order | 2 | A precise error on standard error. Emit no trusted summary. |

## Effect on the plan and acceptance checks

After approval, update the M4 and M6 records, the [command table](../PLAN.md#command-line) and the CLI guide. Keep the saved regression layout, input schema and optional dependencies as they are. The new JSON response goes to the caller. The regression directory gets no index or cache. The [integration order](family-integration-proposal.md#order-after-a) keeps this separate from issue 5.

1. Compare the single-directory text and JSON before and after. Include a plain regression with an unrelated summary. Hash all inputs before and after a read.
2. Reproduce [the three-part case](family-review-2026-12-31.md#d1-two-summaries-with-complete-plan-snapshots). Swap names, repeat a test and seed across parts, and let a diagnostic pass. Check the original failure, log, attempts and group identity. Check the 11, 27 and 21 counts above on a local fixture.
3. Remove a part, an attempt file and a saved plan independently. Interrupt one part. Alter the plan, a count and one result. Try a repeated JSON key, an unknown part, an escaping link and a newer reference. Check the states and exit codes above.
4. Repeat with the pinned template and compare the reader at 3702485c3. Keep the normal CI independent of peer checkouts. Check Linux and macOS. Publish the exact pins, counts and hashes that changed.

Not confirmed: the parent mode and its JSON consumer, a live run containing the formal part, and a link changed during a read. Use fresh copies of the two live selections and the saved three-part example. Repeat with concurrent replacement before accepting the path checks. The CLI choice and the response format need the maintainer's decision before implementation.
