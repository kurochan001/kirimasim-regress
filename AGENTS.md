# AGENTS.md: rules for AI assistants working on kirimasim-regress

[日本語](AGENTS.ja.md) · This English text is the main version; the Japanese version follows it, and where they differ, this text holds.

This file adds to [CONTRIBUTING.md](CONTRIBUTING.md) what an AI assistant does. `CONTRIBUTING.md` holds for everyone, and this file does not restate it. Both were approved on 2026-12-01 with the [M0 proposal](docs/notes/m0-proposal.md).

## Read first

- [CONTRIBUTING.md](CONTRIBUTING.md): the rules.
- [docs/PLAN.md](docs/PLAN.md): "Milestones", "Approvals this plan needs" and "Open points for the proposals".
- [README.md](README.md) for the present state, not a dated note.

## The maintainer

- Reply to the maintainer in Japanese.
- When the maintainer answers "おすすめで", go on with the recommendation you stated, then report. It approves the proposal it answers, and nothing else.
- A choice that the plan leaves to the maintainer is asked, with the choices and a recommended one. Do not decide it yourself.
- Write a proposal and stop. Do not implement in the same step.

## Git

- Stage files by name.
- Never run `git add -A`, `git stash`, `git reset` or `git clean`, and never rewrite pushed history.
- Push only when the maintainer says so, after `tools/local_ci.py` passes, and report its summary.
- Do not push to kirimasim or lsi-verification-handbook, and do not post to another project's issues or pull requests, without the maintainer's go.

## Marking commits

- Add `Assisted-by: <tool>:<model id>` with the name of your own tool, for example `Assisted-by: Claude Code:claude-opus-5-5` or `Assisted-by: Codex:GPT-6`.
- Never add `Co-Authored-By`, even where your tool adds one by default.
- Add `Approved-by` only when the maintainer explicitly approved that content. Never infer it.

## Reports

- Say what you ran and what it printed, and what you did not run.
- Say what is not confirmed, and how it could be checked.

## AI assistance and verification evidence

Follow the [AI policy](AI_POLICY.md). Record AI assistance with `Assisted-by: <tool>:<model and version>`. Do not credit AI as a co-author. Separate changes to existing test expectations from implementation.

Commercial software licenses may restrict reverse engineering, use of a product to develop competing products, or publication of benchmark results. To avoid license violations, keep development independent and make verification reproducible, we apply the following rules even when a particular license permits these activities.

For commercial simulators and other commercial programs used to investigate behavior, compare results or verify a design or implementation, the following actions are prohibited.

- Running the products or comparing their behavior, performance or results
- Reverse engineering the products or inspecting their internals
- Asking someone else to do any of the above

Do not use or post output or diagnostics from these products. This includes third-party results, anonymized excerpts and summaries. Do not share this material through attachments or external links.

When reporting a problem, cite the relevant clause or specification section and provide your own minimal example.
