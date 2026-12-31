# Proposal for the adapter boundary in the guide

[日本語](runner-boundary-proposal.ja.md) · [Issue 12](https://github.com/kurochan001/kirimasim-regress/issues/12) · [Review F14](review-2026-12-24.md) · [Principle 2](../PLAN.md#principles)

## Decision

Choose A. The reader needs to know how to run a test today. There is no request that needs a new Python loading mechanism in order to run the example.

| Choice | What to do | Effect |
| --- | --- | --- |
| A. Document the runner | State that builds select a built-in adapter. Give a runnable script example and show what happens for an unknown simulator. | Use the existing commands and result records. Revisit a loader when a use case requires one. |
| B. Specify a plug-in mechanism | Define how a plan names code, how the tool locates it and how it records its version. | Decide compatibility and trust rules before adding an interface. |
| C. Keep the present text | Keep both the public interface claim and the warning that it cannot be loaded. | A reader still has to discover which direction works. |

## What to try

At [c05422006](https://github.com/kurochan001/kirimasim-regress/blob/c0542200635fcb08d19391e8df32074f9452db11/src/kirimasim_regress/run/adapters.py#L194), `adapter_for` chooses between two names. A setting can change the command of a known adapter. It cannot add a name. The [runner contract](../PLAN.md#tests-that-are-runner-scripts) gives a script its output directory and test arguments.

1. Use a small Python script that checks an integer. Run one passing case and one failing case. Check the exit codes, seeds and first diagnostic in the attempt records.
2. In a different plan use a made-up simulator name. Check the decision and verify that its configured command never runs. Repeat the check of the two built-ins.
3. Compare the plan, the FAQ, the README and the handoff in both languages. Link the example to the existing section on runners.

## Effect on the plan

Change the description in principle 2 and the risk about locally loaded code. Retain the rules on reviewing a plan before execution. A changes no adapter classes, commands, schemas or dependencies. A future loader needs its own proposal. Not confirmed: a project that cannot use a runner. Ask for a minimal public example using an approved tool and record which inputs or outputs it needs.

## Decision record

2027-01-01 · The maintainer delegated decisions on recommended choices for this work period. Use A for the documentation and example. A loader would need a new proposal.

## Acceptance record

The [example and checks](../../examples/runner-script/README.md) of A are at `14f695533`. On Python 3.14 the plan check returned 0, the run 1 and triage 0. I checked both built-ins by name. The plan with the unknown name passed validation with 0. Its run ended with 1. The test had class `error`, reason `no adapter`, an empty command and a null exit code. The marker program in the configuration never started. The [repeatable checks](../../tests/test_run.py) use temporary directories. They exercise the dispatch decision and an ordinary runner. They require no simulator or plug-in loader.
