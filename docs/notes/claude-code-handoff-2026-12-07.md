# Handoff, 2026-12-07: after the review of the kirimasim series

[日本語](claude-code-handoff-2026-12-07.ja.md)

Written on 2026-12-07 at the maintainer's request, at commit `9452862`, by a Claude Opus 5.5 session (claude-opus-5-5) in a cloud workspace. It follows a review of the public repositories of the kirimasim series, for which the maintainer chose the recommended direction ("おすすめで") and asked for the changes to be pushed. The rules of [AGENTS.md](../../AGENTS.md) and [CONTRIBUTING.md](../../CONTRIBUTING.md) hold over this note, and the [handoff](../../HANDOFF.md) still gives the work order.

## What this session changed

- The acceptance corpus has its new name. lsi-verification-method is now lsi-verification-handbook, the same repository under a new name, read at its commit `17d4e53`. The current text, the code, the tests and the folder `examples/lsi-verification-handbook/` use the new name, and generated plans name the corpus by it. The corpus revision `2a9aa2f` is unchanged. The review record of the plan and the notes in `docs/notes/` keep the old name, as records of their day; GitHub redirects the old address.
- The README has a CI badge and a table of the kirimasim series.
- New files: [CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md), the Contributor Covenant 2.1 as kirimasim-ams has it; [SECURITY.md](../../SECURITY.md); and issue forms in `.github/ISSUE_TEMPLATE/` for bug reports and for questions and proposals about the plan, which use the existing labels `bug` and `question`.
- Not done: private vulnerability reporting, which SECURITY.md asks for, is still off, and the repository has no topics. The session could not change the repository's settings; the maintainer turns the reporting on under Code security and adds topics on the repository's page.

## What was run

- `tools/local_ci.py`: `git diff --check`, the licence lines, ruff and the documents passed. The unit tests ran 156 tests, with 3 failures in `tests/test_run.py`: `test_a_timeout_ends_a_stray_child_while_a_parallel_job_passes`, and `test_an_interrupt_and_sigterm_end_every_job_and_exit_with_130` for SIGINT and SIGTERM, each saying that a child outlived its job.
- The same 3 tests fail in that workspace at the unchanged commit `9452862`, so they do not come from this change. Whether they pass on GitHub's runners and on the maintainer's machine was not confirmed in the workspace: read the CI run of the push.

## What is left

- G1: a user manual and a reference manual, `docs/USER_MANUAL.md` and `docs/REFERENCE_MANUAL.md` with their Japanese versions, as kirimasim, kirimaspice, kirimasim-ams and kirimasim-fmi have. The names of the commands need the maintainer's approval first ("Approvals this plan needs"), so start with a proposal of the structure.
- G2: if the 3 failures above also occur on a runner, find whether the test or the process handling is at fault, and propose a fix. Do not loosen the assertions.
- G3: when the maintainer makes the first release, update the row of kirimasim-regress in kirimasim's [Revisions run together](https://github.com/kurochan001/kirimasim/blob/main/docs/COMPATIBILITY.md). A release or a tag is the maintainer's decision.
- Do not rewrite the old name in the review record or in `docs/notes/`.
