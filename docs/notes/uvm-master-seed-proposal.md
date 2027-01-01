# Check the parent seed before reporting UVM groups

[日本語](uvm-master-seed-proposal.ja.md) · [Issue 17](https://github.com/kurochan001/kirimasim-regress/issues/17) · [Triage by part](uvm-parts-proposal.md)

## Reproduction

A two-seed simulation saved master seed 91. With only the parent's `master_seed` changed to 92, `triage --parts` returned 0 and showed 92. The [template writer at 71e95ebc8](https://github.com/kurochan001/kirimasim-uvm-template/blob/71e95ebc87eaa822f9c7da0ff7fb47a62730d004/scripts/regression.py) takes this field from the simulation part alone. The same seed index can produce a different run under another master.

## Options

A. Compare the parent value with the saved `sim/regression.json` for the current run and every reference. Accept zero and the absence of a master on a fixed selection. Reject conflicts before printing a verdict. Keep the existing incomplete result when a selected worker's files are missing.

B. Always print the simulation value. This hides a disagreement with a record people use for replay.

C. Repeat the seed in each part's summary. This needs a change in the writer and gives one part's seed to unrelated parts.

I recommend A. It checks the existing identity rule of the parent reader. It keeps the saved format, commands, selection and failure keys. Compare a parent only to its own simulation. An earlier run can legitimately use a different master.

## Acceptance

Run with an explicit master and change the parent alone. On a conflict return 2, name the field and print no summary, including with `--earlier`. Check fixed seeds, zero, missing simulation evidence, a selection without simulation and a diagnostic. Verify that reading the inputs leaves them unchanged. Transfer between hosts remains unconfirmed. Repeat the checks after copying the whole parent to a second host.

## Decision

2027-01-01. Adopt A for the [identity checks by part](uvm-parts-proposal.md) under the maintainer's delegation of recommended choices for this work period. This decision covers the reader in this repository.

## Checks on macOS

I repeated the two-seed run at `308c113`. The matching 91 returned 0. With 92 or null in the parent, the command named `sim` and `master_seed`, returned 2 and wrote no JSON. [The tests](../../tests/test_uvm_parts.py) use master 0, two passing diagnostics beside the failures and a fixed-seed reference. A wrong reference is refused too. With the simulation missing the evidence part stayed complete and the command returned 1. All 16 part tests passed. These cases used local copies on one Mac. Different hosts are still unconfirmed.
