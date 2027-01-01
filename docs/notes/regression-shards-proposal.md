# Divide one regression among independent machines

[日本語](regression-shards-proposal.ja.md) · 2027-01-01 · [Issue 5](https://github.com/kurochan001/kirimasim-regress/issues/5) · [M5 and history](family-integration-proposal.md#order-after-a)

## Choices

A. Assign the selected jobs before dispatch. Each machine writes an ordinary result directory with a shard record. Reconstruct the expected assignments from the saved plan before combining the attempts and recomputing the verdicts.

B. Use independent selections and add their published totals. This works for a quick summary. Neither the missing attempts nor the overlap of measurements can be recovered from totals.

C. Send all jobs to one scheduler with shared storage. This needs a common file system between CI jobs.

We recommend A. Keep [dependent simulation and evidence stages](uvm-parts-proposal.md) separate. Partition a single stage at a time.

## First delivery

Use `run --shard K/N`, starting at 1. Select once, expand seeds, order by priority and plan, then assign slots K, K+N and so on. Shared tests have one slot per primary seed. Build only what a job needs. Preserve diagnostic reruns beside their original attempt. Require an explicit master seed for generated seeds. Refuse adaptive rounds and failure replay with the option.

Record the index, number of shards, size of the selection and the assigned jobs in `regression.json`. An empty shard is valid. A shard can describe its own failures. Include it in the partial results and withhold a passing item verdict until all of its selected runs are present. Keep enough information for `report` to validate the selection, even with no completed attempt. Leave ordinary directories as they are.

## Combination

`merge DIR... --out NEW` checks plan digest, assignment, selection, versions, design and seed settings. Reject an overlap, a repeated index, incompatible inputs and inconsistent row identities before publication. Read only ordinary artifacts below a supplied root. Record the source of every attempt and retain its log and wave. Recompute goals from the original evidence with the existing rules. An incomplete set lists absent work and returns a nonzero status.

## Impact and acceptance

This extends M1 scheduling, M3 evidence and M5 history with an option, a command and optional saved metadata. Keep the existing attempt identity and the plan format. Stage the writer and reader separately. Test N = 1, 2 and larger than the job count with scripts, fixed seeds, generated seeds and a failure. Compare one combined run against an ordinary run, including coverage, JUnit and report regeneration. Check triage, comparison, wave lookup and replay. More machines, incompatible simulator versions, missing evidence, repeated builds and interrupted writers need explicit checks. The scale of private designs remains open.

## Decision

2027-01-01. The maintainer delegated recommended choices for the current work period. Adopt A. Verify partitioning and saved selection first. Combining results must pass its own acceptance checks.

## Using a shard

Try `kirimasim-regress run plan.toml --list --shard 1/3`. Give each worker its own output directory, for example `kirimasim-regress run plan.toml --shard 1/3 --out part-1`. Use the same filters and, for random seeds, the same `--master-seed` on all workers. Keep `--until-goals`, `--rerun` and `--unr-review` for the ordinary run. Diagnostic wave reruns stay with their primary attempts.

`--shard` accepts 1 to 1,000,000 parts. After filtering by item, tag, test and priority, the tool expands every selected test to its seeds. In priority order, then plan and seed order, each successive job goes to the next part, beginning again at 1. A job without a seed occupies one slot. A secondary item using the test adds no slot. Jobs and attempts in the summary and JUnit are local. A shard exit of 0 means the assigned attempts met the run policy. Coverage thresholds are provisional until the combined run checks them. Keep `plan.json`, `regression.json`, `results.jsonl` and the entire directory of artifacts together. A worker with no assignment still writes its record. A selection of zero tests across all machines remains a user error.

The optional `shard` field has `index`, `count`, `total` (primary jobs in the whole selection) and `jobs` with `item`, `test` and `seed` in schedule order. `shard_options` records the coverage, diagnostic and exception switches. The reader reconstructs the assignment and checks the saved attempts. The summary withholds an item's pass when a job of that item belongs to another machine. `report` counts assigned runs and marks the result partial. Preserve the `shard` block when collecting artifacts.
