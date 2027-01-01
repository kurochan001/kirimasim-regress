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

## Combining worker directories

For two jobs, use a different output directory on each worker. Transfer their complete directory trees as artifacts to the same machine. Use `merge` only on directories from the verification jobs you trust. The runner script, paths in `out`, every simulator coverage file, logs and relative directories have to come from the same checkout and toolchain. Preserve even the directories of empty workers.

```sh
kirimasim-regress run plan.toml --shard 1/2 --out first --coverage
kirimasim-regress run plan.toml --shard 2/2 --out second --coverage
kirimasim-regress merge second first --out whole
kirimasim-regress report whole
kirimasim-regress triage whole
```

A missing shard is omitted from the arguments. Supply at least one. The command checks each index and reconstructs its expected primary attempts. It requires a different, new directory outside every input. A repeated index, overlapping work, a selection or verdict policy mismatch, a tool or simulator version change, or different hashes for the same runner script or registered design input stops publication with exit 2. Nonempty workers need the same simulator inventory. Symbolic links and special files in the copied attempts are refused.

For each test, keep the contents of each [settings file](shard-settings-proposal.md) the same across seeds and diagnostic retries. The command compares the SHA-256 values in `results.jsonl`. The original paths can differ. A started attempt with a missing hash or conflicting records stops the merge with exit 2. A skipped test can lack the files it never read.

The command copies the attempt directories and writes `source_shard` on every result row. It keeps build directories by worker under `shards/K` and one representative record per build, preferring a failed build. Source indexes, times and digests of the result streams go in `regression.json` under `merge`. Commands in failures are the original commands. To replay, point `run --rerun whole --root PROJECT --out retry` at the matching project.

With `--coverage` on every worker, the reader loads the original logs and coverage files and applies the goals again. Retain the original simulator versions and the coverage merger where required. A divided run with bound UNR evidence suspends that exclusion. Use a separate undivided run with the current analysis to credit it. The combination returns 0 for a passing complete selection, 1 for a failed or incomplete result, and 2 for rejected inputs. For a missing or unfinished part the summary lists the missing attempts, the metadata says unfinished and a report can still inspect the evidence.

## Checks

The script fixture compared ordinary runs with 1, 2 and 5 shards of four jobs, including an unseeded test, a shared test, empty assignments and jobs submitted in reverse order. Three hits, each in one run, met the target of three together. On the native file fixture, one 2/3 line goal missed after combining, exactly as in the ordinary run. The functional result was 2/2. A failed seed kept its primary verdict and replayed alone. The local test viewer received the saved VCD, cursor and marker from the merged directory. An interrupted writer, repeated input, wrong policy, simulated version mismatch and redirected file are covered by [the tests](../../tests/test_shards.py). The first check used separate directories on one Mac.

## Exchange between macOS and Ubuntu

On 2027-01-01 I used `09db1ceba` on an arm64 Mac with Python 3.14.7 and an Ubuntu 24.04 arm64 guest with Python 3.12.3. Lima started the guest in plain mode without a shared filesystem. Both workers used the same plan, runner bytes and openpyxl 3.1.5. The workspace paths differed.

Linux also ran `tools/local_ci.py` from a clean checkout of the same commit. In a first trial from a file archive, eight checks failed and one raised an error. Subprocesses with their own `PYTHONPATH` could not import openpyxl. I moved the dependencies into a temporary virtual environment, used the project's Ruff pin and ran the full suite from Git. The full local check then passed 290 tests with zero skips, 73 document pairs and 44 figures.

### Two jobs with a known failure

Run the [queue example](../../examples/runner-script/README.md) from the same revision on each worker. The second worker should finish with exit 1. Archive its whole result directory for the merge, including the failed attempt.

```sh
# macOS
kirimasim-regress run examples/runner-script/plan.toml --shard 1/2 --out part1
python3 -m zipfile -c part1.zip part1

# Ubuntu
kirimasim-regress run examples/runner-script/plan.toml --shard 2/2 --out part2
python3 -m zipfile -c part2.zip part2
```

Transfer the two archives and check their SHA-256 against the senders. With the commands above the archives include the directory names. Unpack them under a new directory on either machine and run the following commands. Use new paths for each repetition.

```sh
python3 -m zipfile -e part1.zip received
python3 -m zipfile -e part2.zip received
kirimasim-regress merge received/part2 received/part1 --out combined
kirimasim-regress report combined --generic
kirimasim-regress triage combined --json
kirimasim-regress run --rerun combined --root examples/runner-script --out retry
```

For the transfer I wrote relative paths from each output root with Python’s ZIP library. I also ran the commands above in fresh directories on both systems. I removed the original outputs before extraction. The sender and recipient ZIP hashes matched. Both systems combined the inputs in both orders. Seed 7 passed on worker 1 and seed 8 failed on worker 2. All four combinations returned 1. JUnit had two cases with one failure. The workbook was regenerated and triage found one group. The comparison with the ordinary Mac run showed no verdict change. Only seed 8 ran again and failed. All 19 input files retained their hashes on each host.

### Three hits and a changed setting

I also used the [four-job fixture](../../tests/test_shards.py). The three seeds of one shared test printed one `COVER tick` line each. An independent test had no seed. Each worker had two jobs. I used `--coverage` on all workers and a goal of three hits. I combined 2 then 1, 1 then 2, and the pair with the worker roles exchanged on each system. All six merges returned 0. All four original verdicts passed and three observations supplied exactly three hits. The shared test received credit once per seed. The script comparison labelled coverage `unverified`. I checked the counts and the four JUnit cases separately.

| Change to the transferred inputs | Exit and result on both systems |
| --- | --- |
| Withhold worker 2 | 1. Two jobs received and shard 2 missing. The run was incomplete. |
| Change only the bytes in the [settings file](shard-settings-proposal.md) for worker 2 | 2. The error named `Profile` and the test. The destination stayed absent. |
| Fail the original seed 7 and let its diagnostic pass | 1. Two hits counted. JUnit retained one failure. Replay selected seed 7 alone. |

The 67 input files in this trial kept their hashes. These workers had separate kernels and used the same physical computer. A hosted artifact service, independent physical hosts and large native waveforms remain unconfirmed. Repeat the queue check on two runners, verify the ZIP hashes and compare the attempt identities in both orders.

### Diagnostic waveforms after both workspaces were removed

At `93eb78c87` I adapted the [viewer fixture](../../tests/test_viewer.py) for seeds 21 and 22. A script failed at tick 5,000 and passed its diagnostic. Each diagnostic wrote a 1 ps VCD. Starting at tick 5,001 it changed `tb.b` 5,500,000 times, using the low bit of each tick as the value. Each trace occupied 64,905,140 bytes. The test used synthetic traces and a loopback WCP receiver.

I sent the first ZIP from macOS to Ubuntu and the second from Ubuntu to macOS. Before extraction I deleted both original trial directories. On each side I merged the local and incoming parts, then removed the extracted inputs. The second merge used the opposite argument order. Each merge returned 1. JUnit showed four attempts and two failures. The original failures had seeds 21 and 22, each followed by a passing diagnostic from the same worker.

On both systems the rows in the workbook's failure sheet pointed at attempt 2 for their own seed. `view` sent the correct merged filename, both variables and a cursor position of 5,000 ticks (5,000,000 fs). The receiver saw all five commands. `wave-diff --json` compared the two traces through 5,505,000,000 fs and returned 0 with status `equal` and complete evidence. The SHA-256 of each trace matched its source before and after comparison. To check a physical display, run the two commands in the workbook with the merged root in place of `{out}` and compare the two positions in Surfer.
