# M4 proposal for rerunning failed attempts

[日本語](m4-rerun-proposal.ja.md)

This proposal adds seed replay to [M4](../PLAN.md#milestones). It follows the read-only comparison. [Comparison proposal](m4-diff-proposal.md)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `9568582`.

## Choices

- Execute the command lines saved in the result rows. They can name a local executable or directory that has changed, and saved commands are evidence rather than a plan.
- Select the original test and seed from each non-passing primary attempt. Build fresh commands through the normal runner from the verified plan and current local settings. This is the recommendation.

## Recommended replay

- `run --rerun <earlier> --root <sources> --out <new directory>` uses the earlier `plan.json`. `run <plan> --rerun <earlier> --out <new directory>` uses the supplied copy after verifying its plan digest. The user may also specify its root and input mapping as for an ordinary run. Always create a new regression directory.
- Select the original seed of each primary fail, error, timeout or interrupted attempt. Include known failures regardless of the earlier process's exit policy. Use an unseeded run as unseeded. Keep diagnostic attempts, plan skips, and absent attempts out of the replay list. A selection option can narrow this list. Reject a request for new random seeds or a new master seed in replay mode. A request with no replayable attempts returns exit 2.
- If a selected attempt has recorded settings file hashes, compare those files before starting jobs. An incompatible saved hash returns an input error. A missing earlier hash is recorded as missing proof. The current simulator, design and settings may change after a fix. Only `diff` with complete evidence can confirm the same experiment.
- Save the source plan digest, a hash of the earlier results and the selected test and seed pairs in the new regression. Summary and Excel show the subset that was replayed. Coverage stays opt-in. The original verdicts and evidence remain in the earlier regression.

## Acceptance

- Replay two failed seeds from different tests without accidentally running their Cartesian product. Verify a passing diagnostic rerun cannot remove a failed seed from the replay list. Check the source result hash before and after the replay.
- Check an archived random seed, an unseeded error, a skipped test, a changed plan, a changed settings file and a partial selection. Confirm the new Excel report lists only the replayed seeds as selected.

## Not confirmed

- Complete design and simulator evidence from arbitrary runner scripts still needs a proposal for producing it. Replay carries the original seed and compares any recorded settings hashes. [Comparison proposal](m4-diff-proposal.md)
