# Proposal for the identity of a regression in `triage` and `diff`

[日本語](triage-identity-proposal.ja.md) · [Design plan](../PLAN.md) · [Review of 2026-12-24](review-2026-12-24.md) · [Proposal of `triage`](m6a-failure-signatures-proposal.md) · [Proposal of `diff`](m4-diff-proposal.md)

Status: approved and implemented (see "Acceptance record"). Written on 2026-12-24 at `bebeb0c`.

On 2026-12-24 the maintainer approved this proposal at `840f0a2` with its recommended choices.

## Purpose

`triage --json` writes a file of the groups (`kirimasim-regress.triage/1`). kirimasim-vscode is asked to show these groups beside the regression that they were made from ([issue 5](https://github.com/kurochan001/kirimasim-vscode/issues/5)). It then has to tell whether a saved file belongs to the open regression. The file holds the directory as it was given, the start time, the commit and the CI run. It does not name the plan (F9 of the review).

The review recommended the plan digest. The check below shows that the digest alone is not enough, so this proposal adds one more value.

## Evidence checked

Three regressions of the README example ran on 2026-12-24. The second repeats the first. The third has one seed less, and started in the same second as the second.

| Regression | Start | Plan digest | SHA-256 of `results.jsonl` |
| --- | --- | --- | --- |
| First | 02:29:19Z | `8eec17a7` | `7b5b215e` |
| Second, the same plan | 02:29:35Z | `8eec17a7` | `e2558459` |
| Third, another plan | 02:29:35Z | `65d9d0fc` | `5e85a61d` |

- The digest is the same for two regressions of one plan, as on two nights. The start time has a resolution of one second, and two regressions can share it. The SHA-256 of `results.jsonl` differs in all three, as each line holds its times. This is not always so: see the correction in the acceptance record.
- `run --rerun` and `bisect` already record the SHA-256 of the earlier `results.jsonl`, as `results_sha256` and `source_results_sha256`.
- `diff/1` has the plan digests of both sides and the same gap: for two nights of one plan the digests are equal.
- A scratch copy with the recommended choices wrote the new fields. Its existing tests passed, but for one that needs a file which the copy did not have. The hash of the results of 1,391 tests (1.1 MB) took 5 ms.

## Choices

1. What names a regression in `triage/1`.
   - (a) `plan_digest`, as the review recommended. It does not tell two nights apart.
   - (b) `plan_digest` and `results_sha256`, the SHA-256 of `results.jsonl`. This is the recommendation. The second value settles whether the groups were made from these results. The first tells a reader why two files differ: another plan, or another run of the same plan.
   - (c) As (b), with `finished`, `interrupted` and `partial`, as in `diff/1`. A reader with the regression open has these already. They can be added later under the same number.
2. Where the fields stand.
   - (a) In `regression` and in each entry of `earlier`. This is the recommendation.
   - (b) Also in `first_seen` of each group. This repeats two long values in every group, and `first_seen.directory` already names the entry.
3. `diff/1`.
   - (a) Unchanged.
   - (b) `results_sha256` in `earlier` and `later` as well. This is the recommendation, as the same reader has the same question.
4. The text output of `triage`.
   - (a) Unchanged. This is the recommendation. A person names the directory on the command line, and the Excel report shows the plan digest.
   - (b) One more line with both values.

## Details of the recommended choices

- The schemas keep their numbers, as fields are only added. The IDs of the groups do not change.
- A reader compares `results_sha256` with the hash of the `results.jsonl` that it has open, and refuses the file when they differ. A file without the field is an older one: the start time and the attempts are all there is.
- The hash is that of the bytes on disk. A copy or a CI artifact keeps it. A tool that rewrites line ends changes it.

## Left out

The groups also depend on the built-in signature rules of the tool, which no file names. Two files made by different states of the tool can give one symptom two IDs. `--version` prints `0.1.0.dev0` for every state, so it does not help before the release 0.1.0 (F10). `triage --earlier` makes the older groups anew and is not affected.

## What changes in the plan

The entries on `triage` and `diff` name the new fields. The FAQ, the glossary and the guide stay as they are.

## Steps after the approval

1. The fields, with tests: two regressions of one plan, two that start in the same second, and `--earlier`.
2. The plan, this note with its record, and the handoff.
3. With the maintainer's go, a comment on issue 5 of kirimasim-vscode that names the two fields.

## Not confirmed

- That kirimasim-vscode can use the fields as described. No reader of `triage/1` exists yet. Check it with the first version of that view.

## Acceptance record

Implemented on 2026-12-24 in `5133ed7`, and checked on Ubuntu 24.04 (x86-64) with Python 3.13.

| Checked | Result |
| --- | --- |
| Two regressions of one plan, and two of different plans with the same start | Unit test. The plan digest separates the plans, and the hash the runs of one plan |
| `--earlier` | Unit test. Each entry has the values of its own regression, and `first_seen` has none |
| `diff --json` | Unit test. Both sides have the hash of their own file |
| Two smoke regressions of kirimasim-uvm-template with the same planted bug | Equal plan digests and no changed verdict. The hash names the right one of the two |
| A copy of the directory in another place | The same hash and the same group IDs |

Correction: the evidence above says that the hash differs for every run. The times in the rows have a resolution of one second. Of twelve regressions of a plan with two short runs, some had the same file, byte for byte, and there were 5 hashes. The groups were then the same too, apart from the directory. So a reader that finds both values equal shows the right groups. The values do not tell such regressions apart, and are no unique ID of a run.

- `seeds --json` names its regression as before, without the hash. It was not part of this proposal.
- For a regression that still runs, the hash is that of the file at the moment it was read.
- Not checked: a reader in kirimasim-vscode, as none exists yet.
