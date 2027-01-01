# Check the seed of a saved attempt before grouping failures

[日本語](snapshot-seeds-proposal.ja.md) · [Issue 18](https://github.com/kurochan001/kirimasim-regress/issues/18) · [Seeds](../PLAN.md#seeds) · [Parent check](uvm-master-seed-proposal.md)

## Reproduction

At `6ad81061a` I saved a two-seed run with master 91 and changed the parent and child records to 92. I left the attempts alone. The parent and single-directory forms of `triage` returned 0. The report reader returned 2 for an unexpected seed. A comparison based on these rows cannot give a reliable replay instruction.

## Options and recommendation

A. Share the report's rule for deriving ordinary seeds with the snapshot reader. Validate each observed test and seed against the saved plan and selection. Keep the dedicated schedules for replay, exploration and worker partitions. Permit a subset after interruption. Check diagnostics against the same schedule. Preserve the compatibility rule for old results that predate the selection flag.

B. Regenerate the report before every comparison. Rebuilding workbooks adds writes to a read-only operation.

C. Trust agreement between two metadata files. This misses the reproduced case.

I recommend A. It enforces the saved seed identity of M4 and M6 with the existing plan, exit codes and evidence. The existing rules for whether a failure is new and whether two configurations are comparable remain in force.

## Acceptance

Both triage forms and comparisons must reject contradictory seeds before emitting JSON. A diagnostic on a valid seed, an explicit list, a default, an incomplete run and valid special schedules must still read. Check that verdicts and bytes on disk are preserved. Older private plans are unconfirmed. Repeat on copies with the recorded reader version.

## Decision

2027-01-01. Use A under the maintainer's delegation of recommended choices for this period. Preserve the [report's seed rules](../../src/kirimasim_regress/report.py) on issue 18.

## Verification record

At `c69efa9` on macOS I saved a real two-seed plan with master 91 and changed both headers to 92. The two forms of `triage` and `report` returned 2, named the test and printed no verdict. The tests cover `diff`, a passing diagnostic, an interrupted run with a subset of the planned attempts, the final round of an exploration and a replay of one random failure. Changing a recorded round or a replay pair was detected. The [parent test](../../tests/test_uvm_parts.py) compared the input hashes before and after rejection. The 54 focused checks passed. Earlier private results and execution on different hosts remain unconfirmed.
