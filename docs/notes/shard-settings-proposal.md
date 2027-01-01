# Check a test's saved settings before merging its seeds

[日本語](shard-settings-proposal.ja.md) · [Issue 16](https://github.com/kurochan001/kirimasim-regress/issues/16) · [Combining worker directories](regression-shards-proposal.md#combining-worker-directories)

## Why

I transferred two worker outputs, removed their separate plan directories and ran `merge`. Two settings files at the same planned location contained different profiles. The common test received three passing seeds, two item verdicts passed, and the command returned 0. The attempt rows already contain different SHA-256 values.

## Choices and recommendation

A. Compare the recorded digest of each input kind of a test over its seeds and diagnostic attempts. Use the defining item and test as the key. Check the names against the plan after applying the defaults. A started test must have all declared hashes. Reject missing or malformed evidence and different bytes before publishing a directory.

B. Compare the paths saved by the workers. Those paths can differ across workspaces, and equal path text can refer to different bytes.

C. Require a signed artifact bundle. That would change CI and the format of the evidence.

We recommend A. This checks the compatibility rule of M5 using [the same proof as replay](../../src/kirimasim_regress/replay.py). It keeps the existing command, exit codes, plan formats and contract for one regression. A skipped or blocked attempt can lack a file it never opened. Independent tests can use different settings under the same field name.

## Acceptance

Transfer the results into new directories. Merge them after deleting the original workspaces. Vary the runner's location, the settings bytes, a diagnostic retry and a saved digest independently. Check a matching transfer, a skipped attempt and a different test with the same input key. Incompatible evidence must give exit 2 and leave the output absent. A missing worker must keep exit 1 on an otherwise usable input. The machines of a hosted job and an authorized worker exchange remain unconfirmed.

## Decision

2027-01-01. Use A under the maintainer's delegation for the current work period. This implements the agreement on compatible attempts in issue 5.

## Checks on one Mac

At `c7cb7df`, [the transfer test](../../tests/test_shards.py) ran two copies of a plan in separate directories. It copied the results and removed the original directories. Identical profiles passed with four primary attempts. Another test used the same input name with its own profile. One missing worker returned 1 with two attempts saved. A change to one worker's profile returned 2 in either order, with no combined directory. A conflicting diagnostic record, a missing hash on a started attempt and an invalid hash were rejected. A skipped test with an absent file kept its skip.

To repeat the check use `.venv/bin/python -m unittest discover -s tests -p test_shards.py`. The initial test used a single filesystem. I repeated the byte mismatch over [ZIP between two operating systems](regression-shards-proposal.md#exchange-between-macos-and-ubuntu). Host-to-guest transfer returned 2 and left the output absent. Transfer between physical machines is still unconfirmed.
