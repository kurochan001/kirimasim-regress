# M6d proposal for bisecting a saved failure

[日本語](m6d-bisect-proposal.ja.md)

The triage plan finds where a test began to fail in Git history. Replaying the saved test and seed keeps the input comparable while each revision supplies its own sources. [M4 replay](m4-rerun-proposal.md)

The maintainer's prior authorization of the recommended choices on 2026-12-04 applies to `40c73e3`.

## Choices

- Let Git bisect and run a general shell command in the caller's checkout. The test and input contract would live in that command.
- Search the first-parent path and run the saved pair through the regression tool in detached worktrees. This is the recommendation. [Git first-parent history](https://git-scm.com/docs/git-rev-list#Documentation/git-rev-list.txt---first-parent) · [Detached worktrees](https://git-scm.com/docs/git-worktree)

## Recommended interface

- `bisect <plan> --repo <checkout> --good <revision> --bad <revision> --failed <regression> --test <test> --out <directory>` selects the saved primary failing attempt. Add `--seed <seed>`, or `--seed unseeded`, when the test has more than one failed pair. Check the plan digest and the saved settings hashes. Use the same plan, simulator configuration, pass rules and saved seed throughout.
- Repeat the good and bad endpoints. The good endpoint must pass and the bad endpoint must fail. Use the local backend and keep each build and run in its own regression directory. Read sources from a detached worktree for that commit. The test path between the endpoints follows the first parent at merges.
- Bisect on passing and failing primary verdicts. Skip unbuildable revisions, infrastructure failures and timeouts, with their reasons. If a skipped revision prevents a unique answer, report the remaining range. A first-failing result assumes the failure persists after its introduction along this path.
- Write `bisect.json` and the per-commit regression outputs. A unique answer gives exit 0. An unreproduced endpoint or ambiguous range gives exit 1. Interruption saves progress and gives exit 130. Remove the command's own temporary worktrees after the checks.

## Acceptance

- Check a temporary Git history with a passing prefix, a build error, and a persistent RTL failure. Reproduce both endpoints, retain the failure with the same seed, and locate the first failing commit where the observations suffice.
- Place an unbuildable revision immediately before the first observed failure. Confirm that the report lists the possible revisions. Check settings changes, an invalid path at a merge and the caller's dirty worktree.

## Not confirmed

- Histories in which the failure comes and goes, development on secondary parents before a merge, and revisions that need unavailable external build inputs. Use the reported path and skipped revisions when interpreting the result.

## Acceptance record

On 2026-12-04 Icarus Verilog 14.0 devel (`ca6b8d376`) replayed seed 7 from a saved failure in a six-commit fixture. Both endpoints reproduced, a syntax error was recorded as skipped, and `bisect.json` named `1c161729dee9` as the first failing commit. A syntax error at the bad endpoint gave exit 1. The original checkout retained its branch, tracked edit and untracked file, and its worktree list matched the list before the command.

The automated checks verify the settings hashes, skipped candidates, replay metadata and rejection of a good commit carried by a secondary parent. Keep revision-dependent source paths relative to the detached worktree so that each build uses the intended commit.
